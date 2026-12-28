"""Device, OS and browser names from a User-Agent header."""

import re
from functools import lru_cache
from typing import NamedTuple


class ClientInfo(NamedTuple):
    device: str
    os: str
    browser: str
    is_bot: bool


# "(?<!cu)bot": Cubot is a phone brand.
_BOT = re.compile(
    r"(?<!cu)bot\b|bot/|crawl|spider|slurp|facebookexternalhit|facebookcatalog|meta-external"
    r"|whatsapp/|skypeuripreview|bingpreview|google-inspectiontool|headless|lighthouse"
    r"|curl/|wget/|python|httpx|aiohttp|go-http-client|okhttp|axios|node-fetch|java/|postman",
    re.IGNORECASE,
)

# First match wins, so apps and Chromium forks come before Chrome and Safari.
_BROWSERS = [
    (re.compile(pattern), name)
    for pattern, name in (
        (r"Telegram", "Telegram In-App"),
        (r"Instagram", "Instagram In-App"),
        (r"FBAN|FBAV|FB_IAB", "Facebook In-App"),
        (r"musical_ly|BytedanceWebview|TikTok", "TikTok In-App"),
        (r"\bLine/", "LINE In-App"),
        (r"Edg(e|A|iOS)?/", "Edge"),
        (r"OPR/|Opera|OPiOS", "Opera"),
        (r"SamsungBrowser/", "Samsung Internet"),
        (r"Firefox/|FxiOS/", "Firefox"),
        (r"Chrome/|CriOS/|Chromium/", "Chrome"),
        (r"Version/.*Safari/", "Safari"),
        (r"iPhone|iPad|iPod", "iOS In-App"),
    )
]

_SYSTEMS = [
    (re.compile(pattern), name)
    for pattern, name in (
        (r"iPhone|iPad|iPod", "iOS"),
        (r"Android", "Android"),
        (r"Windows", "Windows"),
        (r"Macintosh|Mac OS X", "macOS"),
        (r"CrOS", "ChromeOS"),
        (r"Linux|X11", "Linux"),
    )
]


def _first_match(rules: list[tuple[re.Pattern, str]], value: str) -> str:
    return next((name for pattern, name in rules if pattern.search(value)), "Other")


def _device(user_agent: str, system: str) -> str:
    if "iPad" in user_agent or "Tablet" in user_agent:
        return "tablet"
    if system == "Android":
        return "mobile" if "Mobile" in user_agent else "tablet"
    if system == "iOS":
        return "mobile"
    return "other" if system == "Other" else "desktop"


@lru_cache(maxsize=4096)
def parse_user_agent(user_agent: str | None) -> ClientInfo:
    """A missing User-Agent counts as a bot: browsers always send one."""
    value = user_agent or ""
    system = _first_match(_SYSTEMS, value)
    is_bot = not value or bool(_BOT.search(value))
    return ClientInfo(
        device=_device(value, system),
        os=system,
        browser="Other" if is_bot else _first_match(_BROWSERS, value),
        is_bot=is_bot,
    )
