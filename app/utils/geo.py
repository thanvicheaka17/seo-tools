import ipaddress
import logging
import os
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path
from typing import NamedTuple

from fastapi import Request

logger = logging.getLogger("uvicorn.error")


class Location(NamedTuple):
    country_code: str | None = None
    region: str | None = None
    city: str | None = None


def get_geo_info(request: Request) -> tuple[str | None, str | None]:
    country_code = (
        request.headers.get("x-vercel-ip-country")
        or request.headers.get("cf-ipcountry")
        or request.headers.get("cloudfront-viewer-country")
    )
    region = request.headers.get("x-vercel-ip-country-region")
    return country_code, region


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    value = forwarded.split(",")[0].strip() if forwarded else None
    if not value and request.client:
        value = request.client.host
    try:
        return str(ipaddress.ip_address(value)) if value else None
    except ValueError:  # clients can send anything in the header
        return None


@lru_cache(maxsize=1)
def _city_database():
    """GeoLite2 reader, or None. `camoufox fetch` downloads the file (see the Dockerfiles)."""
    path = os.environ.get("GEOIP_DB_PATH")
    if not path:
        spec = find_spec("camoufox")
        if not spec or not spec.origin:
            return None
        path = Path(spec.origin).parent / "GeoLite2-City.mmdb"
    try:
        from geoip2.database import Reader

        return Reader(path)
    except (ImportError, OSError, ValueError) as exc:
        logger.warning("Click cities are off, no GeoIP database: %s", exc)
        return None


def lookup_ip_location(ip_address: str | None) -> Location:
    """Looked up in a local file: visitor addresses are not sent to another service."""
    reader = _city_database() if ip_address else None
    if reader is None:
        return Location()
    from geoip2.errors import AddressNotFoundError

    try:
        found = reader.city(ip_address)
    except AddressNotFoundError:  # private addresses, for example
        return Location()
    return Location(
        country_code=found.country.iso_code,
        region=found.subdivisions.most_specific.name,
        city=found.city.name,
    )


def get_click_location(request: Request, ip_address: str | None) -> Location:
    """The CDN's headers win; the IP address fills in what they leave out."""
    country_code, region = get_geo_info(request)
    found = lookup_ip_location(ip_address)
    if country_code and found.country_code and country_code != found.country_code:
        return Location(country_code, region)  # don't pair a city with another country
    return Location(
        country_code=country_code or found.country_code,
        region=region or found.region,
        city=found.city,
    )


def get_country_label(request: Request) -> str | None:
    country_code, _ = get_geo_info(request)
    return country_code
