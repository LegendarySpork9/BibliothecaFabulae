from backend.services.pdf_service import (
    BookFormatOptions,
    _build_book_html,
    _build_css,
    FORMAT_STYLE,
)


def _make_chapters(with_notes=False):
    chapters = [
        {
            "title": "Chapter 1",
            "chapter_summary": "A brief summary." if with_notes else None,
            "author_note": "<p>Hello readers!</p>" if with_notes else None,
            "author_note_end": "<p>See you next time.</p>" if with_notes else None,
            "html_content": "<p>Chapter one content.</p>",
        },
        {
            "title": "Chapter 2",
            "chapter_summary": None,
            "author_note": None,
            "author_note_end": None,
            "html_content": "<p>Chapter two content.</p>",
        },
    ]
    return chapters


def _generate_html(page_size, summary=None, with_notes=False):
    opts = BookFormatOptions(page_size=page_size)
    style = FORMAT_STYLE[page_size]
    css = _build_css(opts)
    return _build_book_html(
        title="Test Fic",
        authors=["Author One"],
        summary=summary,
        chapters=_make_chapters(with_notes=with_notes),
        css=css,
        style=style,
    )


def _body(html):
    start = html.index("<body>")
    end = html.index("</body>") + len("</body>")
    return html[start:end]


def test_book_format_summary_at_end():
    html = _body(_generate_html("a5", summary="A test blurb."))
    chapters_pos = html.index("chapter-1")
    summary_pos = html.index("summary-page")

    assert summary_pos > chapters_pos


def test_manuscript_format_summary_after_title():
    html = _body(_generate_html("a4", summary="A test blurb."))
    title_pos = html.index("title-page")
    summary_pos = html.index("summary-page")
    chapters_pos = html.index("chapter-1")

    assert summary_pos > title_pos
    assert summary_pos < chapters_pos


def test_document_format_summary_after_title():
    html = _body(_generate_html("letter", summary="A test blurb."))
    title_pos = html.index("title-page")
    summary_pos = html.index("summary-page")
    chapters_pos = html.index("chapter-1")

    assert summary_pos > title_pos
    assert summary_pos < chapters_pos


def test_no_summary_block_when_none():
    body = _body(_generate_html("a5", summary=None))
    assert "summary-page" not in body


def test_book_format_no_chapter_notes_in_body():
    body = _body(_generate_html("a5", with_notes=True))
    assert "author-note-label" not in body


def test_manuscript_format_includes_chapter_notes():
    body = _body(_generate_html("a4", with_notes=True))
    assert "Chapter Summary" in body
    assert "End Notes" in body


def test_document_format_includes_chapter_notes():
    body = _body(_generate_html("letter", with_notes=True))
    assert "Chapter Summary" in body
    assert "End Notes" in body


def test_book_format_has_toc():
    body = _body(_generate_html("a5"))
    assert "toc-page" in body
    assert "Contents" in body


def test_manuscript_format_no_toc():
    body = _body(_generate_html("a4"))
    assert "toc-page" not in body


def test_document_format_no_toc():
    body = _body(_generate_html("letter"))
    assert "toc-page" not in body


def test_title_page_present():
    for size in ["a5", "6x9", "a4", "letter"]:
        body = _body(_generate_html(size))
        assert "title-page" in body
        assert "Test Fic" in body
        assert "Author One" in body


def test_summary_page_no_heading():
    body = _body(_generate_html("a5", summary="Blurb text here."))
    summary_start = body.index("summary-page")
    summary_end = body.index("</div>", body.index("summary-text") + 1)
    summary_section = body[summary_start:summary_end]

    assert "<h2>" not in summary_section


def test_css_summary_page_no_page_numbers():
    opts = BookFormatOptions(page_size="a5")
    css = _build_css(opts)
    assert "@page summary" in css


def test_css_title_page_no_page_numbers():
    opts = BookFormatOptions(page_size="a5")
    css = _build_css(opts)
    assert "@page title" in css
