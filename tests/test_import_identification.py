# Load libraries
import pytest

from backend.services.import_service import identify_source_site


def test_ao3_standard_url():
    result = identify_source_site("https://archiveofourown.org/works/12345678")
    assert result == ("ao3", "12345678")


def test_ao3_url_with_chapter():
    result = identify_source_site("https://archiveofourown.org/works/99999/chapters/123456")
    assert result == ("ao3", "99999")


def test_ao3_url_without_www():
    result = identify_source_site("https://archiveofourown.org/works/55555")
    assert result == ("ao3", "55555")


def test_ffnet_standard_url():
    result = identify_source_site("https://www.fanfiction.net/s/8765432/1/Some-Story-Title")
    assert result == ("ffnet", "8765432")


def test_ffnet_url_without_www():
    result = identify_source_site("https://fanfiction.net/s/1234567")
    assert result == ("ffnet", "1234567")


def test_ffnet_url_with_chapter():
    result = identify_source_site("https://www.fanfiction.net/s/4444444/5/Chapter-Five")
    assert result == ("ffnet", "4444444")


def test_invalid_url_returns_none():
    result = identify_source_site("https://example.com/story/123")
    assert result is None


def test_empty_url_returns_none():
    result = identify_source_site("")
    assert result is None


def test_unrelated_domain_returns_none():
    result = identify_source_site("https://google.com/search?q=fanfic")
    assert result is None


def test_fimfiction_url():
    result = identify_source_site("https://www.fimfiction.net/story/42/my-little-story")
    assert result == ("fimfiction", "42")


def test_royalroad_url():
    result = identify_source_site("https://www.royalroad.com/fiction/99887/story-title")
    assert result == ("royalroad", "99887")


def test_wattpad_story_url():
    result = identify_source_site("https://www.wattpad.com/story/11223344-title")
    assert result == ("wattpad", "11223344")


def test_scribblehub_url():
    result = identify_source_site("https://www.scribblehub.com/series/77777/title/")
    assert result == ("scribblehub", "77777")


def test_spacebattles_url():
    result = identify_source_site("https://forums.spacebattles.com/threads/story-title.654321/")
    assert result == ("spacebattles", "654321")


def test_sufficientvelocity_url():
    result = identify_source_site("https://forums.sufficientvelocity.com/threads/my-story.111222/")
    assert result == ("sufficientvelocity", "111222")


def test_ao3_returns_correct_id_type():
    result = identify_source_site("https://archiveofourown.org/works/777777")
    assert result is not None
    site_key, source_id = result
    assert isinstance(site_key, str)
    assert isinstance(source_id, str)
    assert source_id == "777777"
