from html import escape

LINK_ERROR_PAGES = {
    "deactivated": {
        "status": 403,
        "code": "403",
        "title": "Link deactivated",
        "headline": "This link has been deactivated",
        "message": "The owner disabled this short link. It is no longer accepting visits.",
        "accent": "#f87171",
        "accent_soft": "rgba(248, 113, 113, 0.12)",
        "icon": "pause",
    },
    "expired": {
        "status": 410,
        "code": "410",
        "title": "Link expired",
        "headline": "This link has expired",
        "message": "This short link reached its expiry date and is no longer available.",
        "accent": "#fbbf24",
        "accent_soft": "rgba(251, 191, 36, 0.12)",
        "icon": "clock",
    },
    "not_found": {
        "status": 404,
        "code": "404",
        "title": "Link not found",
        "headline": "Short link not found",
        "message": "We could not find a link matching this address. It may have been deleted.",
        "accent": "#818cf8",
        "accent_soft": "rgba(129, 140, 248, 0.12)",
        "icon": "search",
    },
}


def render_link_error_page(
    reason: str,
    *,
    short_code: str | None = None,
    home_url: str = "/",
) -> tuple[str, int]:
    page = LINK_ERROR_PAGES.get(reason, LINK_ERROR_PAGES["not_found"])
    code_label = f"/{escape(short_code)}" if short_code else None

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(page["title"])} — SEO Toolkit</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      min-height: 100vh;
      font-family: "Inter", ui-sans-serif, system-ui, sans-serif;
      background: #020617;
      color: #e2e8f0;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 1.5rem;
    }}
    .bg {{
      position: fixed;
      inset: 0;
      overflow: hidden;
      pointer-events: none;
    }}
    .bg span {{
      position: absolute;
      border-radius: 9999px;
      filter: blur(80px);
    }}
    .bg .a {{ top: -8rem; left: -8rem; width: 24rem; height: 24rem; background: rgba(99, 102, 241, 0.08); }}
    .bg .b {{ top: 20%; right: -8rem; width: 24rem; height: 24rem; background: rgba(139, 92, 246, 0.08); }}
    .card {{
      justify-content: center;
      display: flex;
      flex-direction: column;
      align-items: center;
      position: relative;
      width: 100%;
      max-width: 28rem;
      border: 1px solid #1e293b;
      border-radius: 1rem;
      background: rgba(15, 23, 42, 0.85);
      backdrop-filter: blur(12px);
      padding: 2rem;
      box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.45);
    }}
    .icon {{
      width: 3rem;
      height: 3rem;
      border-radius: 0.75rem;
      display: flex;
      align-items: center;
      justify-content: center;
      background: {page["accent_soft"]};
      color: {page["accent"]};
      margin-bottom: 1.25rem;
    }}
    .status {{
      display: inline-block;
      font-size: 0.6875rem;
      font-weight: 600;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: {page["accent"]};
      margin-bottom: 0.5rem;
    }}
    h1 {{
      font-size: 1.375rem;
      font-weight: 700;
      color: #fff;
      letter-spacing: -0.02em;
      margin-bottom: 0.75rem;
    }}
    p {{
      font-size: 0.9375rem;
      line-height: 1.6;
      color: #94a3b8;
      margin-bottom: 1.25rem;
    }}
    .code {{
      display: inline-block;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.8125rem;
      color: #cbd5e1;
      background: #0f172a;
      border: 1px solid #334155;
      border-radius: 0.5rem;
      padding: 0.375rem 0.625rem;
      margin-bottom: 1.5rem;
    }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
    }}
    a {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border-radius: 0.5rem;
      padding: 0.625rem 1rem;
      font-size: 0.875rem;
      font-weight: 600;
      text-decoration: none;
      transition: background 0.15s, border-color 0.15s;
    }}
    .primary {{
      background: #4f46e5;
      color: #fff;
      box-shadow: 0 10px 15px -3px rgba(79, 70, 229, 0.25);
    }}
    .primary:hover {{ background: #6366f1; }}
    .secondary {{
      border: 1px solid #334155;
      background: rgba(30, 41, 59, 0.6);
      color: #cbd5e1;
    }}
    .secondary:hover {{
      border-color: #475569;
      background: #1e293b;
    }}
    .brand {{
      margin-top: 1.75rem;
      padding-top: 1.25rem;
      border-top: 1px solid #1e293b;
      font-size: 0.75rem;
      color: #64748b;
    }}
  </style>
</head>
<body>
  <div class="bg"><span class="a"></span><span class="b"></span></div>
  <main class="card">
    <div class="icon">{_icon_svg(page["icon"])}</div>
    <span class="status">Error {page["code"]}</span>
    <h1>{escape(page["headline"])}</h1>
    <p style="text-align: center; margin-bottom: 0;">{escape(page["message"])}</p>
  </main>
</body>
</html>"""
    return html, page["status"]


def _icon_svg(kind: str) -> str:
    icons = {
        "pause": '<svg width="24" height="24" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5"><path stroke-linecap="round" stroke-linejoin="round" d="M14.25 9v6m-4.5 0V9M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>',
        "clock": '<svg width="24" height="24" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>',
        "search": '<svg width="24" height="24" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5"><path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" /></svg>',
    }
    return icons.get(kind, icons["search"])
