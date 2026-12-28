from difflib import SequenceMatcher

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

USER_AGENTS = {
    "chrome": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120",
    "googlebot": "Googlebot/2.1 (+http://www.google.com/bot.html)",
    "mobile": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X)",
}

REFERRERS = {
    "direct": None,
    "google": "https://www.google.com/",
}


def parse_list(param: str | None, default: list[str]) -> list[str]:
    if not param:
        return default
    return [x.strip().lower() for x in param.split(",")]


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def fetch_requests(url: str, ua: str, ref: str | None) -> dict:
    headers = {"User-Agent": ua}
    if ref:
        headers["Referer"] = ref

    try:
        r = requests.get(url, headers=headers, timeout=10, allow_redirects=True)
        return {"final_url": r.url, "html": r.text}
    except Exception:
        return {"final_url": "", "html": ""}


def fetch_playwright(url: str, ua: str, ref: str | None) -> dict:
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(user_agent=ua)
            page = context.new_page()

            if ref:
                page.goto(url, referer=ref, timeout=15000)
            else:
                page.goto(url, timeout=15000)

            return {"final_url": page.url, "html": page.content()}
    except Exception:
        return {"final_url": "", "html": ""}


def fetch(url: str, profile: dict) -> dict:
    if profile["js"]:
        return fetch_playwright(url, profile["user_agent"], profile["referrer"])
    return fetch_requests(url, profile["user_agent"], profile["referrer"])


def build_profiles(ua_list: list[str], ref_list: list[str], js_list: list[str]) -> list[dict]:
    profiles = []
    for ua in ua_list:
        for ref in ref_list:
            for js in js_list:
                profiles.append(
                    {
                        "name": f"{ua}_{ref}_{js}",
                        "user_agent": USER_AGENTS.get(ua, USER_AGENTS["chrome"]),
                        "referrer": REFERRERS.get(ref),
                        "js": js == "on",
                    }
                )
    return profiles


def normalize(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    title = soup.title.string if soup.title else ""

    return {"text": text, "title": title}


def analyze(results: dict) -> tuple[list[dict], float]:
    base_key = list(results.keys())[0]
    base = normalize(results[base_key]["html"])

    report = []
    cloaking_hits = 0

    for key, data in results.items():
        if key == base_key:
            continue

        target = normalize(data["html"])

        sim = similarity(base["text"], target["text"])
        redirect_diff = results[base_key]["final_url"] != data["final_url"]

        status = "CLEAN"
        reason = ""

        if redirect_diff or sim < 0.6:
            status = "CLOAKING"
            cloaking_hits += 1
            reason = "Redirect or major content mismatch"
        elif sim < 0.85:
            status = "SUSPICIOUS"
            reason = "Partial difference"
        elif "js" in key and sim < 0.95:
            status = "DYNAMIC"
            reason = "JS rendering difference"

        report.append(
            {
                "test": key,
                "similarity": round(sim * 100, 2),
                "status": status,
                "reason": reason,
            }
        )

    confidence = (cloaking_hits / max(len(results) - 1, 1)) * 100
    return report, confidence


def summarize(confidence: float) -> dict:
    if confidence > 50:
        return {"status": "🔴 CLOAKING DETECTED", "risk": "HIGH"}
    if confidence > 20:
        return {"status": "🟡 SUSPICIOUS", "risk": "MEDIUM"}
    return {"status": "🟢 CLEAN", "risk": "LOW"}


class CloakingService:
    """Compares live pages. It has no database table, so no repository."""

    def scan(
        self,
        url: str,
        user_agent: str | None = None,
        referrer: str | None = None,
        js: str | None = None,
    ) -> dict:
        """Fetch the page as different visitors and compare what each one gets."""
        ua_list = parse_list(user_agent, ["chrome", "googlebot", "mobile"])
        ref_list = parse_list(referrer, ["direct", "google"])
        js_list = parse_list(js, ["off", "on"])

        profiles = build_profiles(ua_list, ref_list, js_list)

        results = {}
        for profile in profiles:
            results[profile["name"]] = fetch(url, profile)

        report, confidence = analyze(results)
        summary = summarize(confidence)

        return {
            "url": url,
            "config": {
                "user_agent": ua_list,
                "referrer": ref_list,
                "js": js_list,
            },
            "summary": {
                "status": summary["status"],
                "confidence": round(confidence, 2),
                "risk": summary["risk"],
            },
            "results": report,
        }
