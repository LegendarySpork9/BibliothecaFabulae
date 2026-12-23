# Load libraries
import asyncio
import html
import logging
import os
import re
import tempfile
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.downloader.html_generator import clean_chapter_html
from backend.models.author import Author, fic_authors
from backend.models.fic import Chapter, Fic
from backend.models.settings import Settings

logger = logging.getLogger(__name__)

PAGE_SIZE_MAP = {
    "a5": "148mm 210mm",
    "6x9": "6in 9in",
    "a4": "210mm 297mm",
    "letter": "8.5in 11in",
}

FORMAT_STYLE = {
    "a5": "book",
    "6x9": "book",
    "a4": "manuscript",
    "letter": "document",
}

_FFF_TITLE_PATTERN = re.compile(
    r'^\s*<h[1-6][^>]*class="fff_chapter_title"[^>]*>.*?</h[1-6]>\s*',
    re.IGNORECASE | re.DOTALL,
)

_SCENE_BREAK_PATTERN = re.compile(
    r'<p[^>]*>(?:\s*<[^>]+>)*\s*[*•–—~#\-]{2,}\s*(?:<[^>]+>\s*)*</p>',
    re.IGNORECASE,
)


def _prepare_chapter_html(raw_content: str) -> str:
    content = _FFF_TITLE_PATTERN.sub("", raw_content)
    content = _SCENE_BREAK_PATTERN.sub('<hr class="scene-break">', content)
    return content


@dataclass
class BookFormatOptions:
    page_size: str = "a5"
    margin_top_mm: float = 20
    margin_bottom_mm: float = 20
    margin_inner_mm: float = 25
    margin_outer_mm: float = 15
    font_family: str = "serif"
    font_size_pt: float = 11


PAGE_HEIGHT_MM = {
    "a5": 210,
    "6x9": 228.6,
    "a4": 297,
    "letter": 279.4,
}


def _title_page_padding_top(options: BookFormatOptions) -> float:
    page_h = PAGE_HEIGHT_MM.get(options.page_size, 210)
    content_h = page_h - options.margin_top_mm - options.margin_bottom_mm
    title_block_h = 30

    return max(0, (content_h - title_block_h) / 2)


def _common_css(page_size: str, options: BookFormatOptions) -> str:
    title_pad = _title_page_padding_top(options)
    content_h = PAGE_HEIGHT_MM.get(options.page_size, 210) - options.margin_top_mm - options.margin_bottom_mm
    symmetric_margin = (options.margin_inner_mm + options.margin_outer_mm) / 2

    return f"""
        @page :first {{
            @top-left {{ content: none; }}
            @top-right {{ content: none; }}
            @top-center {{ content: none; }}
            @bottom-center {{ content: none; }}
        }}

        @page front-matter {{
            @top-left {{ content: none; }}
            @top-right {{ content: none; }}
            @top-center {{ content: none; }}
            @bottom-center {{ content: none; }}
        }}

        @page title {{
            size: {page_size};
            margin-top: {options.margin_top_mm}mm;
            margin-bottom: {options.margin_bottom_mm}mm;
            margin-left: {symmetric_margin}mm;
            margin-right: {symmetric_margin}mm;
            @top-left {{ content: none; }}
            @top-right {{ content: none; }}
            @top-center {{ content: none; }}
            @bottom-center {{ content: none; }}
        }}

        @page chapter-start {{
            @top-left {{ content: none; }}
            @top-right {{ content: none; }}
            @top-center {{ content: none; }}
        }}

        body {{
            font-family: {options.font_family};
            font-size: {options.font_size_pt}pt;
            color: #000;
            margin: 0;
            padding: 0;
        }}

        .title-page {{
            page: title;
            page-break-after: always;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: {content_h}mm;
            margin: 0;
            padding: 0;
            text-align: center;
        }}

        .title-page h1 {{
            font-size: 2.2em;
            margin-bottom: 0.4em;
            string-set: book-title content();
        }}

        .title-page .author {{
            font-size: 1.2em;
            font-style: italic;
            color: #555;
        }}

        .toc-page {{
            page: front-matter;
            page-break-after: always;
        }}

        .toc-page h2 {{
            font-size: 1.4em;
            text-align: center;
            margin-top: 2em;
            margin-bottom: 1.5em;
        }}

        .toc-page ol {{
            list-style: none;
            padding: 0;
            margin: 0;
        }}

        .toc-page li {{
            padding: 0.4em 0;
            font-size: 0.95em;
        }}

        .toc-page li a {{
            text-decoration: none;
            color: #000;
        }}

        .chapter-content img {{
            max-width: 100%;
            page-break-inside: avoid;
        }}

        .chapter-content table {{
            page-break-inside: avoid;
        }}

        .chapter-content blockquote {{
            margin: 1em 2em;
            padding-left: 1em;
            border-left: 2pt solid #ccc;
            font-style: italic;
        }}

        .chapter-content hr {{
            border: none;
            border-top: 1pt solid #ccc;
            margin: 1.5em 20%;
        }}

        .chapter-content hr.scene-break {{
            border: none;
            margin: 1.2em 0;
            text-align: center;
        }}

        .chapter-content hr.scene-break::after {{
            content: "* \\2003  * \\2003  *";
            font-size: 1.1em;
            letter-spacing: 0.3em;
            color: #555;
        }}

        .author-note {{
            border-left: 2pt solid #999;
            padding: 0.5em 1em;
            margin-bottom: 1.5em;
            font-style: italic;
            font-size: 0.9em;
            color: #444;
            page-break-inside: avoid;
        }}

        .author-note .author-note-label {{
            font-weight: bold;
            font-style: normal;
            font-size: 0.85em;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 0.3em;
            color: #555;
        }}

        .author-note p {{
            margin: 0.3em 0;
            text-indent: 0;
        }}

        @page summary {{
            size: {page_size};
            margin-top: {options.margin_top_mm}mm;
            margin-bottom: {options.margin_bottom_mm}mm;
            margin-left: {symmetric_margin}mm;
            margin-right: {symmetric_margin}mm;
            @top-left {{ content: none; }}
            @top-right {{ content: none; }}
            @top-center {{ content: none; }}
            @bottom-center {{ content: none; }}
        }}

        .summary-page {{
            page: summary;
            page-break-after: always;
            display: flex;
            align-items: center;
            justify-content: center;
            height: {content_h}mm;
            margin: 0;
            padding: 0;
        }}

        .summary-page .summary-text {{
            font-style: italic;
            font-size: 0.95em;
            color: #444;
            line-height: 1.6;
            text-align: center;
        }}

        .summary-page .summary-text p {{
            margin: 0.5em 0;
            text-indent: 0;
        }}
    """


def _book_css(page_size: str, options: BookFormatOptions) -> str:
    return f"""
        @page {{
            size: {page_size};
            margin-top: {options.margin_top_mm}mm;
            margin-bottom: {options.margin_bottom_mm}mm;

            @bottom-center {{
                content: counter(page);
                font-size: 9pt;
                color: #555;
            }}
        }}

        @page :left {{
            margin-left: {options.margin_inner_mm}mm;
            margin-right: {options.margin_outer_mm}mm;

            @top-left {{
                content: string(book-title);
                font-size: 8pt;
                font-style: italic;
                color: #777;
            }}
        }}

        @page :right {{
            margin-left: {options.margin_outer_mm}mm;
            margin-right: {options.margin_inner_mm}mm;

            @top-right {{
                content: string(chapter-title);
                font-size: 8pt;
                font-style: italic;
                color: #777;
            }}
        }}

        body {{
            line-height: 1.5;
            orphans: 3;
            widows: 3;
        }}

        .chapter {{
            page: chapter-start;
            page-break-before: always;
        }}

        .chapter-heading {{
            string-set: chapter-title content();
            font-size: 1.5em;
            margin-top: 3em;
            margin-bottom: 1.5em;
            text-align: center;
            page-break-after: avoid;
        }}

        .chapter-content p {{
            text-indent: 1.5em;
            margin: 0;
            text-align: justify;
        }}

        .chapter-content p:first-of-type {{
            text-indent: 0;
        }}
    """


def _manuscript_css(page_size: str, options: BookFormatOptions) -> str:
    return f"""
        @page {{
            size: {page_size};
            margin-top: {options.margin_top_mm}mm;
            margin-bottom: {options.margin_bottom_mm}mm;
            margin-left: {options.margin_inner_mm}mm;
            margin-right: {options.margin_outer_mm}mm;

            @bottom-center {{
                content: counter(page);
                font-size: 10pt;
                color: #555;
            }}

            @top-right {{
                content: string(book-title);
                font-size: 9pt;
                color: #777;
            }}
        }}

        body {{
            line-height: 2.0;
            orphans: 2;
            widows: 2;
        }}

        .chapter {{
            page-break-before: always;
        }}

        .chapter-heading {{
            string-set: chapter-title content();
            font-size: 1.4em;
            font-weight: bold;
            margin-top: 0;
            margin-bottom: 1em;
            text-align: left;
            page-break-after: avoid;
            border-bottom: 1pt solid #ccc;
            padding-bottom: 0.3em;
        }}

        .chapter-content p {{
            text-indent: 2em;
            margin: 0;
            text-align: left;
        }}

        .chapter-content p:first-of-type {{
            text-indent: 0;
        }}
    """


def _document_css(page_size: str, options: BookFormatOptions) -> str:
    return f"""
        @page {{
            size: {page_size};
            margin-top: {options.margin_top_mm}mm;
            margin-bottom: {options.margin_bottom_mm}mm;
            margin-left: {options.margin_inner_mm}mm;
            margin-right: {options.margin_outer_mm}mm;

            @bottom-center {{
                content: counter(page);
                font-size: 9pt;
                color: #555;
            }}
        }}

        body {{
            line-height: 1.4;
            orphans: 3;
            widows: 3;
        }}

        .doc-header {{
            text-align: center;
            border-bottom: 2pt solid #333;
            padding-bottom: 1em;
            margin-bottom: 2em;
        }}

        .doc-header h1 {{
            font-size: 1.6em;
            margin-bottom: 0.2em;
        }}

        .doc-header .author {{
            font-size: 1em;
            color: #555;
        }}

        .chapter {{
            page-break-before: always;
        }}

        .chapter:first-of-type {{
            page-break-before: avoid;
        }}

        .chapter-heading {{
            string-set: chapter-title content();
            font-size: 1.3em;
            font-weight: bold;
            margin-top: 1.5em;
            margin-bottom: 0.8em;
            text-align: left;
            page-break-after: avoid;
        }}

        .chapter-content p {{
            text-indent: 0;
            margin: 0 0 0.6em 0;
            text-align: left;
        }}
    """


def _build_css(options: BookFormatOptions) -> str:
    page_size = PAGE_SIZE_MAP.get(options.page_size, PAGE_SIZE_MAP["a5"])
    style = FORMAT_STYLE.get(options.page_size, "book")

    css = _common_css(page_size, options)

    if style == "manuscript":
        css += _manuscript_css(page_size, options)

    elif style == "document":
        css += _document_css(page_size, options)

    else:
        css += _book_css(page_size, options)

    return css


def _build_book_html(
    title: str,
    authors: list[str],
    summary: str | None,
    chapters: list[dict],
    css: str,
    style: str,
) -> str:
    escaped_title = html.escape(title)
    escaped_authors = html.escape(", ".join(authors) if authors else "Unknown")

    summary_block = ""

    if summary:
        escaped_summary = html.escape(summary).replace("\n", "<br>")
        summary_block = (
            '<div class="summary-page">'
            '<div class="summary-text"><p>' + escaped_summary + "</p></div>"
            "</div>"
        )

    toc_items = []

    for i, ch in enumerate(chapters):
        ch_title = html.escape(ch["title"])
        toc_items.append(
            '<li><a href="#chapter-' + str(i + 1) + '">' + ch_title + "</a></li>"
        )

    show_notes = style in ("manuscript", "document")

    chapter_blocks = []

    for i, ch in enumerate(chapters):
        ch_title = html.escape(ch["title"])
        pre_blocks = ""
        post_blocks = ""

        if show_notes:
            if ch.get("chapter_summary"):
                pre_blocks += (
                    '<div class="author-note">'
                    '<p class="author-note-label">Chapter Summary</p>'
                    + ch["chapter_summary"]
                    + "</div>"
                )

            if ch.get("author_note"):
                pre_blocks += (
                    '<div class="author-note">'
                    "<p class=\"author-note-label\">Author's Note</p>"
                    + ch["author_note"]
                    + "</div>"
                )

            if ch.get("author_note_end"):
                post_blocks = (
                    '<div class="author-note">'
                    '<p class="author-note-label">End Notes</p>'
                    + ch["author_note_end"]
                    + "</div>"
                )

        chapter_blocks.append(
            '<div class="chapter" id="chapter-' + str(i + 1) + '">'
            + '<h2 class="chapter-heading">' + ch_title + "</h2>"
            + pre_blocks
            + '<div class="chapter-content">' + ch["html_content"] + "</div>"
            + post_blocks
            + "</div>"
        )

    chapters_html = "".join(chapter_blocks)

    if style == "document":
        return (
            "<!DOCTYPE html>"
            '<html lang="en">'
            '<head><meta charset="utf-8">'
            "<style>" + css + "</style>"
            "</head>"
            "<body>"
            '<div class="title-page">'
            '<div class="title-content">'
            "<h1>" + escaped_title + "</h1>"
            '<p class="author">by ' + escaped_authors + "</p>"
            "</div>"
            "</div>"
            + summary_block
            + chapters_html
            + "</body>"
            "</html>"
        )

    if style == "manuscript":
        return (
            "<!DOCTYPE html>"
            '<html lang="en">'
            '<head><meta charset="utf-8">'
            "<style>" + css + "</style>"
            "</head>"
            "<body>"
            '<div class="title-page">'
            "<h1>" + escaped_title + "</h1>"
            '<p class="author">by ' + escaped_authors + "</p>"
            "</div>"
            + summary_block
            + chapters_html
            + "</body>"
            "</html>"
        )

    toc_block = (
        '<div class="toc-page">'
        "<h2>Contents</h2>"
        "<ol>" + "".join(toc_items) + "</ol>"
        "</div>"
    )

    return (
        "<!DOCTYPE html>"
        '<html lang="en">'
        '<head><meta charset="utf-8">'
        "<style>" + css + "</style>"
        "</head>"
        "<body>"
        '<div class="title-page">'
        "<h1>" + escaped_title + "</h1>"
        '<p class="author">by ' + escaped_authors + "</p>"
        "</div>"
        + toc_block
        + chapters_html
        + summary_block
        + "</body>"
        "</html>"
    )


async def generate_pdf(
    db: AsyncSession,
    fic_id: int,
    options: BookFormatOptions,
) -> tuple[str, str]:
    result = await db.execute(select(Fic).where(Fic.id == fic_id))
    fic = result.scalar_one_or_none()

    if fic is None:
        raise ValueError("Fic not found")

    author_result = await db.execute(
        select(Author).join(fic_authors).where(fic_authors.c.fic_id == fic.id)
    )
    authors = [a.name for a in author_result.scalars().all()]

    chapter_result = await db.execute(
        select(Chapter)
        .where(Chapter.fic_id == fic.id)
        .order_by(Chapter.chapter_number)
    )
    chapters_db = chapter_result.scalars().all()

    if not chapters_db:
        raise ValueError("No chapters found for this fic")

    chapter_data = []

    for ch in chapters_db:
        content = ""

        if ch.html_path and os.path.exists(ch.html_path):
            with open(ch.html_path, "r", encoding="utf-8") as f:
                raw = f.read()

            content = _prepare_chapter_html(clean_chapter_html(raw))

        chapter_data.append({
            "title": ch.title or "Chapter " + str(ch.chapter_number),
            "chapter_summary": ch.chapter_summary,
            "author_note": ch.author_note,
            "author_note_end": ch.author_note_end,
            "html_content": content,
        })

    style = FORMAT_STYLE.get(options.page_size, "book")
    css = _build_css(options)
    book_html = _build_book_html(
        title=fic.title or "Untitled",
        authors=authors,
        summary=fic.summary,
        chapters=chapter_data,
        css=css,
        style=style,
    )

    fd, temp_path = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)

    loop = asyncio.get_event_loop()

    def _render():
        from weasyprint import HTML
        HTML(string=book_html).write_pdf(temp_path)

    try:
        await loop.run_in_executor(None, _render)

    except Exception:
        if os.path.exists(temp_path):
            os.unlink(temp_path)

        try:
            from backend.services.system_log_service import create_log
            await create_log(db, "error", "export", f"PDF generation failed: \"{fic.title}\"")
            
        except Exception:
            pass

        raise

    try:
        from backend.services.system_log_service import create_log
        await create_log(db, "info", "export", f"PDF generated: \"{fic.title}\" ({len(chapters_db)} chapters, {options.page_size})")

    except Exception:
        pass

    safe_title = re.sub(r'[^\w\s\-]', '', fic.title or '').strip()[:100]
    filename = safe_title + ".pdf" if safe_title else "fic-" + str(fic_id) + ".pdf"

    return temp_path, filename
