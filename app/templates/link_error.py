from html import escape

THEME_STORAGE_KEY = "seo-toolkit-theme"

LINK_ERROR_PAGES = {
    "deactivated": {
        "status": 403,
        "code": "403",
        "title": "Link deactivated",
        "headline": "This link has been deactivated",
        "message": "The owner disabled this short link. It is no longer accepting visits.",
        "accent": "#ef4444",
    },
    "expired": {
        "status": 410,
        "code": "410",
        "title": "Link expired",
        "headline": "This link has expired",
        "message": "This short link reached its expiry date and is no longer available.",
        "accent": "#f59e0b",
    },
    "not_found": {
        "status": 404,
        "code": "404",
        "title": "Link not found",
        "headline": "Short link not found",
        "message": "We could not find a link matching this address. It may have been deleted.",
        "accent": "#64748b",
    },
}


def render_link_error_page(
    reason: str,
    *,
    short_code: str | None = None,
    home_url: str = "/",
) -> tuple[str, int]:
    page = LINK_ERROR_PAGES.get(reason, LINK_ERROR_PAGES["not_found"])

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escape(page["title"])} - SEO Toolkit</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <script>
    (function () {{
      try {{
        var t = localStorage.getItem("{THEME_STORAGE_KEY}");
        if (t === "dark") {{
          document.documentElement.classList.add("dark");
          document.documentElement.style.colorScheme = "dark";
        }}
      }} catch (e) {{}}
    }})();
  </script>
  <style>
    :root {{
      color-scheme: light;
      --color-brand: #3b82f6;
      --color-brand-hover: #2563eb;
      --color-surface: #f8fafc;
      --color-foreground: #0f172a;
      --color-foreground-muted: #64748b;
      --color-border-subtle: #cbd5e1;
      --accent: {page["accent"]};
    }}

    .dark {{
      color-scheme: dark;
      --color-brand: #3b82f6;
      --color-brand-hover: #60a5fa;
      --color-surface: #0a0a0a;
      --color-foreground: #ffffff;
      --color-foreground-muted: #a3a3a3;
      --color-border-subtle: #333333;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      min-height: 100dvh;
      font-family: "Inter", ui-sans-serif, system-ui, sans-serif;
      background: var(--color-surface);
      color: var(--color-foreground);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 1.5rem;
      -webkit-font-smoothing: antialiased;
    }}

    .grid {{
      pointer-events: none;
      position: fixed;
      inset: 0;
      opacity: 0.35;
      background-image: radial-gradient(
        circle,
        color-mix(in srgb, var(--color-border-subtle) 80%, transparent) 1px,
        transparent 1px
      );
      background-size: 28px 28px;
    }}

    .dark .grid {{ opacity: 0.15; }}

    main {{
      position: relative;
      z-index: 1;
      width: min(100%, 28rem);
      text-align: center;
      padding: 5rem 0;
    }}

    .watermark {{
      font-size: clamp(5.5rem, 22vw, 11rem);
      font-weight: 700;
      line-height: 1;
      letter-spacing: -0.05em;
      color: color-mix(in srgb, var(--accent) 18%, transparent);
      user-select: none;
    }}

    .content {{
      margin-top: clamp(-6.5rem, -11vw, -3.5rem);
    }}

    h1 {{
      font-size: clamp(1.5rem, 4vw, 1.875rem);
      font-weight: 600;
      letter-spacing: -0.02em;
    }}

    .message {{
      margin-top: 0.75rem;
      font-size: 1rem;
      line-height: 1.6;
      color: var(--color-foreground-muted);
    }}

    .short-code {{
      display: inline-block;
      margin-top: 1rem;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.8125rem;
      color: var(--color-foreground-muted);
    }}

    a {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      margin-top: 2rem;
      padding: 0.625rem 1.25rem;
      border-radius: 0.5rem;
      background: var(--color-brand);
      color: #fff;
      font-size: 0.875rem;
      font-weight: 500;
      text-decoration: none;
      transition: background 0.15s ease;
    }}

    a:hover {{
      background: var(--color-brand-hover);
    }}
  </style>
</head>
<body>
  <div class="grid" aria-hidden="true"></div>
  <main>
    <p class="watermark" aria-hidden="true">{escape(page["code"])}</p>
    <div class="content">
      <h1>{escape(page["headline"])}</h1>
      <p class="message">{escape(page["message"])}</p>
    </div>
  </main>
</body>
</html>"""
    return html, page["status"]
