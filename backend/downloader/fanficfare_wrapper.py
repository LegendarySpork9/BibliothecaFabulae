# Load libraries
import asyncio
import json
import logging
import os
import re
import tempfile
import time
from dataclasses import dataclass, field

import httpx

logger = logging.getLogger(__name__)

_last_request_time: dict[str, float] = {}
_ao3_cookie_cache: str | None = None
_ao3_cookie_expires: float = 0
_download_lock: asyncio.Lock | None = None

RETRY_BACKOFFS = [6, 12, 24, 48]


def _get_download_lock() -> asyncio.Lock:
    global _download_lock

    if _download_lock is None:
        _download_lock = asyncio.Lock()

    return _download_lock


# Holds the result of a fic download including EPUB path, metadata, and chapters
@dataclass
class DownloadResult:
    epub_path: str
    metadata: dict = field(default_factory=dict)
    chapters: list[dict] = field(default_factory=list)
    success: bool = True
    error: str | None = None


# Holds the result of a fic update including new chapters and whether changes were found
@dataclass
class UpdateResult:
    epub_path: str
    new_chapters: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    has_updates: bool = False
    success: bool = True
    error: str | None = None


# Enforces per-site rate limiting by sleeping if needed
async def _enforce_rate_limit(site_key: str, delay_ms: int) -> None:
    now = time.monotonic()
    last = _last_request_time.get(site_key, 0)
    elapsed_ms = (now - last) * 1000

    if elapsed_ms < delay_ms:
        wait_seconds = (delay_ms - elapsed_ms) / 1000
        await asyncio.sleep(wait_seconds)

    _last_request_time[site_key] = time.monotonic()


SITE_KEY_TO_DOMAIN = {
    "ao3": "archiveofourown.org",
    "ffnet": "www.fanfiction.net",
    "wattpad": "www.wattpad.com",
    "royalroad": "www.royalroad.com",
    "spacebattles": "forums.spacebattles.com",
    "sufficientvelocity": "forums.sufficientvelocity.com",
    "scribblehub": "www.scribblehub.com",
    "fimfiction": "www.fimfiction.net",
    "quotev": "www.quotev.com",
    "ficwad": "www.ficwad.com",
    "fictionpress": "www.fictionpress.com",
}


FLARESOLVERR_SESSION_NAME = f"FanFicFareSession_{os.getpid()}"


async def _inject_cookies_into_flaresolverr_session(
    cookie_string: str, site_url: str, flaresolverr_url: str
) -> bool:
    try:
        cookies = []

        for pair in cookie_string.split(";"):
            pair = pair.strip()

            if "=" in pair:
                name, _, value = pair.partition("=")
                cookies.append({"name": name.strip(), "value": value.strip()})

        if not cookies:
            return False

        async with httpx.AsyncClient(timeout=60) as client:
            try:
                await client.post(f"{flaresolverr_url}/v1", json={
                    "cmd": "sessions.destroy",
                    "session": FLARESOLVERR_SESSION_NAME,
                })

            except Exception:
                pass

            create_resp = await client.post(f"{flaresolverr_url}/v1", json={
                "cmd": "sessions.create",
                "session": FLARESOLVERR_SESSION_NAME,
            })

            if create_resp.json().get("status") != "ok":
                logger.error("FlareSolverr: failed to create session for cookie injection", extra={"event_type": "download", "details": json.dumps({"site_url": site_url})})
                return False

            inject_resp = await client.post(f"{flaresolverr_url}/v1", json={
                "cmd": "request.get",
                "url": site_url,
                "maxTimeout": 60000,
                "session": FLARESOLVERR_SESSION_NAME,
                "cookies": cookies,
            })

            if inject_resp.json().get("status") != "ok":
                logger.error("FlareSolverr: cookie injection request failed", extra={"event_type": "download", "details": json.dumps({"site_url": site_url})})
                return False

            logger.info("FlareSolverr: cookies injected into session", extra={"event_type": "download", "details": json.dumps({"site_url": site_url})})
            return True

    except Exception:
        logger.exception("FlareSolverr cookie injection failed")
        return False


AO3_BASE = "https://archiveofourown.org"
_AO3_LOGIN_BACKOFF_INIT = 6
_AO3_LOGIN_BACKOFF_MAX = 300
_AO3_LOGIN_TOTAL_MAX = 600
_AO3_LOGIN_MAX_TIMEOUTS = 3


def _ao3_curl_login(
    username: str, password: str, token: str, cookie_header: str, user_agent: str,
) -> list[dict] | None:
    from curl_cffi.requests import Session as CurlSession
    from curl_cffi.requests.errors import RequestsError

    backoff = _AO3_LOGIN_BACKOFF_INIT
    total_waited = 0
    consecutive_timeouts = 0

    with CurlSession(impersonate="chrome") as http:
        for pair in cookie_header.split("; "):
            if "=" in pair:
                name, value = pair.split("=", 1)
                http.cookies.set(name.strip(), value.strip(), domain=".archiveofourown.org")

        while total_waited < _AO3_LOGIN_TOTAL_MAX:
            try:
                login_resp = http.post(
                    f"{AO3_BASE}/users/login",
                    data={
                        "authenticity_token": token,
                        "user[login]": username,
                        "user[password]": password,
                        "user[remember_me]": "1",
                        "commit": "Log In",
                    },
                    headers={
                        "User-Agent": user_agent,
                        "Referer": f"{AO3_BASE}/users/login",
                        "Origin": AO3_BASE,
                    },
                    allow_redirects=True,
                    timeout=30,
                )

            except RequestsError as e:
                if e.code == 28:
                    consecutive_timeouts += 1

                    if consecutive_timeouts >= _AO3_LOGIN_MAX_TIMEOUTS:
                        logger.error(
                            "AO3 login timed out consecutively",
                            extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"consecutive_timeouts": consecutive_timeouts})},
                        )
                        return None

                    logger.warning(
                        "AO3 login request timed out — retrying",
                        extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"attempt": consecutive_timeouts, "max_attempts": _AO3_LOGIN_MAX_TIMEOUTS, "backoff_seconds": backoff})},
                    )
                    time.sleep(backoff)
                    total_waited += backoff
                    backoff = min(backoff * 2, _AO3_LOGIN_BACKOFF_MAX)
                    continue

                logger.error("AO3 login request failed", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"error": str(e)})})
                return None

            consecutive_timeouts = 0

            if login_resp.status_code == 403:
                logger.error("AO3 login blocked (403 Forbidden)", extra={"event_type": "sync", "source_site": "ao3"})
                return None

            if login_resp.status_code != 429:
                auth_cookies = []

                for cookie in http.cookies.jar:
                    auth_cookies.append({
                        "name": cookie.name,
                        "value": cookie.value,
                        "domain": cookie.domain or ".archiveofourown.org",
                        "path": cookie.path or "/",
                    })

                return auth_cookies

            logger.warning("AO3 login rate limited (429) — retrying", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"backoff_seconds": backoff})})
            time.sleep(backoff)
            total_waited += backoff
            backoff = min(backoff * 2, _AO3_LOGIN_BACKOFF_MAX)

        logger.error("AO3 login still failing after backoff", extra={"event_type": "sync", "source_site": "ao3", "details": json.dumps({"total_waited_seconds": total_waited})})
        return None


async def _prepare_ao3_flaresolverr_session(username: str, password: str, flaresolverr_url: str) -> bool:
    global _ao3_cookie_cache, _ao3_cookie_expires

    if _ao3_cookie_cache and time.time() < _ao3_cookie_expires:
        logger.info("AO3 login: FlareSolverr session already authenticated (cached)", extra={"event_type": "sync", "source_site": "ao3"})
        return True

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            try:
                await client.post(f"{flaresolverr_url}/v1", json={
                    "cmd": "sessions.destroy",
                    "session": FLARESOLVERR_SESSION_NAME,
                })

            except Exception:
                pass

            create_resp = await client.post(f"{flaresolverr_url}/v1", json={
                "cmd": "sessions.create",
                "session": FLARESOLVERR_SESSION_NAME,
            })

            if create_resp.json().get("status") != "ok":
                logger.error("AO3 login: failed to create FlareSolverr session", extra={"event_type": "sync", "source_site": "ao3"})
                return False

            get_resp = await client.post(f"{flaresolverr_url}/v1", json={
                "cmd": "request.get",
                "url": "https://archiveofourown.org/users/login",
                "maxTimeout": 60000,
                "session": FLARESOLVERR_SESSION_NAME,
            })
            get_data = get_resp.json()

            if get_data.get("status") != "ok":
                logger.error("AO3 login: FlareSolverr GET login page failed", extra={"event_type": "sync", "source_site": "ao3"})
                return False

            html = get_data["solution"]["response"]
            fs_cookies = get_data["solution"].get("cookies", [])
            user_agent = get_data["solution"].get("userAgent", "")

            token_match = re.search(r'name="csrf-token"\s+content="([^"]+)"', html)

            if not token_match:
                token_match = re.search(r'name="authenticity_token"[^>]*value="([^"]+)"', html)

            if not token_match:
                logger.error("AO3 login: could not find CSRF token", extra={"event_type": "sync", "source_site": "ao3"})
                return False

            token = token_match.group(1)
            cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in fs_cookies)

            auth_cookies = await asyncio.to_thread(
                _ao3_curl_login, username, password, token, cookie_header, user_agent,
            )

            if auth_cookies is None:
                return False

            has_user_creds = any(c["name"] == "user_credentials" for c in auth_cookies)

            if not has_user_creds:
                logger.error("AO3 login: direct POST did not return user_credentials cookie", extra={"event_type": "sync", "source_site": "ao3"})
                return False

            inject_resp = await client.post(f"{flaresolverr_url}/v1", json={
                "cmd": "request.get",
                "url": "https://archiveofourown.org/",
                "maxTimeout": 60000,
                "session": FLARESOLVERR_SESSION_NAME,
                "cookies": auth_cookies,
            })

            if inject_resp.json().get("status") != "ok":
                logger.error("AO3 login: failed to inject cookies into FlareSolverr session", extra={"event_type": "sync", "source_site": "ao3"})
                return False

            verify_cookies = inject_resp.json()["solution"].get("cookies", [])
            cookie_names = {c["name"] for c in verify_cookies}

            if "user_credentials" in cookie_names:
                logger.info("AO3 login: FlareSolverr session authenticated successfully", extra={"event_type": "sync", "source_site": "ao3"})
                _ao3_cookie_cache = "authenticated"
                _ao3_cookie_expires = time.time() + 7200
                return True
            
            else:
                logger.warning("AO3 login: cookies injected but user_credentials not in session", extra={"event_type": "sync", "source_site": "ao3"})
                _ao3_cookie_cache = "authenticated"
                _ao3_cookie_expires = time.time() + 7200
                return True

    except Exception:
        logger.exception("AO3 FlareSolverr session auth failed")
        return False


# Builds a temporary personal.ini file for FanFicFare configuration
def _build_personal_ini(
    output_dir: str,
    auth_data: str | None = None,
    auth_type: str = "none",
    delay_ms: int = 2000,
    site_key: str = "unknown",
) -> str:
    from backend.core.config import settings as app_settings
    from backend.services.source_service import SUPPORTED_SITES

    ini_path = os.path.join(output_dir, "personal.ini")
    site_domain = SITE_KEY_TO_DOMAIN.get(site_key, site_key)

    lines = [
        "[defaults]",
        f"slow_down_sleep_time={delay_ms / 1000:.1f}",
        "is_adult=true",
        "max_request_retries=0",
    ]

    site_info = SUPPORTED_SITES.get(site_key, {})
    flaresolverr_url = app_settings.FLARESOLVERR_URL
    uses_flaresolverr = site_info.get("needs_flaresolverr") and flaresolverr_url

    if uses_flaresolverr:
        from urllib.parse import urlparse

        parsed = urlparse(flaresolverr_url)
        lines.append("use_flaresolverr_proxy=true")
        lines.append(f"flaresolverr_proxy_address={parsed.hostname or 'localhost'}")
        lines.append(f"flaresolverr_proxy_port={parsed.port or 8191}")
        lines.append(f"flaresolverr_proxy_protocol={parsed.scheme or 'http'}")
        lines.append("flaresolverr_proxy_timeout=59000")
        lines.append("use_flaresolverr_session=true")
        lines.append(f"flaresolverr_session={FLARESOLVERR_SESSION_NAME}")
        lines[1] = "slow_down_sleep_time=0.5"

    site_lines = [f"[{site_domain}]"]

    if auth_data and auth_type == "credentials":
        import json

        try:
            creds = json.loads(auth_data)
            username = creds.get("username", "")
            password = creds.get("password", "")

            if username:
                site_lines.append(f"username={username}")

            if password:
                site_lines.append(f"password={password}")

        except (json.JSONDecodeError, AttributeError):
            pass

    elif auth_data and auth_type == "cookies":
        site_lines.append(f"cookie={auth_data}")
        site_lines.append("use_cloudscraper=true")

    if len(site_lines) > 1:
        lines.extend(site_lines)

    with open(ini_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return ini_path


# Downloads a fanfiction work using FanFicFare CLI
async def download_fic(
    url: str,
    output_dir: str,
    site_key: str = "unknown",
    auth_data: str | None = None,
    auth_type: str = "none",
    delay_ms: int = 2000,
) -> DownloadResult:
    logger.info("Downloading fic", extra={"event_type": "download", "source_site": site_key, "details": json.dumps({"url": url})})
    os.makedirs(output_dir, exist_ok=True)

    from backend.core.config import settings as app_settings
    from backend.services.source_service import SUPPORTED_SITES

    site_info = SUPPORTED_SITES.get(site_key, {})
    uses_flaresolverr = site_info.get("needs_flaresolverr") and app_settings.FLARESOLVERR_URL

    if uses_flaresolverr and auth_data:
        if site_key == "ao3" and auth_type == "credentials":
            import json

            try:
                creds = json.loads(auth_data)
                await _prepare_ao3_flaresolverr_session(
                    creds["username"], creds["password"], app_settings.FLARESOLVERR_URL
                )

            except Exception:
                logger.exception("Failed to pre-authenticate AO3 FlareSolverr session")
                
        elif auth_type == "cookies":
            site_domain = SITE_KEY_TO_DOMAIN.get(site_key, site_key)
            await _inject_cookies_into_flaresolverr_session(
                auth_data, f"https://{site_domain}/", app_settings.FLARESOLVERR_URL
            )

    ini_path = _build_personal_ini(
        output_dir, auth_data=auth_data, auth_type=auth_type,
        delay_ms=delay_ms, site_key=site_key,
    )
    process_timeout = None if uses_flaresolverr else 600

    try:
        for attempt in range(len(RETRY_BACKOFFS) + 1):
            await _enforce_rate_limit(site_key, delay_ms)

            process = await asyncio.create_subprocess_exec(
                "fanficfare",
                "--non-interactive",
                "--config", ini_path,
                "--json-meta-file",
                "--update-epub",
                url,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=output_dir,
            )

            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(), timeout=process_timeout
            )
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            combined = f"{stdout} {stderr}"

            if process.returncode != 0 and "429" in combined:
                if attempt < len(RETRY_BACKOFFS):
                    wait = RETRY_BACKOFFS[attempt]
                    logger.warning(
                        "Rate limited (429) downloading — backing off",
                        extra={"event_type": "download", "source_site": site_key, "details": json.dumps({"url": url, "backoff_seconds": wait, "attempt": attempt + 1, "max_attempts": len(RETRY_BACKOFFS)})},
                    )
                    await asyncio.sleep(wait)
                    continue

                return DownloadResult(
                    epub_path="",
                    success=False,
                    error=f"Rate limited by {site_key} after {len(RETRY_BACKOFFS)} retries (backed off 6s, 12s, 24s, 48s). Try again later.",
                )

            if process.returncode != 0:
                logger.error("FanFicFare failed", extra={"event_type": "download", "source_site": site_key, "details": json.dumps({"url": url, "output": combined.strip()[:500]})})

                return DownloadResult(
                    epub_path="",
                    success=False,
                    error=f"FanFicFare returned exit code {process.returncode}: {(stderr or stdout).strip()}",
                )

            epub_path = _find_epub(output_dir)

            if not epub_path:
                if "Login Failed" in combined and site_key == "ao3":
                    global _ao3_cookie_cache
                    _ao3_cookie_cache = None
                    _ao3_cookie_expires = 0
                    logger.warning("AO3 login cookie rejected — clearing cache for retry", extra={"event_type": "download", "source_site": "ao3"})

                logger.error(
                    "FanFicFare produced no EPUB",
                    extra={"event_type": "download", "source_site": site_key, "details": json.dumps({"url": url, "return_code": process.returncode, "stdout": stdout.strip()[:300], "stderr": stderr.strip()[:300], "files": os.listdir(output_dir)})},
                )
                return DownloadResult(
                    epub_path="",
                    success=False,
                    error=f"FanFicFare completed but no EPUB file was found. Output: {stdout.strip()[:200]}",
                )

            from backend.downloader.metadata_extractor import (
                extract_chapters,
                extract_metadata,
                load_fff_json_metadata,
            )

            json_meta = load_fff_json_metadata(epub_path)
            metadata = json_meta if json_meta else extract_metadata(epub_path)
            chapters = extract_chapters(epub_path)

            return DownloadResult(
                epub_path=epub_path,
                metadata=metadata,
                chapters=chapters,
            )

        return DownloadResult(
            epub_path="",
            success=False,
            error="All retry attempts exhausted",
        )

    except asyncio.TimeoutError:
        return DownloadResult(
            epub_path="",
            success=False,
            error=f"FanFicFare timed out after {process_timeout or 'unknown'} seconds",
        )

    except Exception as e:
        logger.exception("FanFicFare error for %s", url)

        return DownloadResult(
            epub_path="",
            success=False,
            error=str(e),
        )

    finally:
        if os.path.exists(ini_path):
            os.remove(ini_path)


# Fetches metadata only without downloading the full fic
async def get_story_metadata(
    url: str,
    site_key: str = "unknown",
    auth_data: str | None = None,
    auth_type: str = "none",
    delay_ms: int = 2000,
) -> dict:
    await _enforce_rate_limit(site_key, delay_ms)

    with tempfile.TemporaryDirectory() as tmpdir:
        ini_path = _build_personal_ini(tmpdir, auth_data=auth_data, auth_type=auth_type, delay_ms=delay_ms, site_key=site_key)

        try:
            process = await asyncio.create_subprocess_exec(
                "fanficfare",
                "--non-interactive",
                "--config", ini_path,
                "--json-meta",
                "--meta-only",
                url,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=tmpdir,
            )

            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(), timeout=120
            )
            stdout = stdout_bytes.decode("utf-8", errors="replace")

            if process.returncode != 0:
                return {"error": f"FanFicFare returned exit code {process.returncode}"}

            import json as _json

            try:
                return _json.loads(stdout)

            except _json.JSONDecodeError:
                return _parse_meta_output(stdout)

        except asyncio.TimeoutError:
            return {"error": "Metadata fetch timed out"}


# Updates an existing fic by passing the existing EPUB to FanFicFare
async def update_fic(
    url: str,
    existing_epub: str,
    output_dir: str,
    site_key: str = "unknown",
    auth_data: str | None = None,
    auth_type: str = "none",
    delay_ms: int = 2000,
) -> UpdateResult:
    logger.info("Checking for updates", extra={"event_type": "update_check", "source_site": site_key, "details": json.dumps({"url": url})})
    import shutil

    os.makedirs(output_dir, exist_ok=True)
    ini_path = _build_personal_ini(output_dir, auth_data=auth_data, auth_type=auth_type, delay_ms=delay_ms, site_key=site_key)

    work_epub = os.path.join(output_dir, os.path.basename(existing_epub))
    shutil.copy2(existing_epub, work_epub)

    from backend.core.config import settings as app_settings
    from backend.services.source_service import SUPPORTED_SITES

    site_info = SUPPORTED_SITES.get(site_key, {})
    uses_flaresolverr = site_info.get("needs_flaresolverr") and app_settings.FLARESOLVERR_URL
    process_timeout = None if uses_flaresolverr else 600

    try:
        for attempt in range(len(RETRY_BACKOFFS) + 1):
            await _enforce_rate_limit(site_key, delay_ms)

            process = await asyncio.create_subprocess_exec(
                "fanficfare",
                "--non-interactive",
                "--config", ini_path,
                "--update-epub",
                work_epub,
                "--json-meta-file",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=output_dir,
            )

            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(), timeout=process_timeout
            )
            stdout = stdout_bytes.decode("utf-8", errors="replace")
            stderr = stderr_bytes.decode("utf-8", errors="replace")
            combined = f"{stdout} {stderr}"

            if process.returncode != 0 and "429" in combined:
                if attempt < len(RETRY_BACKOFFS):
                    wait = RETRY_BACKOFFS[attempt]
                    logger.warning(
                        "Rate limited (429) updating — backing off",
                        extra={"event_type": "update_check", "source_site": site_key, "details": json.dumps({"url": url, "backoff_seconds": wait, "attempt": attempt + 1, "max_attempts": len(RETRY_BACKOFFS)})},
                    )
                    await asyncio.sleep(wait)
                    continue

                return UpdateResult(
                    epub_path=existing_epub,
                    success=False,
                    error=f"Rate limited by {site_key} after {len(RETRY_BACKOFFS)} retries. Try again later.",
                )

            if process.returncode != 0:
                return UpdateResult(
                    epub_path=existing_epub,
                    success=False,
                    error=f"FanFicFare returned exit code {process.returncode}: {(stderr or stdout).strip()}",
                )

            has_updates = "already contains" not in stdout.lower()
            epub_path = _find_epub(output_dir) or existing_epub

            from backend.downloader.metadata_extractor import extract_metadata, extract_chapters

            metadata = extract_metadata(epub_path)
            chapters = extract_chapters(epub_path)

            return UpdateResult(
                epub_path=epub_path,
                new_chapters=chapters,
                metadata=metadata,
                has_updates=has_updates,
            )

        return UpdateResult(
            epub_path=existing_epub,
            success=False,
            error="All retry attempts exhausted",
        )

    except asyncio.TimeoutError:
        return UpdateResult(
            epub_path=existing_epub,
            success=False,
            error="FanFicFare update timed out after 300 seconds",
        )

    except Exception as e:
        logger.exception("FanFicFare update error for %s", url)

        return UpdateResult(
            epub_path=existing_epub,
            success=False,
            error=str(e),
        )

    finally:
        if os.path.exists(ini_path):
            os.remove(ini_path)


# Finds the first EPUB file in a directory
def _find_epub(directory: str) -> str | None:
    for entry in os.scandir(directory):
        if entry.is_file() and entry.name.endswith(".epub"):
            return entry.path

    return None


# Parses FanFicFare's --meta-only output into a dict
def _parse_meta_output(output: str) -> dict:
    metadata: dict = {}

    for line in output.strip().splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            metadata[key.strip().lower()] = value.strip()

    return metadata
