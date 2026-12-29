# Load libraries
import json
import logging
import re

import httpx

logger = logging.getLogger(__name__)


async def fetch_series_metadata(source_site: str, source_url: str) -> dict | None:
    scrapers = {
        "ao3": _scrape_ao3_series,
        "fimfiction": _scrape_fimfiction_series,
        "scribblehub": _scrape_scribblehub_series,
    }

    scraper = scrapers.get(source_site)

    if not scraper or not source_url:
        return None

    try:
        return await scraper(source_url)

    except Exception:
        logger.exception("Failed to scrape series metadata", extra={"event_type": "sync", "source_site": source_site, "details": json.dumps({"source_url": source_url})})
        return None


async def _scrape_ao3_series(url: str) -> dict | None:
    from backend.core.config import settings
    from backend.downloader.fanficfare_wrapper import FLARESOLVERR_SESSION_NAME

    flaresolverr_url = settings.FLARESOLVERR_URL

    if not flaresolverr_url:
        return None

    async with httpx.AsyncClient(timeout=90) as client:
        resp = await client.post(f"{flaresolverr_url}/v1", json={
            "cmd": "request.get",
            "url": url,
            "maxTimeout": 60000,
            "session": FLARESOLVERR_SESSION_NAME,
        })
        data = resp.json()

        if data.get("status") != "ok":
            logger.error("AO3 series scrape failed", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"url": url, "error": data.get("message")})})
            return None

        html = data["solution"]["response"]

    metadata = {}

    creator_match = re.search(r'<dl class="series meta group">.*?<dd>(.*?)</dd>', html, re.DOTALL)
    if creator_match:
        creator_html = creator_match.group(1)
        creator_name = re.search(r'>([^<]+)</a>', creator_html)

        if creator_name:
            metadata["creator"] = creator_name.group(1).strip()

    desc_match = re.search(
        r'<dt>Description:</dt>\s*<dd>\s*<blockquote[^>]*>(.*?)</blockquote>',
        html, re.DOTALL
    )
    if desc_match:
        desc_html = desc_match.group(1).strip()
        desc_text = re.sub(r'<br\s*/?>', '\n', desc_html)
        desc_text = re.sub(r'<p>(.*?)</p>', r'\1\n', desc_text, flags=re.DOTALL)
        desc_text = re.sub(r'<[^>]+>', '', desc_text)
        desc_text = desc_text.strip()

        if desc_text:
            metadata["description"] = desc_text

    begun_match = re.search(r'Series Begun:</dt>\s*<dd>([\d-]+)</dd>', html)

    if begun_match:
        metadata["date_begun"] = begun_match.group(1)

    updated_match = re.search(r'Series Updated:</dt>\s*<dd>([\d-]+)</dd>', html)

    if updated_match:
        metadata["date_updated"] = updated_match.group(1)

    words_match = re.search(r'class="words">Words:</dt>\s*<dd[^>]*>([\d,]+)</dd>', html)

    if words_match:
        metadata["word_count"] = int(words_match.group(1).replace(",", ""))

    works_match = re.search(r'class="works">Works:</dt>\s*<dd[^>]*>(\d+)</dd>', html)

    if works_match:
        metadata["work_count"] = int(works_match.group(1))

    complete_match = re.search(r'<dt>Complete:</dt>\s*<dd>(Yes|No)</dd>', html)

    if complete_match:
        metadata["is_complete"] = complete_match.group(1) == "Yes"

    bookmarks_match = re.search(r'class="bookmarks">Bookmarks:</dt>\s*<dd[^>]*>\s*<a[^>]*>([\d,]+)</a>', html)

    if bookmarks_match:
        metadata["bookmarks"] = int(bookmarks_match.group(1).replace(",", ""))

    logger.info("AO3 series metadata scraped", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"fields": list(metadata.keys())})})
    return metadata if metadata else None


async def _scrape_fimfiction_series(url: str) -> dict | None:
    series_id_match = re.search(r'/series/(\d+)', url)

    if not series_id_match:
        return None

    series_id = series_id_match.group(1)
    api_url = f"https://www.fimfiction.net/api/v2/series/{series_id}?include=stories"

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(api_url)

            if resp.status_code != 200:
                logger.error("Fimfiction API request failed", extra={"event_type": "sync", "source_site": "fimfiction", "details": json.dumps({"status_code": resp.status_code, "series_id": series_id})})
                return None

            data = resp.json()

        series_data = data.get("data", {})
        attrs = series_data.get("attributes", {})

        metadata = {}

        if attrs.get("description"):
            metadata["description"] = attrs["description"]

        if attrs.get("cover_image", {}).get("full"):
            metadata["cover_image_url"] = attrs["cover_image"]["full"]

        if attrs.get("date_created"):
            metadata["date_begun"] = attrs["date_created"][:10]

        if attrs.get("date_modified"):
            metadata["date_updated"] = attrs["date_modified"][:10]

        stories = data.get("included", [])
        if stories:
            metadata["work_count"] = len(stories)
            total_words = sum(
                s.get("attributes", {}).get("num_words", 0) for s in stories

                if s.get("type") == "story"
            )

            if total_words:
                metadata["word_count"] = total_words

        logger.info("Fimfiction series metadata scraped", extra={"event_type": "sync", "source_site": "fimfiction", "details": json.dumps({"fields": list(metadata.keys())})})
        return metadata if metadata else None

    except Exception:
        logger.exception("Fimfiction series API failed", extra={"event_type": "sync", "source_site": "fimfiction", "details": json.dumps({"series_id": series_id})})
        return None


async def _scrape_scribblehub_series(url: str) -> dict | None:
    from backend.core.config import settings

    flaresolverr_url = settings.FLARESOLVERR_URL

    if not flaresolverr_url:
        return None

    async with httpx.AsyncClient(timeout=90) as client:
        resp = await client.post(f"{flaresolverr_url}/v1", json={
            "cmd": "request.get",
            "url": url,
            "maxTimeout": 60000,
        })
        data = resp.json()

        if data.get("status") != "ok":
            logger.error("ScribbleHub series scrape failed", extra={"event_type": "sync", "source_site": "scribblehub", "details": json.dumps({"url": url, "error": data.get("message")})})
            return None

        html = data["solution"]["response"]

    metadata = {}

    desc_match = re.search(r'<div class="series_body">(.*?)</div>', html, re.DOTALL)

    if desc_match:
        desc_text = re.sub(r'<[^>]+>', '', desc_match.group(1)).strip()

        if desc_text:
            metadata["description"] = desc_text

    work_count_match = re.search(r'(\d+)\s*(?:Series|Titles|Works)', html, re.IGNORECASE)
    
    if work_count_match:
        metadata["work_count"] = int(work_count_match.group(1))

    logger.info("ScribbleHub series metadata scraped", extra={"event_type": "sync", "source_site": "scribblehub", "details": json.dumps({"fields": list(metadata.keys())})})
    return metadata if metadata else None
