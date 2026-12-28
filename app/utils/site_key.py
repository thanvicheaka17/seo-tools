def site_key(netloc: str) -> str:
    """Normalize host for grouping and same-site checks: lowercase, strip leading ``www.``, keep port."""
    n = (netloc or "").strip().lower()
    if not n:
        return ""
    if ":" in n:
        h, p = n.split(":", 1)
    else:
        h, p = n, None
    if h.startswith("www."):
        h = h[4:]
    return f"{h}:{p}" if p is not None else h


def is_safe_key(key: str) -> bool:
    """Whether a site key can be used as a folder name."""
    return bool(key) and ".." not in key and "/" not in key and "\\" not in key
