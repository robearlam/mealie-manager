"""URL and domain normalisation and matching (ADR-007, F08). Standard library only."""

import re
from urllib.parse import urlsplit, urlunsplit

_TRACKING_EXACT = frozenset({"fbclid", "gclid"})
_LABEL = re.compile(r"^[a-z0-9-]+$")
_DOMAIN_FORBIDDEN = ("://", "/", "?", "#", "@", ":")


def _is_tracking(segment: str) -> bool:
    key = segment.split("=", 1)[0].lower()
    return key.startswith("utm_") or key in _TRACKING_EXACT


def normalise_url(url: str) -> str | None:
    """Canonical form of an http(s) URL, or None when it is not one (F08).

    Lower-cases scheme and host, drops utm_*, fbclid and gclid params and the fragment, and
    drops one trailing slash from the path. ``www.`` is kept.
    """
    text = url.strip()
    if not text:
        return None
    try:
        parts = urlsplit(text)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https") or not host:
        return None
    host = host.lower()
    netloc = f"[{host}]" if ":" in host else host
    if port is not None:
        netloc = f"{netloc}:{port}"
    if parts.username is not None:
        userinfo = parts.username
        if parts.password is not None:
            userinfo = f"{userinfo}:{parts.password}"
        netloc = f"{userinfo}@{netloc}"
    path = parts.path[:-1] if parts.path.endswith("/") else parts.path
    kept = [seg for seg in parts.query.split("&") if seg and not _is_tracking(seg)]
    return urlunsplit((scheme, netloc, path, "&".join(kept), ""))


def url_host(url: str) -> str | None:
    """Lower-case hostname (no port) of an http(s) URL, or None."""
    try:
        parts = urlsplit(url.strip())
        host = parts.hostname
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not host:
        return None
    return host.lower()


def normalise_domain(value: str) -> str | None:
    """Canonical site-list entry: lower-case, no leading ``www.``; None if not a bare host."""
    text = value.strip().lower()
    if not text or any(ch.isspace() for ch in text):
        return None
    if any(token in text for token in _DOMAIN_FORBIDDEN):
        return None
    text = text.removeprefix("www.")
    if "." not in text:
        return None
    if not all(_LABEL.match(label) for label in text.split(".")):
        return None
    return text


def list_site(url: str) -> str | None:
    """The site-list entry for a URL's host, or None when the host cannot be listed (ADR-022)."""
    return normalise_domain(url_host(url) or "")


def domain_matches(entry: str, host: str) -> bool:
    """True when ``host`` is ``entry`` or a subdomain of it (ADR-007)."""
    if not entry:
        return False
    return host == entry or host.endswith("." + entry)
