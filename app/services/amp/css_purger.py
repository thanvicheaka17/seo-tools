import re
from dataclasses import dataclass

import tinycss2
from tinycss2 import parse_blocks_contents


@dataclass
class PurgeStats:
    bytes_before: int
    bytes_after: int
    rules_before: int
    rules_after: int

    @property
    def bytes_removed(self) -> int:
        return self.bytes_before - self.bytes_after

    @property
    def rules_removed(self) -> int:
        return self.rules_before - self.rules_after


class CSSPurger:
    _CLASS_RE = re.compile(r"\.(-?[_a-zA-Z]+[_a-zA-Z0-9-]*)")
    _ID_RE = re.compile(r"#(-?[_a-zA-Z]+[_a-zA-Z0-9-]*)")
    _TAG_RE = re.compile(r"(?<![.#\w-])([a-zA-Z][\w-]*)(?=[\s.#[:,\[+>~]|$)")
    _GLOBAL_SELECTORS = frozenset({":root", "html", "body", "*"})
    _MEDIA_BP_RE = re.compile(
        r"(max|min)-width\s*:\s*([\d.]+px)",
        re.IGNORECASE,
    )

    _REMOVED_TAGS = frozenset(
        {
            "canvas",
            "datalist",
            "form",
            "input",
            "marquee",
            "option",
            "optgroup",
            "select",
            "template",
            "textarea",
        }
    )

    _COMMON_TAGS = frozenset(
        {
            "a",
            "article",
            "aside",
            "br",
            "button",
            "dd",
            "div",
            "dl",
            "dt",
            "em",
            "figcaption",
            "figure",
            "footer",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "header",
            "hr",
            "i",
            "img",
            "label",
            "li",
            "main",
            "nav",
            "ol",
            "p",
            "section",
            "small",
            "span",
            "strong",
            "table",
            "tbody",
            "td",
            "tfoot",
            "th",
            "thead",
            "tr",
            "ul",
        }
    )

    _PASSTHROUGH_AT_RULES = frozenset(
        {
            "font-face",
            "page",
        }
    )

    _DROP_AT_RULES = frozenset(
        {
            "import",
            "viewport",
            "container",
            "layer",
            "property",
            "scope",
            "starting-style",
            "charset",
            "namespace",
            "document",
        }
    )

    _ANIMATION_RE = re.compile(
        r"animation(?:-name)?\s*:\s*([a-zA-Z0-9_-]+)",
        re.IGNORECASE,
    )
    _ICON_ATTR_RE = re.compile(
        r'\[class(?:\^|\*)?=\s*["\'](?:icon-|\sicon-)',
        re.IGNORECASE,
    )
    _GLYPHICON_ATTR_RE = re.compile(
        r'\[class(?:\^|\*|~)?=\s*["\'](?:glyphicon|\sglyphicon)',
        re.IGNORECASE,
    )
    _ICON_CLASS_RE = re.compile(r"^icon-")
    _GLYPHICON_CLASS_RE = re.compile(r"^glyphicon(?:-|$)")
    _STITCHES_CLASS_RE = re.compile(r"^[ct]-[A-Za-z0-9]+")
    _PSEUDO_STRIP_RE = re.compile(
        r":(?:"
        r"hover|focus|active|visited|link|before|after|first-child|last-child|"
        r"nth-child\([^)]+\)|nth-of-type\([^)]+\)|not\([^)]+\)"
        r")",
        re.IGNORECASE,
    )
    _MODIFIER_NAMES = frozenset(
        {
            "active",
            "collapsed",
            "current",
            "disabled",
            "expanded",
            "fade",
            "first",
            "focus",
            "hidden",
            "hide",
            "hover",
            "in",
            "last",
            "open",
            "selected",
            "show",
            "visible",
        }
    )
    _MODIFIER_PREFIXES = ("is-", "has-", "js-")
    _MODIFIER_SUFFIXES = (
        "-active",
        "-collapsed",
        "-current",
        "-disabled",
        "-expanded",
        "-first",
        "-focus",
        "-hidden",
        "-hide",
        "-hover",
        "-last",
        "-open",
        "-selected",
        "-show",
        "-visible",
    )
    _RESPONSIVE_COL_RE = re.compile(r"^col-(xs|sm|md|lg)(?:-(?:offset-)?\d+)?$")
    _RESPONSIVE_PREFIXES = (
        "col-xs-",
        "col-sm-",
        "col-md-",
        "col-lg-",
        "col-xs-offset-",
        "col-sm-offset-",
        "col-md-offset-",
        "col-lg-offset-",
        "hidden-",
        "visible-",
        "visible-xs",
        "visible-sm",
        "visible-md",
        "visible-lg",
        "pull-xs-",
        "pull-sm-",
        "pull-md-",
        "pull-lg-",
        "d-none",
        "d-block",
        "d-inline",
        "d-flex",
        "d-xs-",
        "d-sm-",
        "d-md-",
        "d-lg-",
        "offset-xs-",
        "offset-sm-",
        "offset-md-",
        "offset-lg-",
        "navbar-",
    )
    _TYPOGRAPHY_TAGS = frozenset(
        {
            "a",
            "button",
            "em",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "label",
            "li",
            "ol",
            "p",
            "small",
            "strong",
            "ul",
        }
    )

    _MODAL_POPUP_KEYWORDS = ("modal", "popup", "pop-up", "pop_up", "lightbox")
    _MODAL_POPUP_OVERLAY_KEYWORDS = (
        "modal",
        "popup",
        "lightbox",
        "dialog",
        "backdrop",
    )
    _MODAL_POPUP_EXACT = frozenset(
        {
            "dialog",
            "lightbox",
            "md-overlay",
            "modal",
            "modal-backdrop",
            "modal-body",
            "modal-content",
            "modal-dialog",
            "modal-footer",
            "modal-header",
            "modal-open",
            "modal-overlay",
            "modal-title",
            "modal-wrapper",
            "nifty-modal",
            "overlay",
            "page-overlay",
            "popover",
            "pop-up",
            "popup",
            "popup-container",
            "popup-modal",
            "popup-overlay",
            "screen-overlay",
            "site-overlay",
            "fancybox",
            "fancybox-container",
            "fancybox-bg",
            "fancybox-inner",
            "fancybox-content",
            "fancybox-slide",
            "fancybox-toolbar",
        }
    )
    # Only these (plus *-modal / *-popup roots) cause the element to be removed
    _MODAL_POPUP_ROOT_CLASSES = frozenset(
        {
            "dialog",
            "finance-popup",
            "layer-popup",
            "lightbox",
            "md-overlay",
            "modal",
            "modal-backdrop",
            "modal-open",
            "modal-wrapper",
            "nifty-modal",
            "overlay",
            "page-overlay",
            "popup-container",
            "popup-modal",
            "popup-overlay",
            "screen-overlay",
            "site-overlay",
            "fancybox",
            "fancybox-container",
        }
    )
    _MODAL_POPUP_CONTAINER_TAGS = frozenset(
        {
            "article",
            "aside",
            "dialog",
            "div",
            "footer",
            "header",
            "main",
            "nav",
            "section",
        }
    )
    _MODAL_ROOT_SUFFIXES = ("-modal", "-popup", "-lightbox", "-dialog")
    _MODAL_ROOT_PREFIXES = (
        "modal-",
        "popup-",
        "fancybox-",
        "nifty-modal",
        "md-overlay",
    )

    def purge(self, css: str, usage: dict) -> str:
        self._usage = self._expand_usage(usage)
        self._selector_cache = {}
        self.used_animations = self._collect_used_animations(css)

        rules = tinycss2.parse_stylesheet(
            css,
            skip_comments=True,
            skip_whitespace=True,
        )
        rules_before = len(rules)

        kept = []

        for rule in rules:
            processed = self._process_rule(rule)

            if processed is not None:
                kept.append(processed)

        kept = self._remove_duplicate_rules(kept)

        result = tinycss2.serialize(kept)
        self.last_stats = PurgeStats(
            bytes_before=len(css.encode("utf-8")),
            bytes_after=len(result.encode("utf-8")),
            rules_before=rules_before,
            rules_after=len(kept),
        )

        return result

    def strip_modal_popup(self, soup) -> None:
        for tag in list(soup.find_all(True)):
            if self._tag_is_modal_popup(tag):
                tag.decompose()

        for tag in soup.find_all(True):
            classes = tag.get("class")
            if not classes:
                continue
            class_list = classes if isinstance(classes, list) else classes.split()
            filtered = [name for name in class_list if not self._is_modal_popup_name(name)]
            if filtered:
                tag["class"] = filtered
            else:
                tag.attrs.pop("class", None)

        for tag in soup.find_all(True):
            for attr in ("data-target", "data-toggle", "data-dismiss", "data-trigger"):
                value = tag.get(attr)
                if not value:
                    continue
                target = str(value).strip().lstrip("#")
                if self._is_modal_popup_name(target):
                    tag.attrs.pop(attr, None)

    def _is_modal_root_name(self, name: str) -> bool:
        """True only for clear modal/popup roots — not every class containing 'modal'."""
        lower = name.lower().replace("_", "-")
        if lower in self._MODAL_POPUP_ROOT_CLASSES or lower in self._MODAL_POPUP_EXACT:
            return True
        if lower.endswith(self._MODAL_ROOT_SUFFIXES):
            return True
        if any(lower.startswith(prefix) for prefix in self._MODAL_ROOT_PREFIXES):
            return True
        return False

    def _is_modal_popup_name(self, name: str) -> bool:
        # Used for stripping leftover modal classes from kept elements / data-* targets
        return self._is_modal_root_name(name)

    def _is_fullscreen_overlay_style(self, style: str) -> bool:
        if not style:
            return False

        compact = re.sub(r"\s+", "", style.lower())
        if "position:fixed" not in compact:
            return False

        covers_viewport = ("100vw" in compact and "100vh" in compact) or (
            re.search(r"width:100%", compact)
            and re.search(r"height:100%", compact)
            and ("top:0" in compact or "inset:0" in compact)
        )
        if not covers_viewport:
            return False

        if not re.search(r"z-index:\d{3,}", compact):
            return False

        return (
            "backdrop-filter" in compact
            or "rgba(" in compact
            or re.search(r"background:(?:#(?:000|111)|rgba\()", compact)
        )

    def _tag_is_modal_popup(self, tag) -> bool:
        if tag.name in ("script", "style", "link", "meta", "body", "html", "head"):
            return False

        attrs = tag.attrs or {}

        role = (attrs.get("role") or "").lower()
        if role == "dialog":
            return True

        if str(attrs.get("aria-modal", "")).lower() == "true":
            return True

        # Exact/root-like ids only (not "open-modal-btn")
        tag_id = attrs.get("id") or ""
        if tag_id:
            lower_id = str(tag_id).lower().replace("_", "-")
            if (
                lower_id in self._MODAL_POPUP_ROOT_CLASSES
                or lower_id in self._MODAL_POPUP_EXACT
                or lower_id.endswith(self._MODAL_ROOT_SUFFIXES)
            ):
                return True

        style = attrs.get("style") or ""
        if isinstance(style, list):
            style = " ".join(style)
        if self._is_fullscreen_overlay_style(style):
            return True

        classes = attrs.get("class")
        if not classes:
            return False
        if isinstance(classes, str):
            classes = classes.split()

        for name in classes:
            lower = name.lower().replace("_", "-")
            if lower in self._MODAL_POPUP_ROOT_CLASSES:
                return True
            if not self._is_modal_root_name(name):
                continue
            if tag.name in self._MODAL_POPUP_CONTAINER_TAGS and (
                lower.endswith(self._MODAL_ROOT_SUFFIXES)
                or lower in self._MODAL_POPUP_EXACT
                or lower.startswith(("fancybox-", "nifty-modal", "popup-overlay", "modal-backdrop"))
            ):
                return True

        return False

    def _selector_modal_popup_names(self, selector: str) -> list[str]:
        return self._CLASS_RE.findall(selector) + self._ID_RE.findall(selector)

    def _is_modal_popup_subject(self, selector: str) -> bool:
        """Drop CSS only when the rightmost subject targets a modal/popup root."""
        segments = self._selector_segments(selector)
        if not segments:
            return False
        subject = segments[-1]
        for name in self._segment_classes(subject) + self._segment_ids(subject):
            if self._is_modal_root_name(name):
                return True
        return False

    def _is_modal_popup_selector(self, selector: str) -> bool:
        # Subject-only so shared .btn/.row rules under a modal ancestor stay
        return self._is_modal_popup_subject(selector)

    def finalize(self, css: str) -> str:
        rules = tinycss2.parse_stylesheet(
            css,
            skip_comments=True,
            skip_whitespace=True,
        )
        rules = self._remove_duplicate_rules(rules)

        result = tinycss2.serialize(rules)

        return result

    def _expand_usage(self, usage: dict) -> dict:
        classes = set(usage["classes"])
        breakpoints: set[str] = set()
        stitches_roots: set[str] = set()
        extra: set[str] = set()

        for cls in classes:
            match = self._RESPONSIVE_COL_RE.match(cls)
            if match:
                breakpoints.add(match.group(1))
            if cls.startswith("col-"):
                extra.add("__bootstrap_grid__")
            if "mobile" in cls.lower():
                extra.add("mobile")
            if "desktop" in cls.lower():
                extra.add("desktop")
            if cls.startswith("navbar"):
                extra.add("__navbar__")
            if self._GLYPHICON_CLASS_RE.match(cls):
                extra.add("__glyphicon__")
            if cls == "banner-carousel" or cls.startswith("slick-"):
                extra.add("__carousel__")
            if stitches_match := self._STITCHES_CLASS_RE.match(cls):
                stitches_roots.add(stitches_match.group(0))

        classes |= extra
        self._breakpoints_used = breakpoints
        self._stitches_roots = stitches_roots
        self._is_stitches_site = len(stitches_roots) >= 15
        return {"classes": classes, "ids": set(usage["ids"]), "tags": set(usage["tags"])}

    def _collect_used_animations(self, css: str):
        return set(self._ANIMATION_RE.findall(css))

    def _remove_duplicate_rules(self, rules):
        seen = set()
        unique = []

        for rule in rules:
            if getattr(rule, "type", None) == "error":
                continue
            text = tinycss2.serialize([rule])

            if text not in seen:
                seen.add(text)
                unique.append(rule)

        return unique

    def _process_rule(self, rule):
        if rule.type == "error":
            return None

        if rule.type == "qualified-rule":
            return self._purge_qualified(rule)

        if rule.type != "at-rule":
            return rule

        at_keyword = rule.at_keyword.lower()

        if at_keyword in self._DROP_AT_RULES:
            return None

        if at_keyword.endswith("keyframes"):
            name = tinycss2.serialize(rule.prelude).strip()

            if name not in self.used_animations:
                return None

            return rule

        if at_keyword in self._PASSTHROUGH_AT_RULES:
            return rule

        if rule.content:
            inner_css = tinycss2.serialize(rule.content)

            inner_rules = tinycss2.parse_rule_list(
                inner_css,
                skip_comments=True,
                skip_whitespace=True,
            )

            kept_inner = []

            for inner in inner_rules:
                processed = self._process_rule(inner)

                if processed is not None:
                    kept_inner.append(processed)

            if not kept_inner:
                return None

            rule.content = parse_blocks_contents(
                tinycss2.serialize(kept_inner),
                skip_comments=True,
                skip_whitespace=True,
            )

        return rule

    def _purge_qualified(self, rule):
        selector_text = tinycss2.serialize(rule.prelude).strip()

        selectors = [s.strip() for s in selector_text.split(",") if s.strip()]

        used_selectors = []

        for selector in selectors:
            if self._is_used(selector):
                used_selectors.append(selector)

        if not used_selectors:
            return None

        rule.prelude = tinycss2.parse_component_value_list(",".join(used_selectors))

        return rule

    def _selector_tags(self, selector: str) -> set[str]:
        tags = set(self._TAG_RE.findall(selector))
        attr_tag = re.match(r"^([a-zA-Z][\w-]*)\[", selector.strip())
        if attr_tag:
            tags.add(attr_tag.group(1))
        return tags

    def _has_icon_classes(self) -> bool:
        return any(self._ICON_CLASS_RE.match(name) for name in self._usage["classes"])

    def _has_glyphicon_classes(self) -> bool:
        return "__glyphicon__" in self._usage["classes"]

    def _has_carousel_classes(self) -> bool:
        return "__carousel__" in self._usage["classes"]

    def _glyphicon_family_used(self, name: str) -> bool:
        return self._has_glyphicon_classes() and bool(self._GLYPHICON_CLASS_RE.match(name))

    def _carousel_family_used(self, name: str) -> bool:
        if not self._has_carousel_classes():
            return False
        if name in ("banner", "banner-carousel", "carousel", "carousel-indicators"):
            return True
        return name.startswith("slick-")

    def _stitches_root(self, name: str) -> str | None:
        match = self._STITCHES_CLASS_RE.match(name)
        return match.group(0) if match else None

    def _stitches_family_used(self, name: str) -> bool:
        if not self._is_stitches_site:
            return False
        root = self._stitches_root(name)
        return bool(root and root in self._stitches_roots)

    def _is_responsive_class(self, name: str) -> bool:
        if name in ("desktop", "mobile", "tablet"):
            return True
        if "media-only" in name or "media-only" in name.lower():
            return True
        if re.match(r"^col-(xs|sm|md|lg)$", name):
            return True
        return any(name.startswith(prefix) for prefix in self._RESPONSIVE_PREFIXES)

    def _responsive_family_used(self, name: str) -> bool:
        if not self._breakpoints_used and not self._is_stitches_site:
            # Still keep desktop/mobile/tablet variants when either is present
            if name in ("desktop", "mobile", "tablet"):
                return bool(self._usage["classes"] & {"desktop", "mobile", "tablet"})
            return False

        match = re.match(r"^col-(xs|sm|md|lg)", name)
        if match:
            return match.group(1) in self._breakpoints_used

        if name.startswith(("hidden-", "visible-")):
            return bool(self._breakpoints_used)

        if name.startswith("navbar-"):
            return "__navbar__" in self._usage["classes"]

        if name in ("desktop", "mobile", "tablet"):
            # Keep both mobile and desktop rules if the page uses either
            return bool(self._usage["classes"] & {"desktop", "mobile", "tablet"})

        if "media-only" in name.lower():
            return self._is_stitches_site

        if name.startswith(
            ("pull-", "d-none", "d-block", "d-inline", "d-flex", "d-xs-", "d-sm-", "d-md-", "d-lg-")
        ):
            return bool(self._breakpoints_used) or self._is_stitches_site

        return False

    def _is_modifier_class(self, name: str) -> bool:
        lower = name.lower()
        if lower in self._MODIFIER_NAMES:
            return True
        if lower.startswith(self._MODIFIER_PREFIXES):
            return True
        if lower.endswith(self._MODIFIER_SUFFIXES):
            return True
        if lower.startswith("hidden-") or lower.startswith("visible-"):
            return True
        if "media-only" in lower or "-variant-" in lower or "-selected-" in lower:
            return True
        # Treat viewport wrappers as modifiers whenever any is present
        if lower in ("desktop", "mobile", "tablet"):
            return bool(self._usage["classes"] & {"desktop", "mobile", "tablet"})
        if self._is_responsive_class(name):
            return self._responsive_family_used(name)
        if self._stitches_family_used(name):
            return True
        if self._glyphicon_family_used(name):
            return True
        if self._carousel_family_used(name):
            return True
        return False

    def _classes_match(self, classes: list[str]) -> bool:
        if not classes:
            return False
        required = [name for name in classes if not self._is_modifier_class(name)]
        if not required:
            required = classes
        # Keep if ANY required class is used (subject-friendly). Requiring every
        # ancestor class dropped large amounts of real layout CSS on AMP pages.
        return any(name in self._usage["classes"] for name in required)

    def _subject_matches(self, selector: str) -> bool:
        """True when the rightmost selector segment targets used classes/ids/tags."""
        segments = self._selector_segments(selector)
        if not segments:
            return False
        subject = segments[-1]
        classes = self._segment_classes(subject)
        ids = self._segment_ids(subject)
        tags = self._segment_tags(subject)

        if classes and any(name in self._usage["classes"] for name in classes):
            return True
        if ids and any(name in self._usage["ids"] for name in ids):
            return True
        if tags & self._REMOVED_TAGS:
            return False
        if tags and tags.issubset(self._usage["tags"]):
            if not tags.issubset(self._COMMON_TAGS):
                return True
            if tags.issubset(self._TYPOGRAPHY_TAGS):
                return True
        return False

    def _selector_segments(self, selector: str) -> list[str]:
        cleaned = self._PSEUDO_STRIP_RE.sub("", selector)
        parts = re.split(r"\s*[+>~]\s*|\s+", cleaned.strip())
        return [part.strip() for part in parts if part.strip()]

    def _segment_classes(self, segment: str) -> list[str]:
        return self._CLASS_RE.findall(segment)

    def _segment_ids(self, segment: str) -> list[str]:
        return self._ID_RE.findall(segment)

    def _segment_tags(self, segment: str) -> set[str]:
        return self._selector_tags(segment)

    def _segment_is_required(self, segment: str) -> bool:
        if self._ICON_ATTR_RE.search(segment) or self._GLYPHICON_ATTR_RE.search(segment):
            return True

        classes = self._segment_classes(segment)
        ids = self._segment_ids(segment)
        tags = self._segment_tags(segment)

        if classes or ids:
            return True
        if tags & self._REMOVED_TAGS:
            return True
        return not tags.issubset(self._COMMON_TAGS)

    def _segment_matches(self, segment: str) -> bool:
        if self._ICON_ATTR_RE.search(segment):
            return self._has_icon_classes()
        if self._GLYPHICON_ATTR_RE.search(segment):
            return self._has_glyphicon_classes()

        classes = self._segment_classes(segment)
        ids = self._segment_ids(segment)
        tags = self._segment_tags(segment)

        if tags & self._REMOVED_TAGS:
            return False
        if classes:
            return self._classes_match(classes)
        if ids:
            return all(name in self._usage["ids"] for name in ids)
        if tags:
            if tags.issubset(self._TYPOGRAPHY_TAGS):
                return tags.issubset(self._usage["tags"])
            return not tags.issubset(self._COMMON_TAGS) and tags.issubset(self._usage["tags"])
        return False

    def _selector_references_usage(self, selector: str) -> bool:
        classes = self._CLASS_RE.findall(selector)
        if classes:
            required = [name for name in classes if not self._is_modifier_class(name)]
            if not required:
                required = classes
            return any(name in self._usage["classes"] for name in required)

        ids = self._ID_RE.findall(selector)
        if ids:
            return any(name in self._usage["ids"] for name in ids)

        tags = self._selector_tags(selector)
        if tags and tags & self._usage["tags"]:
            if not tags.issubset(self._COMMON_TAGS):
                return True
            if tags.issubset(self._TYPOGRAPHY_TAGS):
                return True

        return False

    def _is_used(self, selector: str) -> bool:
        cached = self._selector_cache.get(selector)
        if cached is not None:
            return cached

        selector = selector.strip()
        if not selector:
            result = False
        elif self._is_modal_popup_subject(selector):
            # Drop rules whose subject is a modal/popup root
            result = False
        elif selector in self._GLOBAL_SELECTORS:
            result = True
        elif self._ICON_ATTR_RE.search(selector):
            result = self._has_icon_classes()
        elif self._GLYPHICON_ATTR_RE.search(selector):
            result = self._has_glyphicon_classes()
        else:
            base = re.split(r"[:[\s,+>~]", selector, maxsplit=1)[0]
            if base.startswith("*::") or base.startswith("::"):
                result = True
            elif self._subject_matches(selector):
                # Prefer subject match so ancestor wrappers (.mobile/.desktop)
                # do not discard real element styles.
                result = True
            else:
                segments = self._selector_segments(selector)
                if segments:
                    required = [
                        segment for segment in segments if self._segment_is_required(segment)
                    ]
                    if required:
                        result = all(self._segment_matches(segment) for segment in required)
                    else:
                        result = False
                else:
                    result = self._segment_matches(selector)

        self._selector_cache[selector] = result
        return result

    def _normalize_prelude(self, prelude: str) -> str:
        return re.sub(r"\s+", "", prelude.lower())

    def _inner_rules(self, media_rule):
        if not media_rule.content:
            return []

        inner_css = tinycss2.serialize(media_rule.content)
        return tinycss2.parse_rule_list(
            inner_css,
            skip_comments=True,
            skip_whitespace=True,
        )

    def _selector_key(self, rule) -> str:
        return re.sub(r"\s+", " ", tinycss2.serialize(rule.prelude).strip())

    def _set_inner_rules(self, media_rule, inner_rules):
        if inner_rules:
            media_rule.content = parse_blocks_contents(
                tinycss2.serialize(inner_rules),
                skip_comments=True,
                skip_whitespace=True,
            )
        else:
            media_rule.content = None

    def _merge_duplicate_media(self, rules):
        merged = []
        media_groups: dict[str, list] = {}

        for rule in rules:
            if rule.type != "at-rule" or rule.at_keyword.lower() != "media":
                merged.append(rule)
                continue

            prelude = self._normalize_prelude(tinycss2.serialize(rule.prelude))
            media_groups.setdefault(prelude, []).append(rule)

        for group in media_groups.values():
            if len(group) == 1:
                merged.append(group[0])
                continue

            combined = []
            for rule in group:
                combined.extend(self._inner_rules(rule))

            combined = self._dedupe_rules(combined)
            base_rule = group[0]
            self._set_inner_rules(base_rule, combined)
            merged.append(base_rule)

        return merged

    def _dedupe_rules(self, rules):
        by_key: dict[str, object] = {}
        order = []

        for rule in rules:
            if rule.type == "qualified-rule":
                key = "q:" + self._selector_key(rule)
            elif rule.type == "at-rule":
                key = "a:" + self._normalize_prelude(tinycss2.serialize(rule.prelude))
            else:
                key = tinycss2.serialize([rule])
            if key not in by_key:
                order.append(key)
            by_key[key] = rule

        return [by_key[key] for key in order]
