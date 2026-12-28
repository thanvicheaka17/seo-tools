import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlparse

import tinycss2
from bs4 import BeautifulSoup, Comment, Doctype
from tinycss2.ast import AtRule, Declaration, ParseError, QualifiedRule

from app.services.amp.css_purger import CSSPurger

AMP_BOILERPLATE_CSS = (
    "body{-webkit-animation:-amp-start 8s steps(1,end) 0s 1 normal both;"
    "-moz-animation:-amp-start 8s steps(1,end) 0s 1 normal both;"
    "-ms-animation:-amp-start 8s steps(1,end) 0s 1 normal both;"
    "animation:-amp-start 8s steps(1,end) 0s 1 normal both}"
    "@-webkit-keyframes -amp-start{from{visibility:hidden}to{visibility:visible}}"
    "@-moz-keyframes -amp-start{from{visibility:hidden}to{visibility:visible}}"
    "@-ms-keyframes -amp-start{from{visibility:hidden}to{visibility:visible}}"
    "@-o-keyframes -amp-start{from{visibility:hidden}to{visibility:visible}}"
    "@keyframes -amp-start{from{visibility:hidden}to{visibility:visible}}"
)

AMP_BOILERPLATE_NOSCRIPT_CSS = (
    "body{-webkit-animation:none;-moz-animation:none;-ms-animation:none;animation:none}"
)

AMP_RUNTIME_SRC = "https://cdn.ampproject.org/v0.js"
AMP_HTML_ATTR = "⚡"
AMP_EXTENSIONS = {
    "amp-analytics": "https://cdn.ampproject.org/v0/amp-analytics-0.1.js",
    "amp-bind": "https://cdn.ampproject.org/v0/amp-bind-0.1.js",
    "amp-carousel": "https://cdn.ampproject.org/v0/amp-carousel-0.1.js",
    "amp-form": "https://cdn.ampproject.org/v0/amp-form-0.1.js",
    "amp-iframe": "https://cdn.ampproject.org/v0/amp-iframe-0.1.js",
    "amp-lightbox": "https://cdn.ampproject.org/v0/amp-lightbox-0.1.js",
    "amp-list": "https://cdn.ampproject.org/v0/amp-list-0.1.js",
    "amp-script": "https://cdn.ampproject.org/v0/amp-script-0.1.js",
    "amp-selector": "https://cdn.ampproject.org/v0/amp-selector-0.1.js",
    "amp-sidebar": "https://cdn.ampproject.org/v0/amp-sidebar-0.1.js",
    "amp-video": "https://cdn.ampproject.org/v0/amp-video-0.1.js",
}

AMP_TEMPLATES = {
    "amp-mustache": "https://cdn.ampproject.org/v0/amp-mustache-0.2.js",
}

AMP_HEAD_SNIPPET = (
    f'<script async src="{AMP_RUNTIME_SRC}"></script>'
    f"<style amp-boilerplate>{AMP_BOILERPLATE_CSS}</style>"
    f"<noscript><style amp-boilerplate>{AMP_BOILERPLATE_NOSCRIPT_CSS}</style></noscript>"
)

AMP_VIEWPORT = "width=device-width,initial-scale=1"

VALID_LINK_TARGETS = frozenset({"_blank", "_self", "_top"})

AMP_BODY_INLINE_STYLE_LIMIT = 1000

_DECLARATION_AT_RULES = frozenset({"font-face", "page"})

VALID_AMP_LAYOUTS = frozenset(
    {
        "responsive",
        "fixed",
        "fixed-height",
        "fill",
        "flex-item",
        "intrinsic",
        "nodisplay",
        "container",
    }
)

DISALLOWED_LINK_RELS = frozenset(
    {
        "preload",
        "modulepreload",
        "prefetch",
        "manifest",
        "stylesheet",
    }
)

DISALLOWED_ATTRS = frozenset(
    {
        "a",
        "aira-label",
        "alignment",
        "aria-roledescription",
        "async",
        "as",
        "autocomplete",
        "bis_skin_checked",
        "btn-split-text",
        "containerid",
        "dataaid",
        "decoding",
        "decoration",
        "defaultfontsize",
        "desktop-header-transparent",
        "fetchpriority",
        "fontscalemultiplier",
        "i18n",
        "i18n-tooltip",
        "icon",
        "index",
        "input_id",
        "loading",
        "maxlines",
        "mobile-header-transparent",
        "overflow-scroll",
        "shadow",
        "shape",
        "sizes",
        "srcset",
        "stepname",
        "thumbsslider",
        "toggleid",
        "tooltip",
        "routerlinkactive",
    }
)

TAG_DISALLOWED_ATTRS: dict[str, frozenset[str]] = {
    "a": frozenset({"color", "decoration", "fill", "shadow", "shape", "alt"}),
    "div": frozenset({"novalidate", "validate", "alt"}),
    "section": frozenset({"type"}),
    "span": frozenset({"alt"}),
    "button": frozenset({"alt"}),
    "td": frozenset({"span"}),
    "th": frozenset({"span"}),
}

# At-rules AMP amp-custom accepts (plus *keyframes)
_AMP_ALLOWED_AT_RULES = frozenset(
    {
        "media",
        "supports",
        "font-face",
        "page",
    }
)

IMAGE_SRC_ATTRS = (
    "src",
    "data-src",
    "data-desktop-src",
    "data-mobile-src",
    "data-lazy-src",
    "data-original",
    "data-url",
)

# CSS type selectors that must track AMP/HTML rewrites or styles stop matching
CSS_TAG_REWRITES = (
    ("img", "amp-img"),
    ("video", "amp-video"),
    ("iframe", "amp-iframe"),
    ("form", "div"),
    ("input", "div"),
    ("select", "div"),
    ("textarea", "div"),
    ("marquee", "div"),
    ("menu", "ul"),
)

AMP_ALLOWED_FONT_HOSTS = frozenset(
    {
        "fonts.googleapis.com",
        "fonts.gstatic.com",
        "use.typekit.net",
        "maxcdn.bootstrapcdn.com",
        "cdn.jsdelivr.net",
        "cdnjs.cloudflare.com",
    }
)

AMP_CUSTOM_CSS_LIMIT = 75000
AMP_CUSTOM_CSS_SAFETY = 500

FORM_CLASS_PREFIXES = (
    "form-",
    "input-",
    "checkbox",
    "radio",
    "has-error",
    "has-success",
    "has-warning",
)

FORM_CLASSES = frozenset(
    {
        "checkbox-inline",
        "form-control",
        "form-group",
        "input-group",
        "input-group-addon",
        "input-group-btn",
        "radio-inline",
    }
)


@dataclass
class FixResult:
    html: str
    assets: set[str] = field(default_factory=set)


class AMPFixer:
    def fix(
        self,
        html: str,
        base_dir: Path | str | None = None,
        canonical_url: str | None = None,
    ) -> FixResult:
        html = self._preclean_html(html)
        soup = BeautifulSoup(html, "lxml")
        base_path = Path(base_dir).resolve() if base_dir else None
        self._canonical_url = canonical_url
        assets: set[str] = set()
        already_amp = self._is_already_amp(soup)

        self._ensure_document_structure(soup)
        self._fix_meta(soup)
        self._move_misplaced_head_content(soup)

        css_blocks = self._collect_css(soup, base_path, assets)

        if already_amp:
            self._fix_amp_images(soup)
            self._fix_links(soup)
            self._fix_head_links(soup)
            self._fix_canonical(soup)
            self._clean_invalid_attrs(soup)
            self._remove_scripts(soup)
            self._remove_comments(soup)
        else:
            self._fix_picture(soup)
            self._fix_images(soup, base_path, assets)
            self._fix_amp_images(soup)
            self._fix_videos(soup)
            self._fix_noscript(soup)
            self._fix_forms(soup)
            self._fix_form_controls(soup)
            self._fix_disallowed_tags(soup)
            self._fix_iframes(soup)
            self._fix_buttons(soup)
            self._fix_svg_animation(soup)
            self._fix_links(soup)
            self._fix_head_links(soup)
            self._fix_canonical(soup)
            self._clean_invalid_attrs(soup)
            self._remove_scripts(soup)
            self._remove_comments(soup)

        # Drop modal/popup roots before CSS purge so unused modal rules fall away
        CSSPurger().strip_modal_popup(soup)

        css_blocks = self._prepare_css(css_blocks, soup)
        self._inline_css(soup, css_blocks)
        self._fix_long_inline_styles(soup)
        self._remove_stylesheet_links(soup)
        self._consolidate_amp_custom_styles(soup)
        self._strip_document_important(soup)
        self._fix_noscript(soup)

        if base_path:
            self._collect_html_assets(soup, assets)

        self._inject_amp_required(soup)
        self._enforce_amp_custom_size(soup)
        self._remove_doctype(soup)

        return FixResult(html=self._format_html(soup), assets=assets)

    def _inject_amp_required(self, soup):
        if soup.html:
            soup.html.attrs.pop("amp", None)
            soup.html.attrs[AMP_HTML_ATTR] = ""

        head = soup.find("head")
        if not head:
            return

        for tag in head.find_all("script", src=AMP_RUNTIME_SRC):
            tag.decompose()
        for tag in head.find_all("style", attrs={"amp-boilerplate": True}):
            tag.decompose()
        for tag in head.find_all("style", {"amp-boilerplate": ""}):
            tag.decompose()
        for ns in head.find_all("noscript"):
            if (
                ns.find("style", {"amp-boilerplate": True})
                or ns.find("style", {"amp-boilerplate": ""})
                or ns.find("style", attrs={"amp-boilerplate": ""})
            ):
                ns.decompose()

    def _strip_amp_head_markup(self, html: str) -> str:
        html = re.sub(
            rf"<script\b[^>]*src=[\"']{re.escape(AMP_RUNTIME_SRC)}[\"'][^>]*>\s*</script>",
            "",
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        html = re.sub(
            r"<style\b[^>]*amp-boilerplate[^>]*>.*?</style>",
            "",
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        html = re.sub(
            r"<noscript>\s*<style\b[^>]*amp-boilerplate[^>]*>.*?</style>\s*</noscript>",
            "",
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        return html

    def _preclean_html(self, html: str) -> str:
        def keep_script(match):
            tag = match.group(0)
            if re.search(r"""type\s*=\s*['"]text/plain['"]""", tag, re.I):
                return tag
            return ""

        html = re.sub(
            r"<script\b[^>]*>.*?</script>",
            keep_script,
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        html = re.sub(
            r"<!--\[if[^\]]*\]>.*?<!\[endif\]-->",
            "",
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
        html = re.sub(r"<!DOCTYPE[^>]*>", "", html, count=1, flags=re.IGNORECASE)
        return html

    def _normalize_image_url(self, url: str, base_path: Path | None = None) -> str | None:
        url = url.strip()
        if not url or url.endswith("index.html"):
            return None
        if url.startswith("//"):
            url = "https:" + url

        parsed = urlparse(url)
        if parsed.scheme in ("http", "https") and parsed.path:
            path = parsed.path.lstrip("/")
            if base_path and path:
                if (base_path / path).is_file():
                    return path
            return url

        return url

    def _get_image_src(self, img, base_path: Path | None = None) -> str | None:
        for attr in IMAGE_SRC_ATTRS:
            val = img.get(attr)
            if not val:
                continue
            normalized = self._normalize_image_url(val, base_path)
            if normalized:
                return normalized
        return None

    def _fix_picture(self, soup):
        for picture in soup.find_all("picture"):
            img = picture.find("img")
            if not img:
                source = picture.find("source")
                if not source:
                    picture.decompose()
                    continue
                src = self._source_src(source)
                if not src:
                    picture.decompose()
                    continue
                img = soup.new_tag("img", src=src)
                self._copy_attrs(picture, img, "alt", "title", "class", "id", "style")

            for source in picture.find_all("source"):
                src = self._source_src(source)
                if not src:
                    continue
                type_ = (source.get("type") or "").lower()
                if "webp" in type_ or src.endswith(".webp"):
                    img["src"] = src
                    break

            # Keep picture-level presentation if the inner img has none
            if picture.get("style") and not img.get("style"):
                img["style"] = picture["style"]
            if picture.get("class") and not img.get("class"):
                img["class"] = picture["class"]

            picture.replace_with(img)

    def _source_src(self, source) -> str | None:
        srcset = source.get("srcset") or source.get("data-srcset")
        if not srcset:
            return None
        return srcset.split(",")[0].strip().split()[0]

    def _parse_dimension(self, value, default: int = 100) -> int:
        if value is None:
            return default
        text = str(value).strip().lower()
        if not text or text == "auto":
            return default
        match = re.search(r"[\d.]+", text)
        if not match:
            return default
        try:
            return max(1, int(float(match.group(0))))
        except ValueError:
            return default

    def _copy_attrs(self, source, dest, *names: str) -> None:
        """Copy attributes onto a replacement tag without dropping styles/classes."""
        for name in names:
            if source.get(name) is not None:
                dest[name] = source[name]

    def _amp_layout_for_media(self, tag, *, default: str = "intrinsic") -> str:
        layout = (tag.get("layout") or "").lower()
        if layout in VALID_AMP_LAYOUTS:
            return layout

        style = re.sub(r"\s+", "", str(tag.get("style") or "")).lower()
        # Prefer fluid layouts when width is percentage-based
        if "width:100%" in style or "max-width:100%" in style:
            return "responsive"
        if re.search(r"(?<![a-z-])width:\d+px", style) or re.search(
            r"(?<![a-z-])height:\d+px", style
        ):
            return "intrinsic"
        return default

    def _inline_style_bytes(self, soup) -> int:
        total = 0
        for tag in soup.find_all(style=True):
            total += len(str(tag.get("style") or "").encode("utf-8"))
        return total

    def _amp_custom_budget(self, soup) -> int:
        return max(
            1000,
            AMP_CUSTOM_CSS_LIMIT - AMP_CUSTOM_CSS_SAFETY - self._inline_style_bytes(soup),
        )

    def _fix_images(self, soup, base_path: Path | None, assets: set[str]):
        for img in soup.find_all("img"):
            src = self._get_image_src(img, base_path)
            if not src:
                # Keep styled placeholders (captcha slots, empty decorative imgs)
                # Do not copy alt — AMP disallows alt on <div>
                if img.get("style") or img.get("class") or img.get("id"):
                    placeholder = soup.new_tag("div")
                    self._copy_attrs(img, placeholder, "class", "id", "style", "title")
                    img.replace_with(placeholder)
                else:
                    img.decompose()
                continue

            width = self._parse_dimension(img.get("width"), 600)
            height = self._parse_dimension(img.get("height"), 400)

            # Prefer dimensions from inline style when width/height attrs missing
            style = str(img.get("style") or "")
            style_w = re.search(r"width\s*:\s*([\d.]+)px", style, re.I)
            style_h = re.search(r"height\s*:\s*([\d.]+)px", style, re.I)
            if style_w and not img.get("width"):
                width = max(1, int(float(style_w.group(1))))
            if style_h and not img.get("height"):
                height = max(1, int(float(style_h.group(1))))

            amp_img = soup.new_tag("amp-img")
            amp_img["src"] = src
            amp_img["width"] = str(width)
            amp_img["height"] = str(height)
            amp_img["layout"] = self._amp_layout_for_media(img)

            self._copy_attrs(img, amp_img, "alt", "title", "class", "id", "style")

            if self._is_local_asset(src):
                self._add_asset(src, assets)

            img.replace_with(amp_img)

    def _fix_amp_images(self, soup):
        for amp_img in soup.find_all("amp-img"):
            width = self._parse_dimension(amp_img.get("width"), 600)
            height = self._parse_dimension(amp_img.get("height"), 400)
            amp_img["width"] = str(width)
            amp_img["height"] = str(height)

            layout = (amp_img.get("layout") or "").lower()
            if layout not in VALID_AMP_LAYOUTS:
                amp_img["layout"] = self._amp_layout_for_media(amp_img)

            for attr in (
                "loading",
                "decoding",
                "fetchpriority",
                "sizes",
                "srcset",
                "ref",
                "async",
                "as",
            ):
                amp_img.attrs.pop(attr, None)

    def _fix_videos(self, soup):
        for video in soup.find_all("video"):
            src = (video.get("src") or "").strip()
            if not src:
                source = video.find("source")
                src = (source.get("src") or "").strip() if source else ""
            if not src:
                if video.get("style") or video.get("class") or video.get("id"):
                    placeholder = soup.new_tag("div")
                    self._copy_attrs(video, placeholder, "class", "id", "style", "title")
                    video.replace_with(placeholder)
                else:
                    video.decompose()
                continue

            amp_video = soup.new_tag("amp-video")
            amp_video["src"] = src
            amp_video["width"] = str(self._parse_dimension(video.get("width"), 640))
            amp_video["height"] = str(self._parse_dimension(video.get("height"), 360))
            amp_video["layout"] = self._amp_layout_for_media(video)
            self._copy_attrs(
                video,
                amp_video,
                "poster",
                "title",
                "class",
                "id",
                "style",
                "controls",
                "loop",
                "muted",
                "autoplay",
            )
            video.replace_with(amp_video)

    def _fix_noscript(self, soup):
        for ns in soup.find_all("noscript"):
            ns.decompose()

    def _format_css_url(self, raw: str) -> str | None:
        value = raw.strip()
        if not value:
            return None

        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1].strip()

        if not value or value.lower() in ("none", "null", "undefined"):
            return None

        value = value.replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")

        if value.startswith("//"):
            value = f"https:{value}"

        if re.search(r"[\x00-\x1f<>]", value):
            return None

        escaped = value.replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"

    def _sanitize_css_urls(self, css: str) -> str:
        if not css:
            return ""

        css = re.sub(
            r"[a-zA-Z0-9_-]+\s*:\s*[^;{}]*url\s*\(\s*"
            r'(?:["\']?\s*["\']?|["\']?(?:none|null|undefined)["\']?)\s*\)'
            r"\s*;?",
            "",
            css,
            flags=re.IGNORECASE,
        )

        def replace_url(match: re.Match) -> str:
            formatted = self._format_css_url(match.group(1))
            if formatted is None:
                return ""
            return f"url({formatted})"

        css = re.sub(
            r"url\s*\(\s*("
            r'"(?:\\.|[^"\\])*"'
            r"|'(?:\\.|[^'\\])*'"
            r"|[^)]+)"
            r"\s*\)",
            replace_url,
            css,
            flags=re.IGNORECASE,
        )
        css = re.sub(
            r"[a-zA-Z0-9_-]+\s*:\s*url\s*\(\s*\)\s*;?",
            "",
            css,
            flags=re.IGNORECASE,
        )
        css = re.sub(r";\s*;", ";", css)
        css = re.sub(r"[^{};]+\{\s*\}", "", css)
        return css

    def _fix_disallowed_tags(self, soup):
        for canvas in soup.find_all("canvas"):
            canvas.decompose()

        for marquee in soup.find_all("marquee"):
            marquee.name = "div"
            for attr in ("scrollamount", "scrolldelay", "direction", "behavior", "loop"):
                marquee.attrs.pop(attr, None)

        # AMP disallows <menu>; keep children/styles as a list container
        for menu in soup.find_all("menu"):
            menu.name = "ul"
            for attr in ("type", "label"):
                menu.attrs.pop(attr, None)

        for legacy in soup.find_all(["font", "basefont", "center"]):
            legacy.unwrap()

        for tag in soup.find_all(True):
            name = tag.name
            if "-" in name and not name.startswith("amp-"):
                tag.decompose()

    def _fix_iframes(self, soup):
        for iframe in soup.find_all("iframe"):
            src = (iframe.get("src") or "").strip()
            if self._should_remove_iframe(iframe, src):
                iframe.decompose()
                continue

            amp_iframe = soup.new_tag("amp-iframe")
            amp_iframe["src"] = src
            amp_iframe["width"] = iframe.get("width") or "300"
            amp_iframe["height"] = iframe.get("height") or "150"
            amp_iframe["sandbox"] = (
                iframe.get("sandbox") or "allow-scripts allow-same-origin allow-popups"
            )
            amp_iframe["layout"] = self._amp_layout_for_media(iframe, default="fixed")
            self._copy_attrs(iframe, amp_iframe, "title", "class", "id", "style")
            iframe.replace_with(amp_iframe)

    def _should_remove_iframe(self, iframe, src: str) -> bool:
        if not src or src.lower().startswith("javascript:"):
            return True
        if "recaptcha" in src.lower():
            return True

        style = (iframe.get("style") or "").replace(" ", "").lower()
        if "display:none" in style:
            return True

        width = str(iframe.get("width") or "").lower()
        height = str(iframe.get("height") or "").lower()
        if width in ("0", "0px") and height in ("0", "0px", ""):
            return True

        return False

    def _fix_buttons(self, soup):
        for button in soup.find_all("button"):
            button.attrs.pop("href", None)

            if not button.has_attr("disabled"):
                continue

            value = button.get("disabled")
            if value is None or str(value).lower() in ("true", "disabled", ""):
                button["disabled"] = ""
            else:
                button.attrs.pop("disabled")

    def _fix_forms(self, soup):
        form_attrs = (
            "action",
            "method",
            "action-xhr",
            "target",
            "enctype",
            "name",
            "accept-charset",
        )
        for form in soup.find_all("form"):
            form.name = "div"
            for attr in form_attrs:
                form.attrs.pop(attr, None)
            form.attrs.pop("novalidate", None)
            form.attrs.pop("validate", None)

    def _fix_form_controls(self, soup):
        for template in soup.find_all("template"):
            if (template.get("type") or "").lower() == "amp-mustache":
                continue
            template.decompose()

        for tag in soup.find_all(["option", "optgroup", "datalist"]):
            tag.decompose()

        for tag in soup.find_all(["select", "textarea"]):
            placeholder = soup.new_tag("div")
            self._copy_attrs(tag, placeholder, "class", "id", "style", "title")
            text = tag.get_text(" ", strip=True)
            if text:
                placeholder.string = text
            tag.replace_with(placeholder)

        for input_tag in soup.find_all("input"):
            input_type = (input_tag.get("type") or "text").lower()
            if input_type in ("submit", "button", "reset"):
                button = soup.new_tag("button", type="button")
                for attr, value in input_tag.attrs.items():
                    if attr in ("type", "name", "value"):
                        continue
                    button[attr] = value
                button.string = input_tag.get("value") or ""
                input_tag.replace_with(button)
            elif input_type == "hidden":
                input_tag.decompose()
            else:
                # Keep layout/styles: AMP disallows bare inputs without amp-form
                placeholder = soup.new_tag("div")
                self._copy_attrs(input_tag, placeholder, "class", "id", "style", "title")
                value = input_tag.get("value") or input_tag.get("placeholder") or ""
                if value:
                    placeholder.string = value
                input_tag.replace_with(placeholder)

        for label in soup.find_all("label"):
            if not label.get_text(strip=True) and not label.find(True):
                label.decompose()

    def _fix_svg_animation(self, soup):
        for tag in soup.find_all(["animatetransform", "animate", "animatemotion", "set"]):
            tag.decompose()

        for svg in soup.find_all("svg"):
            svg.attrs.pop("alt", None)

        for anchor in soup.find_all("a"):
            anchor.attrs.pop("alt", None)

    def _is_invalid_url(self, url: str) -> bool:
        if re.search(r"[<>&]|&lt;|&gt;|\s", url):
            return True
        parsed = urlparse(url)
        if parsed.scheme in ("http", "https"):
            return not parsed.netloc
        if url.lower().startswith("javascript:"):
            return True
        if url.startswith(("#", "mailto:", "tel:")):
            return False
        if "://" in url:
            return True
        return False

    def _fix_links(self, soup):
        for anchor in soup.find_all("a"):
            anchor.attrs.pop("type", None)

            target = anchor.get("target")
            if isinstance(target, list):
                target = target[0] if target else ""
            target = str(target or "").strip()
            if not target or target not in VALID_LINK_TARGETS:
                anchor.attrs.pop("target", None)

            href = anchor.get("href")
            if href and self._is_invalid_url(href):
                del anchor["href"]

    def _fix_head_links(self, soup):
        for base in soup.find_all("base"):
            base.decompose()

        for link in soup.find_all("link"):
            rel = link.get("rel")
            if isinstance(rel, list):
                rel_values = [r.lower() for r in rel]
            elif rel:
                rel_values = [rel.lower()]
            else:
                rel_values = []

            href = link.get("href") or ""
            # Keep AMP-whitelisted font stylesheets
            if "stylesheet" in rel_values and self._is_amp_font_stylesheet(href):
                for attr in ("as", "async", "fetchpriority", "media", "type"):
                    link.attrs.pop(attr, None)
                continue

            if any(r in DISALLOWED_LINK_RELS for r in rel_values):
                link.decompose()
                continue

            for attr in ("as", "async", "fetchpriority", "crossorigin", "media", "type"):
                link.attrs.pop(attr, None)

    def _link_rel_values(self, link) -> list[str]:
        rel = link.get("rel")
        if isinstance(rel, list):
            return [r.lower() for r in rel]
        if rel:
            return [rel.lower()]
        return []

    def _find_canonical_link(self, head):
        for link in head.find_all("link"):
            if "canonical" in self._link_rel_values(link):
                return link
        return None

    def _strip_url_fragment(self, href: str) -> str:
        return href.split("#")[0].split("?")[0]

    def _normalize_canonical_href(self, href: str, base_url: str = "") -> str:
        href = (href or "").strip()
        if not href or href.lower() in ("index.html", "./", "."):
            return ""

        if href.startswith("//"):
            return self._strip_url_fragment(f"https:{href}")

        if href.startswith(("http://", "https://")):
            return self._strip_url_fragment(href)

        base = (base_url or "").strip()
        if not base:
            return ""

        if base.startswith("//"):
            base = f"https:{base}"
        elif not base.startswith(("http://", "https://")):
            return ""

        if not base.endswith("/"):
            base = f"{base}/"
        return self._strip_url_fragment(urljoin(base, href))

    def _canonical_base_url(self, soup) -> str:
        fallback = getattr(self, "_canonical_url", None) or ""
        if fallback.startswith(("http://", "https://", "//")):
            return self._normalize_canonical_href(fallback) or fallback

        head = soup.find("head")
        if not head:
            return ""

        base_tag = head.find("base", href=True)
        if base_tag:
            resolved = self._normalize_canonical_href(base_tag.get("href", ""))
            if resolved:
                parsed = urlparse(resolved)
                if parsed.scheme and parsed.netloc:
                    return f"{parsed.scheme}://{parsed.netloc}/"

        og_url = head.find("meta", attrs={"property": "og:url"})
        if og_url:
            og_href = (og_url.get("content") or "").strip()
            resolved = self._normalize_canonical_href(og_href)
            if resolved:
                parsed = urlparse(resolved)
                if parsed.scheme and parsed.netloc:
                    return f"{parsed.scheme}://{parsed.netloc}/"

        return ""

    def _fix_canonical(self, soup):
        head = soup.find("head")
        if not head:
            return

        canonical = self._find_canonical_link(head)
        if not canonical:
            for link in soup.find_all("link"):
                if "canonical" in self._link_rel_values(link):
                    canonical = link.extract()
                    head.insert(1, canonical)
                    break

        base_url = self._canonical_base_url(soup)

        href = (canonical.get("href") if canonical else "") or ""
        href = self._normalize_canonical_href(href, base_url)

        if not href:
            og_url = head.find("meta", attrs={"property": "og:url"})
            og_href = (og_url.get("content") if og_url else "") or ""
            href = self._normalize_canonical_href(og_href)

        if not href:
            fallback = getattr(self, "_canonical_url", None) or ""
            href = self._normalize_canonical_href(fallback)

        if not href and base_url:
            href = self._normalize_canonical_href("/", base_url)

        if not href:
            if canonical:
                canonical.decompose()
            return

        if not canonical:
            canonical = soup.new_tag("link", rel="canonical")
            head.insert(1, canonical)

        for link in head.find_all("link"):
            if link is canonical:
                continue
            if "canonical" in self._link_rel_values(link):
                link.decompose()

        canonical["rel"] = "canonical"
        canonical["href"] = href

    def _is_already_amp(self, soup) -> bool:
        html = soup.find("html")
        if not html:
            return False
        return html.get("amp") is not None or AMP_HTML_ATTR in (html.attrs or {})

    def _is_allowed_custom_attr(self, tag_name: str, attr: str) -> bool:
        if tag_name == "style" and attr in ("amp-custom", "amp-boilerplate"):
            return True
        if attr.startswith(("data-", "aria-")):
            return True
        if attr in DISALLOWED_ATTRS:
            return False
        if len(attr) == 1:
            return False
        if "-" in attr and not attr.startswith(("data-", "aria-")):
            standard = {
                "accept-charset",
                "accept-encoding",
                "accept-language",
                "accept-ranges",
                "accesskey",
                "aria-activedescendant",
                "aria-atomic",
                "aria-autocomplete",
                "aria-busy",
                "aria-checked",
                "aria-colcount",
                "aria-colindex",
                "aria-colspan",
                "aria-controls",
                "aria-current",
                "aria-describedby",
                "aria-details",
                "aria-disabled",
                "aria-dropeffect",
                "aria-errormessage",
                "aria-expanded",
                "aria-flowto",
                "aria-grabbed",
                "aria-haspopup",
                "aria-hidden",
                "aria-invalid",
                "aria-keyshortcuts",
                "aria-label",
                "aria-labelledby",
                "aria-level",
                "aria-live",
                "aria-modal",
                "aria-multiline",
                "aria-multiselectable",
                "aria-orientation",
                "aria-owns",
                "aria-placeholder",
                "aria-posinset",
                "aria-pressed",
                "aria-readonly",
                "aria-relevant",
                "aria-required",
                "aria-roledescription",
                "aria-rowcount",
                "aria-rowindex",
                "aria-rowspan",
                "aria-selected",
                "aria-setsize",
                "aria-sort",
                "aria-valuemax",
                "aria-valuemin",
                "aria-valuenow",
                "aria-valuetext",
                "http-equiv",
                "stroke-width",
                "stroke-linecap",
                "stroke-linejoin",
                "stroke-miterlimit",
                "fill-rule",
                "clip-rule",
                "clip-path",
                "font-family",
                "font-size",
                "font-weight",
                "text-rendering",
                "shape-rendering",
                "xml:space",
            }
            if attr not in standard and tag_name != "svg":
                return False
        return True

    def _clean_invalid_attrs(self, soup):
        valid_attr = re.compile(r"^[a-zA-Z][a-zA-Z0-9_:-]*$")
        for tag in soup.find_all(True):
            if tag.name == "div":
                tag.attrs.pop("name", None)
                tag.attrs.pop("accept-charset", None)
            tag_blocked = TAG_DISALLOWED_ATTRS.get(tag.name, frozenset())
            for attr in list(tag.attrs):
                lower = attr.lower()
                if (
                    lower in DISALLOWED_ATTRS
                    or lower in tag_blocked
                    or not valid_attr.match(attr)
                    or attr.startswith("an-")
                    or attr.startswith("on")
                    or not self._is_allowed_custom_attr(tag.name, lower)
                ):
                    del tag.attrs[attr]

    def _remove_scripts(self, soup):
        amp_script_ids = {tag["script"] for tag in soup.find_all("amp-script") if tag.get("script")}
        for script in soup.find_all("script"):
            if script.get("id") in amp_script_ids:
                continue
            script.decompose()

    def _remove_comments(self, soup):
        for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
            comment.extract()

    def _fix_meta(self, soup):
        viewport = None
        for meta in soup.find_all("meta"):
            if meta.get("charset") or meta.get("http-equiv"):
                meta.decompose()
                continue
            if (meta.get("name") or "").lower() == "viewport":
                viewport = meta

        head = soup.find("head")
        if not head:
            self._ensure_document_structure(soup)
            head = soup.find("head")
        if not head:
            return

        charset = soup.new_tag("meta")
        charset.attrs["charset"] = "utf-8"
        head.insert(0, charset)

        if not viewport:
            viewport = soup.new_tag("meta")
            head.append(viewport)
        viewport["name"] = "viewport"
        viewport["content"] = AMP_VIEWPORT

    def _ensure_document_structure(self, soup):
        """Guarantee <html><head></head><body>… so amp-custom CSS can be injected."""
        if soup.html is None:
            html_tag = soup.new_tag("html")
            for child in list(soup.contents):
                if isinstance(child, Doctype):
                    continue
                html_tag.append(child.extract())
            soup.append(html_tag)

        html = soup.html
        head = soup.head
        body = soup.body

        if head is None:
            head = soup.new_tag("head")
            html.insert(0, head)

        if body is None:
            body = soup.new_tag("body")
            html.append(body)
            for child in list(html.children):
                if child is head or child is body:
                    continue
                name = getattr(child, "name", None)
                if name in ("base", "link", "meta", "style", "title"):
                    head.append(child.extract())
                elif name or (getattr(child, "string", None) and str(child).strip()):
                    body.append(child.extract())

        head_tags = frozenset({"base", "link", "meta", "style", "title"})
        for tag in list(soup.find_all(list(head_tags))):
            if tag.find_parent("head") is not None:
                continue
            head.append(tag.extract())

    def _is_stylesheet_link(self, link):
        rel = link.get("rel")
        if not rel:
            return False
        if isinstance(rel, str):
            rel = [rel]
        return "stylesheet" in rel

    def _is_local_asset(self, url: str) -> bool:
        if not url or url.startswith(("#", "data:", "mailto:", "javascript:")):
            return False
        return not url.startswith(("http://", "https://", "//"))

    def _add_asset(self, url: str, assets: set[str]):
        path = Path(url.split("?")[0].split("#")[0])
        if path.is_absolute() or path.suffix.lower() == ".html":
            return
        assets.add(path.as_posix())

    def _resolve_asset_path(self, url: str, from_dir: Path, base_path: Path) -> str | None:
        url = url.split("?")[0].split("#")[0].strip("'\"")
        if not self._is_local_asset(url):
            return None
        resolved = (from_dir / url).resolve()
        try:
            return resolved.relative_to(base_path).as_posix()
        except ValueError:
            return None

    def _rewrite_css_urls(self, css: str, from_dir: Path, base_path: Path, assets: set[str]) -> str:
        def replacer(match):
            raw = match.group(1).strip().strip("'\"")
            rel = self._resolve_asset_path(raw, from_dir, base_path)
            if not rel:
                return match.group(0)
            assets.add(rel)
            return f"url('{rel}')"

        return re.sub(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", replacer, css)

    def _looks_like_css(self, text: str) -> bool:
        sample = (text or "").lstrip()[:500].lower()
        if not sample.strip():
            return False
        if sample.startswith("<!doctype") or sample.startswith("<html"):
            return False
        if re.search(r"<(html|head|body|meta|script|title)\b", sample):
            return False
        return True

    def _is_amp_font_stylesheet(self, href: str) -> bool:
        if not href:
            return False
        host = (urlparse(href).netloc or "").lower()
        if not host:
            return False
        return any(
            host == allowed or host.endswith("." + allowed) for allowed in AMP_ALLOWED_FONT_HOSTS
        )

    def _collect_css(self, soup, base_path: Path | None, assets: set[str]):
        css_blocks: list[str] = []
        if not base_path:
            return css_blocks

        roots = [root for root in (soup.find("head"), soup.find("body")) if root]
        tags_to_remove = []
        font_links: list[str] = []

        for root in roots:
            for tag in root.find_all(["link", "style"]):
                if tag in tags_to_remove:
                    continue

                if tag.name == "link":
                    if not self._is_stylesheet_link(tag):
                        continue
                    href = tag.get("href") or ""
                    # AMP allows whitelisted font CDN stylesheets as <link>
                    if self._is_amp_font_stylesheet(href):
                        font_links.append(href)
                        tags_to_remove.append(tag)
                        continue
                    if href:
                        css_path = base_path / href
                        if css_path.is_file():
                            css = css_path.read_text(encoding="utf-8", errors="replace")
                            if self._looks_like_css(css):
                                css = self._rewrite_css_urls(
                                    css, css_path.parent, base_path, assets
                                )
                                css_blocks.append(css)
                    tags_to_remove.append(tag)
                    continue

                if tag.get("amp-boilerplate") is not None:
                    tags_to_remove.append(tag)
                    continue
                if tag.text and self._looks_like_css(tag.text):
                    css = self._rewrite_css_urls(tag.text, base_path, base_path, assets)
                    # Promote @import font URLs to AMP-allowed <link> tags
                    for match in re.finditer(
                        r"@import\s+(?:url\()?['\"]?(https?://[^'\")\s]+)['\"]?\)?\s*;?",
                        css,
                        flags=re.IGNORECASE,
                    ):
                        import_url = match.group(1)
                        if self._is_amp_font_stylesheet(import_url):
                            font_links.append(import_url)
                    css = re.sub(
                        r"@import\s+(?:url\()?['\"]?https?://[^;'\"\)]+['\"]?\)?\s*;?",
                        "",
                        css,
                        flags=re.IGNORECASE,
                    )
                    css_blocks.append(css)
                tags_to_remove.append(tag)

        for tag in tags_to_remove:
            tag.decompose()

        head = soup.find("head")
        if head and font_links:
            seen = set()
            for href in font_links:
                if href in seen:
                    continue
                seen.add(href)
                link = soup.new_tag("link", rel="stylesheet", href=href)
                head.insert(0, link)

        return css_blocks

    def _is_form_class(self, name: str) -> bool:
        if name in FORM_CLASSES:
            return True
        return any(name.startswith(prefix) for prefix in FORM_CLASS_PREFIXES)

    def _strip_form_classes(self, soup):
        for tag in soup.find_all(True):
            classes = tag.get("class")
            if not classes:
                continue
            class_list = classes if isinstance(classes, list) else classes.split()
            filtered = [name for name in class_list if not self._is_form_class(name)]
            if filtered:
                tag["class"] = filtered
            else:
                tag.attrs.pop("class", None)

    def _rewrite_converted_tag_selectors(self, css: str) -> str:
        """Rewrite CSS type selectors so rules still match AMP-converted tags."""
        if not css:
            return css
        for old, new in CSS_TAG_REWRITES:
            css = re.sub(
                rf"(?<![.\#\w-]){re.escape(old)}(?=[\s.\#\[:,>+~{{]|$)",
                new,
                css,
                flags=re.IGNORECASE,
            )
        return css

    def _rule_usage_score(self, rule, class_freq: dict[str, int]) -> int:
        """Higher score = more important to keep when packing under 75KB."""
        if isinstance(rule, AtRule):
            keyword = (rule.at_keyword or "").lower()
            if keyword in ("font-face", "page"):
                return 1_000_000
            if keyword.endswith("keyframes"):
                return 50_000
            if keyword == "media":
                return 10_000
            return 1_000

        if not isinstance(rule, QualifiedRule):
            return 0

        selector = tinycss2.serialize(rule.prelude)
        if selector.strip() in (":root", "html", "body", "*"):
            return 900_000

        classes = re.findall(r"\.(-?[_a-zA-Z]+[_a-zA-Z0-9-]*)", selector)
        if not classes:
            return 100

        # Weight by how often subject classes appear in the document
        parts = re.split(r"\s*[>+~]\s*|\s+", selector.strip())
        subject = parts[-1] if parts else selector
        subject_classes = re.findall(r"\.(-?[_a-zA-Z]+[_a-zA-Z0-9-]*)", subject)
        score = 0
        for name in subject_classes or classes:
            score += class_freq.get(name, 0) * 10
            score += 5
        return score

    def _shrink_css_to_limit(
        self, css: str, limit: int, class_freq: dict[str, int] | None = None
    ) -> str:
        """Keep highest-value rules until CSS fits AMP's amp-custom size budget."""
        encoded = css.encode("utf-8")
        if len(encoded) <= limit:
            return css

        rules = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
        freq = class_freq or {}
        ranked = sorted(
            rules,
            key=lambda rule: self._rule_usage_score(rule, freq),
            reverse=True,
        )

        kept = []
        size = 0
        for rule in ranked:
            piece = tinycss2.serialize([rule])
            piece_size = len(piece.encode("utf-8"))
            if size + piece_size > limit:
                continue
            kept.append(rule)
            size += piece_size

        # Preserve original-ish order for readability/cascade among kept rules
        kept_set = {id(rule) for rule in kept}
        ordered = [rule for rule in rules if id(rule) in kept_set]
        return tinycss2.serialize(ordered)

    def _prepare_css(self, css_blocks: list[str], soup) -> list[str]:
        css_blocks = [block.strip() for block in css_blocks if block and block.strip()]
        if not css_blocks:
            return css_blocks

        merged = "\n".join(css_blocks)
        # Keep styles attached to rewritten tags (img→amp-img, input→div, …)
        merged = self._rewrite_converted_tag_selectors(merged)
        merged = self._strip_css_nesting(merged)

        usage = self._collect_usage(soup)
        usage["tags"].update(
            {
                "amp-img",
                "amp-video",
                "amp-iframe",
                "div",
                "span",
                "button",
                "a",
                "i",
                "svg",
            }
        )

        purger = CSSPurger()
        purged = purger.purge(merged, usage)
        purged = self._sanitize_css_syntax(purged)

        # Do not truncate to AMP's 75KB budget — CSS size/syntax is handled manually.
        return [purged] if purged.strip() else []

    def _strip_css_nesting(self, css: str) -> str:
        """Remove nested CSS (&:hover {…}) which AMP rejects.

        Only matches nesting selectors like ``&:hover`` / ``&.foo``, not
        ``&`` inside url() query strings.
        """
        if not css or "&" not in css:
            return css
        prev = None
        while prev != css:
            prev = css
            css = re.sub(
                r"&\s*[:.#\[>+~][^{;]*\{[^{}]*\}",
                "",
                css,
            )
        return css

    def _inline_css(self, soup, css_blocks: list[str]):
        head = soup.find("head")
        if not head or not css_blocks:
            return

        self._remove_document_styles(soup, keep_boilerplate=True)

        merged = "\n".join(block.strip() for block in css_blocks if block.strip())
        if not self._is_already_amp(soup):
            merged = self._fix_amp_css(merged)
        else:
            merged = re.sub(r"@import\s+[^;]+;", "", merged, flags=re.IGNORECASE)
        merged = self._strip_css_important(merged)
        if not merged.strip():
            return

        style_tag = soup.new_tag("style")
        style_tag["amp-custom"] = ""
        style_tag.string = merged
        head.append(style_tag)

    def _is_boilerplate_style(self, style) -> bool:
        if style.get("amp-boilerplate") is not None:
            return True
        parent = style.parent
        if parent and parent.name == "noscript":
            return bool(parent.find("style", attrs={"amp-boilerplate": True})) or bool(
                parent.find("style", {"amp-boilerplate": ""})
            )
        return False

    def _remove_document_styles(self, soup, *, keep_boilerplate: bool = True):
        for style in soup.find_all("style"):
            if keep_boilerplate and self._is_boilerplate_style(style):
                continue
            style.decompose()

    def _consolidate_amp_custom_styles(self, soup):
        head = soup.find("head")
        if not head:
            return

        css_parts: list[str] = []
        for style in soup.find_all("style"):
            if self._is_boilerplate_style(style):
                continue
            content = (style.string or style.get_text() or "").strip()
            if content:
                css_parts.append(content)
            style.decompose()

        if not css_parts:
            if not head.find("style", attrs={"amp-custom": True}) and not head.find(
                "style", {"amp-custom": ""}
            ):
                style_tag = soup.new_tag("style")
                style_tag["amp-custom"] = ""
                head.append(style_tag)
            return

        merged = "\n".join(css_parts)
        merged = self._fix_amp_css(merged)
        merged = self._strip_css_important(merged)
        if not merged.strip():
            return

        style_tag = soup.new_tag("style")
        style_tag["amp-custom"] = ""
        style_tag.string = merged
        head.append(style_tag)

    def _clear_declaration_important(self, decls) -> list:
        kept = []
        for decl in decls:
            if isinstance(decl, Declaration):
                decl.important = False
                kept.append(decl)
        return kept

    def _strip_document_important(self, soup):
        for tag in soup.find_all(style=True):
            cleaned = self._strip_css_important(str(tag.get("style", ""))).strip()
            if cleaned:
                tag["style"] = cleaned
            else:
                tag.attrs.pop("style", None)

        for style in soup.find_all("style"):
            if self._is_boilerplate_style(style):
                continue
            content = style.string or style.get_text() or ""
            if not content:
                continue
            cleaned = self._strip_css_important(content)
            cleaned = self._fix_amp_css(cleaned)
            cleaned = self._strip_css_important(cleaned)
            style.string = cleaned

    def _remove_stylesheet_links(self, soup):
        for link in soup.find_all("link", rel="stylesheet"):
            href = link.get("href") or ""
            if self._is_amp_font_stylesheet(href):
                continue
            link.decompose()

    def _append_amp_custom_rule(self, soup, rule: str):
        head = soup.find("head")
        if not head:
            return

        amp_custom = head.find("style", attrs={"amp-custom": True})
        if not amp_custom:
            amp_custom = head.find("style", {"amp-custom": ""})

        if amp_custom:
            amp_custom.string = (amp_custom.string or "") + rule
            return

        style_tag = soup.new_tag("style")
        style_tag["amp-custom"] = ""
        style_tag.string = rule
        head.append(style_tag)

    def _fix_long_inline_styles(self, soup):
        counter = 0

        for tag in soup.find_all(style=True):
            style = str(tag.get("style", "")).strip()
            if not style:
                tag.attrs.pop("style", None)
                continue

            if len(style.encode("utf-8")) <= AMP_BODY_INLINE_STYLE_LIMIT:
                continue

            normalized = re.sub(r"\s+", " ", style).strip().rstrip(";")
            normalized = self._strip_css_important(normalized)

            if tag.name == "body":
                selector = "body"
            elif tag.get("id"):
                selector = f"#{tag['id']}"
            else:
                counter += 1
                class_name = f"amp-is-{counter}"
                classes = tag.get("class")
                if classes:
                    class_list = classes if isinstance(classes, list) else classes.split()
                    tag["class"] = class_list + [class_name]
                else:
                    tag["class"] = [class_name]
                selector = f".{class_name}"

            self._append_amp_custom_rule(soup, f"{selector}{{{normalized}}}")
            tag.attrs.pop("style", None)

    def _collect_usage(self, soup):
        usage = {"classes": set(), "ids": set(), "tags": set()}
        for tag in soup.find_all(True):
            usage["tags"].add(tag.name)
            if tag.get("id"):
                usage["ids"].add(tag["id"])
            classes = tag.get("class")
            if not classes:
                continue
            if isinstance(classes, str):
                usage["classes"].add(classes)
            else:
                usage["classes"].update(classes)
        return usage

    def _collect_html_assets(self, soup, assets: set[str]):
        skip_hrefs = {
            "stylesheet",
            "canonical",
            "alternate",
            "amphtml",
            "preconnect",
            "preload",
        }

        for tag in soup.find_all(True):
            if tag.get("src"):
                url = tag["src"]
                if self._is_local_asset(url):
                    self._add_asset(url, assets)

            href = tag.get("href")
            if not href or not self._is_local_asset(href):
                continue

            rel = tag.get("rel")
            if rel:
                rel_values = rel if isinstance(rel, list) else [rel]
                if any(r in skip_hrefs for r in rel_values):
                    continue

            self._add_asset(href, assets)

    def _remove_doctype(self, soup):
        for child in list(soup.contents):
            if isinstance(child, Doctype):
                child.extract()

    def _move_misplaced_head_content(self, soup):
        head = soup.find("head")
        body = soup.find("body")
        if not head or not body:
            return

        allowed = frozenset(
            {
                "base",
                "link",
                "meta",
                "noscript",
                "script",
                "style",
                "title",
            }
        )
        to_move = []
        for child in list(head.children):
            name = getattr(child, "name", None)
            if name and name not in allowed:
                to_move.append(child.extract())
        for tag in reversed(to_move):
            body.insert(0, tag)

    def _sanitize_css_syntax(self, css: str) -> str:
        if not css.strip():
            return ""

        def sanitize_declaration_at_rule(rule: AtRule) -> AtRule | None:
            if not rule.content:
                return rule
            decls = tinycss2.parse_declaration_list(
                tinycss2.serialize(rule.content),
                skip_comments=True,
                skip_whitespace=True,
            )
            valid = [decl for decl in decls if isinstance(decl, Declaration)]
            if not valid:
                return None
            rule.content = self._clear_declaration_important(valid)
            return rule

        def sanitize_rules(rules):
            kept = []
            for rule in rules:
                if isinstance(rule, ParseError):
                    continue
                if isinstance(rule, QualifiedRule):
                    decls = tinycss2.parse_declaration_list(
                        tinycss2.serialize(rule.content),
                        skip_comments=True,
                        skip_whitespace=True,
                    )
                    valid = self._clear_declaration_important(decls)
                    if not valid:
                        continue
                    rule.content = valid
                    kept.append(rule)
                    continue
                if isinstance(rule, AtRule):
                    keyword = rule.at_keyword.lower()
                    if keyword.endswith("keyframes"):
                        kept.append(rule)
                        continue
                    if keyword in _DECLARATION_AT_RULES:
                        sanitized = sanitize_declaration_at_rule(rule)
                        if sanitized is not None:
                            kept.append(sanitized)
                        continue
                    if keyword not in _AMP_ALLOWED_AT_RULES:
                        # Drop @container/@layer/@import/etc — invalid in amp-custom
                        continue
                    if rule.content:
                        inner = tinycss2.parse_rule_list(
                            tinycss2.serialize(rule.content),
                            skip_comments=True,
                            skip_whitespace=True,
                        )
                        sanitized = sanitize_rules(inner)
                        if not sanitized:
                            continue
                        rule.content = sanitized
                    kept.append(rule)
            return kept

        rules = tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True)
        return tinycss2.serialize(sanitize_rules(rules))

    _IMPORTANT_RE = re.compile(
        r"!(?:\s|/\*.*?\*/|[\ufeff\u200b\u200c\u200d\u00a0])*important\b",
        flags=re.IGNORECASE | re.DOTALL,
    )

    def _strip_css_important(self, css: str) -> str:
        if not css:
            return ""
        prev = None
        while prev != css:
            prev = css
            css = self._IMPORTANT_RE.sub("", css)
        return css

    def _clean_css(self, css: str):
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
        css = self._strip_css_important(css)
        return re.sub(r"\s+", " ", css).strip()

    def _fix_amp_css(self, css: str) -> str:
        css = re.sub(
            r"url\s*\(\s*(['\"]?)\s*//",
            r"url(\1https://",
            css,
            flags=re.IGNORECASE,
        )
        css = re.sub(
            r'url\s*\(\s*(["\']?)http://',
            r"url(\1https://",
            css,
            flags=re.IGNORECASE,
        )
        css = self._sanitize_css_urls(css)
        css = re.sub(r";{2,}", ";", css)
        css = re.sub(r"@charset\s+[^;]+;", "", css, flags=re.IGNORECASE)
        css = re.sub(r"@import\s+[^;]+;", "", css, flags=re.IGNORECASE)
        css = re.sub(r"@(?:-ms-|-webkit-|-o-)?viewport\s*\{[^}]*\}", "", css)
        css = re.sub(r"@media\s+not\s+all\s+and\s+", "@media ", css, flags=re.IGNORECASE)
        css = re.sub(r"@media\s*\{", "@media all{", css)
        css = re.sub(r"--sxs\s*\{[^}]*\}", "", css)
        css = re.sub(r"\boutline-color\s*:\s*0\b", "outline-color:transparent", css)
        css = re.sub(r";\*[^;{}]+", "", css)
        css = re.sub(r"\{\*[^;{}]+;?", "{", css)
        css = re.sub(r";\s*zoom\s*:\s*1\b", "", css, flags=re.IGNORECASE)
        css = re.sub(r"\*zoom\s*:\s*1\s*;?", "", css, flags=re.IGNORECASE)
        return css

    def _amp_extension_snippet(self, soup) -> str:
        snippets = []
        needed = {element for element in AMP_EXTENSIONS if soup.find(element)}
        if soup.find("amp-state"):
            needed.add("amp-bind")

        templates = {name for name in AMP_TEMPLATES if soup.find("template", attrs={"type": name})}

        for element in sorted(needed):
            src = AMP_EXTENSIONS[element]
            snippets.append(f'<script async custom-element="{element}" src="{src}"></script>')
        for name in sorted(templates):
            src = AMP_TEMPLATES[name]
            snippets.append(f'<script async custom-template="{name}" src="{src}"></script>')
        return "".join(snippets)

    def _enforce_amp_custom_size(self, soup):
        """Sanitize amp-custom CSS. Size limit is not enforced (CSS fixed manually)."""
        head = soup.find("head")
        if not head:
            return
        amp_custom = head.find("style", attrs={"amp-custom": True}) or head.find(
            "style", {"amp-custom": ""}
        )
        if not amp_custom:
            return
        css = amp_custom.string or amp_custom.get_text() or ""
        css = self._strip_css_nesting(css)
        css = self._sanitize_css_syntax(css)
        amp_custom.string = css

    def _format_html(self, soup) -> str:
        if soup.html:
            lang = soup.html.get("lang")
            html_style = soup.html.get("style")
            html_class = soup.html.get("class")
            soup.html.attrs.clear()
            soup.html.attrs[AMP_HTML_ATTR] = ""
            if lang:
                soup.html.attrs["lang"] = lang
            if html_style:
                soup.html.attrs["style"] = html_style
            if html_class:
                soup.html.attrs["class"] = html_class

        html = soup.prettify(formatter="html")
        html = self._strip_amp_head_markup(html)
        html = re.sub(r"<noscript>\s*</noscript>", "", html, flags=re.IGNORECASE)
        head_snippet = AMP_HEAD_SNIPPET + self._amp_extension_snippet(soup)
        html = re.sub(r"(<head>\s*)", r"\1" + head_snippet, html, count=1)
        html = re.sub(r" ⚡=\"\"", " ⚡", html, count=1)
        html = re.sub(r'\samp-custom=""', " amp-custom", html)
        html = re.sub(
            r'<html lang="([^"]*)" ⚡>',
            r'<html ⚡ lang="\1">',
            html,
            count=1,
        )
        html = re.sub(r'\sdisabled="true"', " disabled", html)
        html = re.sub(r'\sdisabled="false"', "", html)
        html = re.sub(r"<!DOCTYPE[^>]*>", "", html, count=1, flags=re.IGNORECASE)
        html = "<!doctype html>\n" + html.lstrip()
        return html
