from unittest.mock import MagicMock, patch

import pytest


class FakeCookie:
    def __init__(self, name, value, domain=".archiveofourown.org", path="/"):
        self.name = name
        self.value = value
        self.domain = domain
        self.path = path


class FakeCookieJar:
    def __init__(self, cookies):
        self._cookies = cookies

    def __iter__(self):
        return iter(self._cookies)


class FakeCookies:
    def __init__(self, cookies=None):
        self.jar = FakeCookieJar(cookies or [])

    def set(self, name, value, domain=None):
        pass


class FakeResponse:
    def __init__(self, status_code=200):
        self.status_code = status_code


class FakeSession:
    def __init__(self, response=None, cookies=None):
        self._response = response or FakeResponse(200)
        self.cookies = FakeCookies(cookies or [
            FakeCookie("user_credentials", "abc123"),
            FakeCookie("_otwarchive_session", "sess"),
        ])

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def post(self, url, **kwargs):
        return self._response


@patch("curl_cffi.requests.Session")
@patch("curl_cffi.requests.errors.RequestsError", new=Exception)
def test_successful_login(mock_session_cls):
    session = FakeSession()
    mock_session_cls.return_value = session

    from backend.downloader.fanficfare_wrapper import _ao3_curl_login

    result = _ao3_curl_login(
        "user", "pass", "token123",
        "cf_clearance=abc; _otwarchive_session=xyz",
        "Mozilla/5.0",
    )

    assert result is not None
    assert any(c["name"] == "user_credentials" for c in result)


@patch("curl_cffi.requests.Session")
@patch("curl_cffi.requests.errors.RequestsError", new=Exception)
def test_login_403_returns_none(mock_session_cls):
    session = FakeSession(response=FakeResponse(403))
    mock_session_cls.return_value = session

    from backend.downloader.fanficfare_wrapper import _ao3_curl_login

    result = _ao3_curl_login("user", "pass", "token", "cookies=val", "UA")

    assert result is None


@patch("curl_cffi.requests.Session")
@patch("curl_cffi.requests.errors.RequestsError", new=Exception)
def test_login_429_retries_then_gives_up(mock_session_cls):
    session = FakeSession(response=FakeResponse(429))
    mock_session_cls.return_value = session

    from backend.downloader import fanficfare_wrapper

    original_max = fanficfare_wrapper._AO3_LOGIN_TOTAL_MAX
    fanficfare_wrapper._AO3_LOGIN_TOTAL_MAX = 0

    try:
        result = fanficfare_wrapper._ao3_curl_login("user", "pass", "token", "cookies=val", "UA")
        assert result is None
    finally:
        fanficfare_wrapper._AO3_LOGIN_TOTAL_MAX = original_max


@patch("curl_cffi.requests.Session")
@patch("curl_cffi.requests.errors.RequestsError", new=Exception)
def test_login_success_returns_cookie_dicts(mock_session_cls):
    session = FakeSession(cookies=[
        FakeCookie("user_credentials", "cred_val"),
        FakeCookie("_otwarchive_session", "sess_val"),
        FakeCookie("cf_clearance", "cf_val"),
    ])
    mock_session_cls.return_value = session

    from backend.downloader.fanficfare_wrapper import _ao3_curl_login

    result = _ao3_curl_login("user", "pass", "token", "cookies=val", "UA")

    assert result is not None
    assert len(result) == 3

    names = {c["name"] for c in result}
    assert "user_credentials" in names
    assert "_otwarchive_session" in names

    for c in result:
        assert "name" in c
        assert "value" in c
        assert "domain" in c
        assert "path" in c
