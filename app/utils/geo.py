from fastapi import Request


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
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return None


def get_country_label(request: Request) -> str | None:
    country_code, _ = get_geo_info(request)
    return country_code
