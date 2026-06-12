from fastapi import Request


def prefers_html(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return True
    if "application/json" in accept and "text/html" not in accept:
        return False
    # Browsers and curl without Accept default to HTML for short-link visits.
    return True
