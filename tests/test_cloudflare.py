# Load libraries
import ipaddress
from unittest.mock import MagicMock, patch

import pytest

from backend.core import cloudflare


@pytest.fixture(autouse=True)
def _reset_networks():
    original = cloudflare._cf_networks[:]
    yield
    cloudflare._cf_networks[:] = original


def _mock_response(text, status_code=200):
    resp = MagicMock()
    resp.text = text
    resp.status_code = status_code
    resp.raise_for_status = MagicMock()
    return resp


def test_load_cloudflare_ips_populates_networks():
    ipv4_text = "173.245.48.0/20\n103.21.244.0/22\n"
    ipv6_text = "2400:cb00::/32\n"

    def fake_get(url, **kwargs):
        if "v4" in url:
            return _mock_response(ipv4_text)
        return _mock_response(ipv6_text)

    with patch("backend.core.cloudflare.httpx.get", side_effect=fake_get):
        cloudflare.load_cloudflare_ips()

    assert len(cloudflare._cf_networks) == 3
    assert ipaddress.ip_network("173.245.48.0/20") in cloudflare._cf_networks
    assert ipaddress.ip_network("2400:cb00::/32") in cloudflare._cf_networks


def test_load_cloudflare_ips_handles_network_failure():
    cloudflare._cf_networks[:] = []

    with patch("backend.core.cloudflare.httpx.get", side_effect=ConnectionError("offline")):
        cloudflare.load_cloudflare_ips()

    assert cloudflare._cf_networks == []


def test_load_cloudflare_ips_partial_failure():
    ipv4_text = "173.245.48.0/20\n"

    def fake_get(url, **kwargs):
        if "v4" in url:
            return _mock_response(ipv4_text)
        raise ConnectionError("v6 unreachable")

    with patch("backend.core.cloudflare.httpx.get", side_effect=fake_get):
        cloudflare.load_cloudflare_ips()

    assert len(cloudflare._cf_networks) == 1


def test_is_cloudflare_ip_returns_true_for_match():
    cloudflare._cf_networks[:] = [ipaddress.ip_network("173.245.48.0/20")]

    assert cloudflare.is_cloudflare_ip("173.245.48.1") is True
    assert cloudflare.is_cloudflare_ip("173.245.63.255") is True


def test_is_cloudflare_ip_returns_false_for_non_match():
    cloudflare._cf_networks[:] = [ipaddress.ip_network("173.245.48.0/20")]

    assert cloudflare.is_cloudflare_ip("192.168.1.1") is False
    assert cloudflare.is_cloudflare_ip("10.0.0.1") is False


def test_is_cloudflare_ip_returns_false_when_no_ranges():
    cloudflare._cf_networks[:] = []

    assert cloudflare.is_cloudflare_ip("173.245.48.1") is False


def test_is_cloudflare_ip_returns_false_for_invalid_ip():
    cloudflare._cf_networks[:] = [ipaddress.ip_network("173.245.48.0/20")]

    assert cloudflare.is_cloudflare_ip("not-an-ip") is False
    assert cloudflare.is_cloudflare_ip("") is False


def test_is_cloudflare_ip_ipv6():
    cloudflare._cf_networks[:] = [ipaddress.ip_network("2400:cb00::/32")]

    assert cloudflare.is_cloudflare_ip("2400:cb00::1") is True
    assert cloudflare.is_cloudflare_ip("2600:cb00::1") is False
