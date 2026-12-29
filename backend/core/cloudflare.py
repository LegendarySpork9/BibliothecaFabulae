# Load libraries
import ipaddress
import json
import logging

import httpx

logger = logging.getLogger(__name__)

_CF_IPV4_URL = "https://www.cloudflare.com/ips-v4"
_CF_IPV6_URL = "https://www.cloudflare.com/ips-v6"

_cf_networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []


def load_cloudflare_ips() -> None:
    global _cf_networks
    networks = []

    for url in (_CF_IPV4_URL, _CF_IPV6_URL):
        try:
            resp = httpx.get(url, timeout=10)
            resp.raise_for_status()

            for line in resp.text.strip().splitlines():
                line = line.strip()

                if line:
                    networks.append(ipaddress.ip_network(line))

        except Exception:
            logger.warning(
                "Failed to fetch Cloudflare IP ranges",
                extra={"event_type": "general", "details": json.dumps({"url": url})},
            )

    if networks:
        _cf_networks = networks
        logger.info(
            "Loaded Cloudflare IP ranges",
            extra={"event_type": "general", "details": json.dumps({"range_count": len(_cf_networks)})},
        )

    else:
        logger.warning("No Cloudflare IP ranges loaded — CF trust mode will reject all requests", extra={"event_type": "general"})


def is_cloudflare_ip(ip_str: str) -> bool:
    if not _cf_networks:
        return False

    try:
        addr = ipaddress.ip_address(ip_str)
        
    except ValueError:
        return False

    return any(addr in network for network in _cf_networks)
