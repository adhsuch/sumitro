#!/usr/bin/env python3
"""domain_finder.py

Domain discovery/audit collector:
  * seeds.txt -> Certificate Transparency (crt.sh) + DuckDuckGo dorks
  * seed HTML outbound links / redirect domains
  * desktop vs Googlebot User-Agent comparison for cloaking
  * active HTTP 200/301/302 validation + keyword matching
  * unique verified domains/URLs -> discovered_domains.csv

Install:
    python3 -m pip install requests ddgs tldextract

Example:
    python3 domain_finder.py --seeds seeds.txt --output discovered_domains.csv \
        --keyword "dinas pendidikan" --keyword "sekolah" \
        --max-urls 250 --timeout 15 --delay-min 1.0 --delay-max 3.0

Notes:
  * Public HTTP(S) targets only; localhost/private literals and common
    analytics/social/CDN hosts are ignored by default.
  * TLS verification is enabled. Use --insecure only for trusted audit scopes
    with broken certificates.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import ipaddress
import json
import logging
import os
import random
import re
import sys
import tempfile
import time
import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlparse, urlunparse

import requests

try:
    import tldextract

    # Bundled PSL snapshot, no network fetch during runtime.
    _TLD_EXTRACT = tldextract.TLDExtract(suffix_list_urls=())
except Exception:  # pragma: no cover - optional fallback
    _TLD_EXTRACT = None

try:
    from ddgs import DDGS
except Exception:  # pragma: no cover - compatibility with old package name
    try:
        from duckduckgo_search import DDGS
    except Exception:
        DDGS = None  # type: ignore[assignment]


LOGGER = logging.getLogger("domain_finder")

DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)
GOOGLEBOT_UA = (
    "Mozilla/5.0 (compatible; Googlebot/2.1; "
    "+http://www.google.com/bot.html)"
)

ACTIVE_STATUSES = {200, 301, 302}
RETRY_STATUSES = {429, 500, 502, 503, 504}
PAGE_READ_LIMIT = 3_000_000
CT_READ_LIMIT = 32_000_000
MAX_TEXT_CHARS = 50_000
MAX_TITLE_CHARS = 500
MAX_LINKS_PER_PAGE = 5_000

TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "dclid",
    "msclkid",
    "yclid",
    "_ga",
    "_gl",
    "mc_cid",
    "mc_eid",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "utm_name",
    "utm_reader",
    "utm_referrer",
    "utm_social",
    "utm_social-type",
}

IGNORED_HOST_SUFFIXES = (
    "google.com",
    "google.co.id",
    "googleapis.com",
    "gstatic.com",
    "googleusercontent.com",
    "facebook.com",
    "facebook.net",
    "fbcdn.net",
    "instagram.com",
    "cdninstagram.com",
    "twitter.com",
    "x.com",
    "t.co",
    "youtube.com",
    "ytimg.com",
    "linkedin.com",
    "whatsapp.com",
    "wa.me",
    "t.me",
    "telegram.org",
    "cloudflare.com",
    "cloudflareinsights.com",
    "cdnjs.cloudflare.com",
    "jsdelivr.net",
    "bootstrapcdn.com",
    "fontawesome.com",
    "jquery.com",
    "doubleclick.net",
    "googletagmanager.com",
    "google-analytics.com",
    "w3.org",
    "schema.org",
    "wordpress.org",
    "gmpg.org",
)

PRIVATE_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".lan",
    ".home.arpa",
)

STOPWORDS = {
    "about",
    "adalah",
    "agar",
    "akan",
    "anda",
    "atau",
    "bagi",
    "baru",
    "beranda",
    "berita",
    "bisa",
    "click",
    "contact",
    "content",
    "dalam",
    "dapat",
    "dari",
    "datang",
    "dengan",
    "di",
    "ini",
    "informasi",
    "itu",
    "juga",
    "karena",
    "kegiatan",
    "ke",
    "kami",
    "kita",
    "kontak",
    "layanan",
    "lebih",
    "login",
    "masuk",
    "menu",
    "more",
    "news",
    "official",
    "oleh",
    "pada",
    "page",
    "publik",
    "read",
    "resmi",
    "saat",
    "sebagai",
    "selamat",
    "serta",
    "situs",
    "skip",
    "telah",
    "tentang",
    "tidak",
    "untuk",
    "utama",
    "website",
    "welcome",
    "yang",
}

TLD_TOKENS = {
    "ac",
    "biz",
    "co",
    "com",
    "desa",
    "go",
    "id",
    "mil",
    "my",
    "net",
    "or",
    "org",
    "sch",
    "web",
    "www",
}

_COMMON_SECOND_LEVEL = {
    "ac.id",
    "biz.id",
    "co.id",
    "desa.id",
    "go.id",
    "mil.id",
    "my.id",
    "net.id",
    "or.id",
    "sch.id",
    "web.id",
}

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_LABEL_RE = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
_HTML_SKIP_TAGS = {"script", "style", "noscript", "template", "svg"}


# ---------------------------------------------------------------------------
# URL / domain helpers
# ---------------------------------------------------------------------------


def normalize_host(host: str) -> str:
    """Return a lowercase IDNA host, or '' for invalid/IP/private-literal hosts."""
    if not host:
        return ""
    value = host.strip().lower().rstrip(".")
    if value.startswith("[") and value.endswith("]"):
        return ""
    try:
        value = value.encode("idna").decode("ascii")
    except Exception:
        return ""
    if len(value) > 253 or "." not in value:
        return ""
    try:
        ipaddress.ip_address(value)
        return ""
    except ValueError:
        pass
    labels = value.split(".")
    if len(labels[-1]) < 2:
        return ""
    if any(not _LABEL_RE.match(label) for label in labels):
        return ""
    return value


def host_is_public(host: str) -> bool:
    if not host:
        return False
    if host == "localhost":
        return False
    return not any(host.endswith(suffix) for suffix in PRIVATE_HOST_SUFFIXES)


def registrable_domain(host: str) -> str:
    """Best-effort registrable domain, e.g. a.foo.go.id -> foo.go.id."""
    host = normalize_host(host)
    if not host:
        return ""
    if _TLD_EXTRACT is not None:
        try:
            extracted = _TLD_EXTRACT(host)
            top = getattr(extracted, "top_domain_under_public_suffix", "")
            if top:
                return top
            if extracted.domain and extracted.suffix:
                return f"{extracted.domain}.{extracted.suffix}"
            return host
        except Exception:
            pass
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in _COMMON_SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def is_ignored_host(host: str) -> bool:
    return any(
        host == suffix or host.endswith("." + suffix)
        for suffix in IGNORED_HOST_SUFFIXES
    )


def canonicalize_url(url: str, base: Optional[str] = None) -> str:
    """Normalize an absolute/relative URL for dedupe and safe HTTP requests."""
    if not url:
        return ""
    raw = url.strip()
    if base:
        raw = urljoin(base, raw)
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = "https:" + raw

    lower = raw.lower()
    if "://" not in raw:
        # Reject non-HTTP schemes such as mailto:, tel:, javascript:, data:.
        # Allow host:port (example.com:8443/path) to be upgraded to https.
        if re.match(r"^[a-z][a-z0-9+.-]*:", lower) and not re.match(
            r"^[^/:]+:\d+(?:/|$)", raw
        ):
            return ""
        raw = "https://" + raw

    try:
        parsed = urlparse(raw)
        scheme = parsed.scheme.lower()
        if scheme not in {"http", "https"}:
            return ""
        hostname = parsed.hostname
    except ValueError:
        return ""

    host = normalize_host(hostname or "")
    if not host or not host_is_public(host):
        return ""

    try:
        port = parsed.port
    except ValueError:
        return ""
    default_port = 80 if scheme == "http" else 443
    netloc = host if not port or port == default_port else f"{host}:{port}"

    path = parsed.path or "/"

    query_pairs = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() not in TRACKING_QUERY_KEYS:
            query_pairs.append((key, value))
    query = urlencode(query_pairs, doseq=True)

    return urlunparse((scheme, netloc, path, "", query, ""))


def host_from_url(url: str) -> str:
    try:
        return normalize_host(urlparse(url).hostname or "")
    except ValueError:
        return ""


def sanitize_url_for_search(url: str) -> str:
    """Unwrap DuckDuckGo redirect links before canonicalization."""
    if not url:
        return ""
    value = url.strip()
    if value.startswith("//"):
        value = "https:" + value
    try:
        parsed = urlparse(value)
    except ValueError:
        return ""
    if parsed.netloc.lower().endswith("duckduckgo.com"):
        params = dict(parse_qsl(parsed.query, keep_blank_values=True))
        if params.get("uddg"):
            value = unquote(params["uddg"])
    return canonicalize_url(value)


def normalize_seed(value: str) -> str:
    return canonicalize_url(value)


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------


def clean_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "")
    value = _CONTROL_RE.sub(" ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_match_text(value: str) -> str:
    """Lowercase, punctuation-free text used for keyword matching."""
    value = unicodedata.normalize("NFKC", value or "").lower()
    value = value.replace("_", " ")
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def extract_tokens(value: str, limit: int = 8) -> List[str]:
    tokens: List[str] = []
    for token in normalize_match_text(value).split():
        if len(token) < 4:
            continue
        if token in STOPWORDS or token in TLD_TOKENS:
            continue
        if token.isdigit():
            continue
        if token not in tokens:
            tokens.append(token)
        if len(tokens) >= limit:
            break
    return tokens


def normalize_terms(terms: Iterable[str]) -> List[str]:
    output: List[str] = []
    seen: Set[str] = set()
    for term in terms:
        normalized = normalize_match_text(term)
        if not normalized:
            continue
        words = normalized.split()
        if len(words) > 12:
            normalized = " ".join(words[:12])
        if len(words) == 1 and (len(normalized) < 3 or normalized in TLD_TOKENS):
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        output.append(normalized)
    return output


def best_title_phrase(title: str) -> str:
    placeholder = clean_text(title)
    if not placeholder:
        return ""

    parts = re.split(
        r"\s*[|•·]\s*|\s+[–—]\s+|\s+-\s+|\s*:\s*",
        placeholder,
    )
    best = ""
    best_score = 0
    for part in parts:
        candidate = part.strip(" -_")
        if not candidate or len(candidate) > 100:
            continue
        words = normalize_match_text(candidate).split()
        meaningful = [
            word
            for word in words
            if len(word) >= 3 and word not in STOPWORDS and word not in TLD_TOKENS
        ]
        if not meaningful:
            continue
        if len(meaningful) > best_score:
            best = candidate
            best_score = len(meaningful)

    if not best and len(placeholder) <= 100:
        words = normalize_match_text(placeholder).split()
        if any(item not in STOPWORDS for item in words):
            best = placeholder

    return " ".join(best.split()[:10]).strip()


def path_segment(url: str) -> str:
    try:
        path = urlparse(url).path.strip("/")
    except ValueError:
        return ""
    if not path:
        return ""
    segment = path.split("/", 1)[0]
    segment = re.sub(r"\.(?:php|html?|aspx?)$", "", segment, flags=re.I)
    if len(segment) < 3:
        return ""
    if segment.lower() in {"index", "home", "beranda", "en", "id", "utama"}:
        return ""
    segment = re.sub(r"[^\w-]", "", segment, flags=re.UNICODE)
    return segment[:40]


# ---------------------------------------------------------------------------
# HTTP fetcher
# ---------------------------------------------------------------------------


class RateLimiter:
    def __init__(self, minimum: float, maximum: float) -> None:
        self.minimum = max(0.0, float(minimum))
        self.maximum = max(self.minimum, float(maximum))
        self._next_allowed = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        if self._next_allowed > now:
            time.sleep(self._next_allowed - now)
        delay = random.uniform(self.minimum, self.maximum)
        self._next_allowed = time.monotonic() + delay


@dataclass
class RawResponse:
    requested_url: str
    final_url: str = ""
    status: Optional[int] = None
    content: bytes = b""
    headers: Dict[str, str] = field(default_factory=dict)
    history: List[Tuple[int, str]] = field(default_factory=list)
    error: str = ""
    truncated: bool = False


class Fetcher:
    def __init__(
        self,
        timeout: float,
        verify: bool,
        delay_min: float,
        delay_max: float,
    ) -> None:
        self.timeout = float(timeout)
        self.verify = verify
        self.limiter = RateLimiter(delay_min, delay_max)
        self._sessions: Dict[str, requests.Session] = {}
        self.max_redirects = 8

    def _session(self, user_agent: str) -> requests.Session:
        session = self._sessions.get(user_agent)
        if session is not None:
            return session
        session = requests.Session()
        session.max_redirects = self.max_redirects
        session.headers.update(
            {
                "User-Agent": user_agent,
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;q=0.9,"
                    "*/*;q=0.8"
                ),
                "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
            }
        )
        self._sessions[user_agent] = session
        return session

    def get(
        self,
        url: str,
        user_agent: str,
        *,
        read_limit: int = PAGE_READ_LIMIT,
        allow_redirects: bool = True,
        accept: Optional[str] = None,
        retries: int = 0,
        request_timeout: Optional[float] = None,
    ) -> RawResponse:
        session = self._session(user_agent)
        last_error = ""
        effective_timeout = (
            float(request_timeout) if request_timeout else self.timeout
        )

        for attempt in range(retries + 1):
            self.limiter.wait()
            response: Optional[requests.Response] = None
            try:
                headers = {"Accept": accept} if accept else None
                response = session.get(
                    url,
                    headers=headers,
                    timeout=(min(10.0, effective_timeout), effective_timeout),
                    allow_redirects=allow_redirects,
                    stream=True,
                    verify=self.verify,
                )
                status = response.status_code
                content = bytearray()
                truncated = False
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if not chunk:
                        continue
                    content.extend(chunk)
                    if len(content) >= read_limit:
                        truncated = True
                        break
                body = bytes(content[:read_limit])
                final_url = response.url
                history = [
                    (item.status_code, item.url) for item in response.history
                ]
                response_headers = {
                    key.lower(): value for key, value in response.headers.items()
                }
                retry_after = response_headers.get("retry-after", "")
                response.close()

                raw = RawResponse(
                    requested_url=url,
                    final_url=final_url,
                    status=status,
                    content=body,
                    headers=response_headers,
                    history=history,
                    truncated=truncated,
                )

                should_retry = status in RETRY_STATUSES and attempt < retries
                if should_retry:
                    wait = 2.0 * (attempt + 1) + random.uniform(0.2, 1.2)
                    try:
                        if retry_after:
                            wait = max(wait, min(float(retry_after), 30.0))
                    except ValueError:
                        pass
                    LOGGER.warning(
                        "HTTP %s for %s; retry in %.1fs", status, url, wait
                    )
                    time.sleep(wait)
                    continue
                return raw

            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            except Exception as exc:  # defensive: malformed URL/encoding/etc.
                last_error = f"{type(exc).__name__}: {exc}"
            finally:
                if response is not None:
                    try:
                        response.close()
                    except Exception:
                        pass

            if attempt < retries:
                wait = 1.5 * (attempt + 1) + random.uniform(0.2, 1.0)
                LOGGER.warning("Request failed for %s; retry in %.1fs", url, wait)
                time.sleep(wait)

        return RawResponse(requested_url=url, error=last_error)


# ---------------------------------------------------------------------------
# HTML extraction
# ---------------------------------------------------------------------------


class PageHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []
        self.raw_links: List[str] = []
        self.refresh_links: List[str] = []
        self.meta_keywords: List[str] = []
        self.meta_description: List[str] = []
        self.base_href = ""
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(
        self, tag: str, attrs: List[Tuple[str, Optional[str]]]
    ) -> None:
        tag = tag.lower()
        if tag in _HTML_SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = True
            return

        attr_map: Dict[str, str] = {}
        for key, value in attrs:
            if key:
                attr_map[key.lower()] = value or ""

        if tag == "base" and not self.base_href:
            self.base_href = attr_map.get("href", "")
        elif tag == "meta":
            name = (
                attr_map.get("name", "") or attr_map.get("property", "")
            ).strip().lower()
            content = attr_map.get("content", "").strip()
            if name == "keywords" and content:
                self.meta_keywords.append(content)
            elif name == "description" and content:
                self.meta_description.append(content)
            if attr_map.get("http-equiv", "").lower() == "refresh":
                match = re.search(
                    r"url\s*=\s*['\"]?([^'\";]+)", content, flags=re.I
                )
                if match:
                    self.refresh_links.append(match.group(1).strip())
        elif tag in {"a", "area"}:
            href = attr_map.get("href", "").strip()
            if href and len(self.raw_links) < MAX_LINKS_PER_PAGE:
                self.raw_links.append(href)

    def handle_startendtag(
        self, tag: str, attrs: List[Tuple[str, Optional[str]]]
    ) -> None:
        self.handle_starttag(tag, attrs)
        lowered = tag.lower()
        if lowered in _HTML_SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif lowered == "title":
            self._in_title = False

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in _HTML_SKIP_TAGS:
            if self._skip_depth:
                self._skip_depth -= 1
            return
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.text_parts.append(data)


@dataclass
class Snapshot:
    requested_url: str
    final_url: str
    status: Optional[int] = None
    title: str = ""
    meta_keywords: str = ""
    meta_description: str = ""
    text: str = ""
    links: List[str] = field(default_factory=list)
    redirect_chain: List[Tuple[int, str]] = field(default_factory=list)
    content_type: str = ""
    error: str = ""

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES and not self.error


def decode_bytes(data: bytes, content_type: str) -> str:
    charset = ""
    match = re.search(r"charset\s*=\s*[\"']?([\w.-]+)", content_type, flags=re.I)
    if match:
        charset = match.group(1)
    candidates: List[str] = []
    if charset:
        candidates.append(charset)
    candidates.extend(["utf-8", "cp1252", "latin-1"])

    # Many Indonesian sites omit charset. Prefer UTF-8 over the ISO-8859-1
    # default that requests may infer for text/*.
    if not charset or charset.lower().replace("_", "-") in {
        "iso-8859-1",
        "latin-1",
    }:
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            pass

    for encoding in candidates:
        try:
            return data.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return data.decode("utf-8", errors="replace")


def parse_html(raw_html: str, base_url: str) -> Dict[str, object]:
    parser = PageHTMLParser()
    try:
        parser.feed(raw_html)
        parser.close()
    except Exception as exc:
        LOGGER.debug("HTML parse partial for %s: %s", base_url, exc)

    base = urljoin(base_url, parser.base_href) if parser.base_href else base_url
    links: List[str] = []
    seen_links: Set[str] = set()
    for raw_link in [*parser.raw_links, *parser.refresh_links]:
        absolute = urljoin(base, raw_link)
        normalized = canonicalize_url(absolute)
        if normalized and normalized not in seen_links:
            seen_links.add(normalized)
            links.append(normalized)

    title = clean_text("".join(parser.title_parts))[:MAX_TITLE_CHARS]
    text = clean_text(" ".join(parser.text_parts))[:MAX_TEXT_CHARS]
    return {
        "title": title,
        "text": text,
        "links": links,
        "meta_keywords": clean_text(" ; ".join(parser.meta_keywords)),
        "meta_description": clean_text(" ; ".join(parser.meta_description)),
    }


def fetch_page(
    fetcher: Fetcher,
    url: str,
    user_agent: str,
    *,
    retries: int = 0,
) -> Snapshot:
    raw = fetcher.get(
        url,
        user_agent,
        read_limit=PAGE_READ_LIMIT,
        retries=retries,
    )
    final_url = raw.final_url or url
    snapshot = Snapshot(
        requested_url=url,
        final_url=final_url,
        status=raw.status,
        content_type=raw.headers.get("content-type", ""),
        error=raw.error,
    )
    snapshot.redirect_chain = list(raw.history)
    if raw.status is not None and final_url:
        snapshot.redirect_chain.append((raw.status, final_url))

    if not raw.content or raw.status is None:
        return snapshot

    content_type = snapshot.content_type.lower()
    prefix = raw.content[:512].lstrip().lower()
    looks_like_html = (
        "html" in content_type
        or prefix.startswith(b"<!doctype")
        or prefix.startswith(b"<html")
    )

    decoded = decode_bytes(raw.content, snapshot.content_type)
    if looks_like_html:
        parsed = parse_html(decoded, final_url)
        snapshot.title = str(parsed["title"])
        snapshot.text = str(parsed["text"])
        snapshot.links = list(parsed["links"])  # type: ignore[arg-type]
        snapshot.meta_keywords = str(parsed["meta_keywords"])
        snapshot.meta_description = str(parsed["meta_description"])
    elif content_type.startswith("text/"):
        snapshot.text = clean_text(decoded)[:MAX_TEXT_CHARS]

    return snapshot


def text_similarity(left: str, right: str) -> float:
    left = normalize_match_text(left)[:12_000]
    right = normalize_match_text(right)[:12_000]
    if not left or not right:
        return 0.0
    if left == right:
        return 1.0
    matcher = difflib.SequenceMatcher(None, left, right)
    if matcher.quick_ratio() < 0.75:
        return matcher.quick_ratio()
    return matcher.ratio()


def compare_snapshots(
    desktop: Optional[Snapshot], bot: Optional[Snapshot]
) -> Tuple[bool, str]:
    if desktop is None or bot is None:
        return False, ""
    if desktop.status is None or bot.status is None:
        return False, ""

    desktop_active = desktop.status in ACTIVE_STATUSES
    bot_active = bot.status in ACTIVE_STATUSES
    if desktop_active != bot_active:
        return True, f"status differential {desktop.status}/{bot.status}"
    if not desktop_active:
        return False, ""

    desktop_url = canonicalize_url(desktop.final_url)
    bot_url = canonicalize_url(bot.final_url)
    if desktop_url and bot_url and desktop_url != bot_url:
        return True, "different redirect target"

    desktop_type = desktop.content_type.split(";", 1)[0].strip().lower()
    bot_type = bot.content_type.split(";", 1)[0].strip().lower()
    if desktop_type and bot_type and desktop_type != bot_type:
        return True, "different content-type"

    desktop_title = normalize_match_text(desktop.title)
    bot_title = normalize_match_text(bot.title)
    if desktop_title and bot_title and desktop_title != bot_title:
        title_ratio = difflib.SequenceMatcher(
            None, desktop_title, bot_title
        ).ratio()
        if title_ratio < 0.75:
            return True, "different title"

    desktop_text = normalize_match_text(desktop.text)
    bot_text = normalize_match_text(bot.text)
    if desktop_text and bot_text:
        if min(len(desktop_text), len(bot_text)) >= 250:
            ratio = text_similarity(desktop_text, bot_text)
            if ratio < 0.72:
                return True, f"different body similarity {ratio:.2f}"
        elif max(len(desktop_text), len(bot_text)) >= 1_000:
            if min(len(desktop_text), len(bot_text)) < 200:
                return True, "body length differential"
    elif max(len(desktop_text), len(bot_text)) >= 1_000:
        return True, "one UA received no body"

    return False, ""


# ---------------------------------------------------------------------------
# Keyword matching / dork generation
# ---------------------------------------------------------------------------


class KeywordMatcher:
    def __init__(self, terms: Sequence[str]) -> None:
        self.phrases: List[str] = []
        self.tokens: List[str] = []
        for term in terms:
            normalized = normalize_match_text(term)
            if not normalized:
                continue
            if " " in normalized:
                if normalized not in self.phrases:
                    self.phrases.append(normalized)
            elif len(normalized) >= 3 and normalized not in self.tokens:
                self.tokens.append(normalized)
        self._token_re: Optional[re.Pattern[str]] = None
        if self.tokens:
            self._token_re = re.compile(
                r"\b(?:" + "|".join(re.escape(item) for item in self.tokens) + r")\b",
                flags=re.UNICODE,
            )

    @property
    def active(self) -> bool:
        return bool(self.phrases or self.tokens)

    def score(self, title: str, text: str) -> int:
        if not self.active:
            return 1
        haystack = normalize_match_text(f"{title} {text}")
        if not haystack:
            return 0
        matches: Set[str] = set()
        for phrase in self.phrases:
            if phrase in haystack:
                matches.add(phrase)
        if self._token_re is not None:
            matches.update(self._token_re.findall(haystack))
        return len(matches)


def derive_seed_terms(snapshot: Optional[Snapshot], host: str) -> List[str]:
    terms: List[str] = []
    seen: Set[str] = set()

    def add(value: str) -> None:
        normalized = normalize_match_text(value)
        if not normalized:
            return
        words = normalized.split()
        if len(words) > 10:
            normalized = " ".join(words[:10])
        if len(words) == 1:
            if len(normalized) < 4 or normalized in STOPWORDS:
                return
            if normalized in TLD_TOKENS:
                return
        if normalized in seen:
            return
        seen.add(normalized)
        terms.append(normalized)

    if snapshot is not None:
        phrase = best_title_phrase(snapshot.title)
        if phrase:
            add(phrase)

        for keyword_field in (snapshot.meta_keywords,):
            for part in re.split(r"[,;|]", keyword_field):
                candidate = part.strip()
                if not candidate:
                    continue
                words = normalize_match_text(candidate).split()
                if 2 <= len(words) <= 6:
                    add(candidate)

        combined = " ".join(
            [
                snapshot.title,
                snapshot.meta_keywords,
                snapshot.meta_description,
            ]
        )
        for token in extract_tokens(combined, limit=6):
            add(token)

        if len(terms) < 3 and snapshot.text:
            for token in extract_tokens(snapshot.text[:4_000], limit=4):
                add(token)

    for label in re.split(r"[.\-]+", host):
        if label and label not in TLD_TOKENS:
            add(label)

    return terms[:12]


def default_dork_scopes(root: str) -> List[str]:
    if root.endswith(".go.id") or root.endswith(".ac.id"):
        return [".go.id", ".ac.id"]
    if root.endswith(".id"):
        return [".go.id", ".ac.id"]
    return [root]


def build_dork_queries(
    seed_infos: Sequence["SeedInfo"],
    explicit_terms: Sequence[str],
    extra_sites: Sequence[str],
    max_per_seed: int = 6,
) -> List[str]:
    queries: List[str] = []
    seen: Set[str] = set()

    for info in seed_infos:
        root = info.root
        scopes = list(extra_sites) if extra_sites else default_dork_scopes(root)
        scopes = [item for item in scopes if item][:3]

        phrase = ""
        if info.primary is not None:
            phrase = clean_text(best_title_phrase(info.primary.title))
            phrase = phrase.replace('"', " ").strip()

        explicit_tokens = [
            term for term in explicit_terms if " " not in term
        ]
        token_pool: List[str] = list(explicit_tokens)
        for term in [*explicit_terms, *info.terms]:
            if " " not in term and term not in token_pool:
                token_pool.append(term)

        explicit_phrases = [term for term in explicit_terms if " " in term]
        segment = path_segment(info.url)
        per_scope: List[List[str]] = []

        for scope in scopes:
            site = f"site:{scope}" if scope else ""
            exclude = (
                f"-site:{root}"
                if scope and scope != root and not scope.startswith("www.")
                else ""
            )
            local: List[str] = []

            if phrase:
                local.append(" ".join(part for part in [site, f'"{phrase}"', exclude] if part))
            if explicit_phrases:
                if explicit_phrases[0] != phrase:
                    local.append(
                        " ".join(
                            part
                            for part in [
                                site,
                                f'"{explicit_phrases[0]}"',
                                exclude,
                            ]
                            if part
                        )
                    )
            elif explicit_tokens:
                local.append(
                    " ".join(
                        part for part in [site, explicit_tokens[0], exclude] if part
                    )
                )
            if segment:
                local.append(
                    " ".join(
                        part for part in [site, f"inurl:{segment}", exclude] if part
                    )
                )
            if len(token_pool) >= 2:
                local.append(
                    " ".join(
                        part
                        for part in [site, token_pool[0], token_pool[1], exclude]
                        if part
                    )
                )
            elif token_pool:
                local.append(
                    " ".join(part for part in [site, token_pool[0], exclude] if part)
                )

            per_scope.append(local)

        local_limit = 4 if len(per_scope) == 1 else 3
        ordered: List[str] = []
        for index in range(local_limit):
            for local in per_scope:
                if index < len(local) and local[index] not in ordered:
                    ordered.append(local[index])

        if scopes and scopes[0] == root:
            general_term = explicit_phrases[0] if explicit_phrases else phrase
            if general_term:
                general = f'"{general_term}" -site:{root}'
                if general not in ordered:
                    ordered.append(general)

        for query in ordered[:max_per_seed]:
            normalized = clean_text(query)
            if normalized and normalized not in seen:
                seen.add(normalized)
                queries.append(normalized)

    return queries


# ---------------------------------------------------------------------------
# Candidate pool / validation
# ---------------------------------------------------------------------------


@dataclass
class Candidate:
    url: str
    domain: str
    methods: Set[str] = field(default_factory=set)
    priority: int = 2
    order: int = 0


class CandidatePool:
    def __init__(
        self,
        seed_hosts: Set[str],
        max_candidates: int,
        ignore_common: bool = True,
    ) -> None:
        self.seed_hosts = seed_hosts
        self.max_candidates = max_candidates
        self.ignore_common = ignore_common
        self._items: Dict[str, Candidate] = {}
        self._order = 0
        self._overflow_logged = False

    def add(self, url: str, method: str, priority: int = 2) -> bool:
        normalized = canonicalize_url(url)
        if not normalized:
            return False
        host = host_from_url(normalized)
        if not host or host in self.seed_hosts:
            return False
        if self.ignore_common and is_ignored_host(host):
            return False

        existing = self._items.get(normalized)
        if existing is not None:
            existing.methods.add(method)
            existing.priority = min(existing.priority, priority)
            return False

        if len(self._items) >= self.max_candidates:
            if not self._overflow_logged:
                LOGGER.warning(
                    "Candidate limit reached (%s); further candidates skipped",
                    self.max_candidates,
                )
                self._overflow_logged = True
            return False

        self._items[normalized] = Candidate(
            url=normalized,
            domain=host,
            methods={method},
            priority=priority,
            order=self._order,
        )
        self._order += 1
        return True

    def items(self) -> List[Candidate]:
        return sorted(
            self._items.values(),
            key=lambda item: (item.priority, item.order),
        )

    def __len__(self) -> int:
        return len(self._items)


@dataclass
class SeedInfo:
    url: str
    host: str
    root: str
    desktop: Optional[Snapshot] = None
    bot: Optional[Snapshot] = None
    primary: Optional[Snapshot] = None
    terms: List[str] = field(default_factory=list)
    cloaked: bool = False
    cloak_reason: str = ""


@dataclass
class Result:
    domain: str
    url: str
    methods: Set[str]
    status: int
    title: str
    cloaked: bool


def analyze_seed(
    seed_url: str,
    fetcher: Fetcher,
    pool: CandidatePool,
    cloak_check: str,
) -> SeedInfo:
    host = host_from_url(seed_url)
    root = registrable_domain(host)
    info = SeedInfo(url=seed_url, host=host, root=root)

    desktop = fetch_page(fetcher, seed_url, DESKTOP_UA, retries=1)
    info.desktop = desktop

    if cloak_check != "none":
        info.bot = fetch_page(fetcher, seed_url, GOOGLEBOT_UA, retries=0)
        info.cloaked, info.cloak_reason = compare_snapshots(desktop, info.bot)

    if desktop.is_active:
        info.primary = desktop
    elif info.bot is not None and info.bot.is_active:
        info.primary = info.bot
    else:
        info.primary = None

    info.terms = derive_seed_terms(info.primary, host)

    LOGGER.info(
        "Seed %s -> HTTP %s (bot: %s)%s",
        seed_url,
        desktop.status if desktop.status is not None else "-",
        info.bot.status if info.bot and info.bot.status is not None else "-",
        " CLOAKED" if info.cloaked else "",
    )
    if not (desktop.is_active or (info.bot and info.bot.is_active)):
        detail = desktop.error or (info.bot.error if info.bot else "")
        LOGGER.warning("Seed not active: %s %s", seed_url, detail)
    if info.cloaked:
        LOGGER.warning(
            "Cloaking signal on seed %s: %s", seed_url, info.cloak_reason
        )

    for snapshot in (desktop, info.bot):
        if snapshot is None:
            continue
        for link in snapshot.links:
            pool.add(link, "seed_outbound", priority=0)
        for _status, redirect_url in snapshot.redirect_chain:
            if redirect_url and host_from_url(redirect_url) != host:
                pool.add(redirect_url, "seed_redirect", priority=0)

    return info


def build_target_terms(
    seed_infos: Sequence[SeedInfo], explicit_terms: Sequence[str]
) -> List[str]:
    if explicit_terms:
        return normalize_terms(explicit_terms)

    combined: List[str] = []
    seen: Set[str] = set()
    for info in seed_infos:
        for term in info.terms:
            if term not in seen:
                seen.add(term)
                combined.append(term)
    return combined[:40]


def run_ddg_queries(
    queries: Sequence[str],
    pool: CandidatePool,
    timeout: float,
    max_results: int,
    delay_min: float,
    delay_max: float,
) -> int:
    if not queries:
        return 0
    if DDGS is None:
        LOGGER.warning(
            "ddgs/duckduckgo_search not installed; DDG expansion skipped"
        )
        return 0

    limiter = RateLimiter(delay_min, delay_max)
    added = 0
    client = None
    try:
        try:
            client = DDGS(timeout=max(10, int(timeout)))
        except TypeError:
            client = DDGS()

        for query in queries:
            limiter.wait()
            LOGGER.info("DDG query: %s", query)
            results = []
            for attempt in range(2):
                try:
                    results = client.text(
                        query,
                        region="wt-wt",
                        safesearch="off",
                        max_results=max_results,
                    )
                    break
                except Exception as exc:
                    if attempt == 0:
                        LOGGER.warning(
                            "DDG query failed (%s); retrying once", exc
                        )
                        time.sleep(random.uniform(4.0, 8.0))
                    else:
                        LOGGER.warning("DDG query skipped: %s", exc)
                        results = []

            if not isinstance(results, list):
                continue
            for item in results:
                if not isinstance(item, dict):
                    continue
                href = str(item.get("href") or item.get("url") or "")
                if href and pool.add(
                    sanitize_url_for_search(href), "ddg", priority=1
                ):
                    added += 1
    except Exception as exc:
        LOGGER.warning("DDG expansion failed: %s", exc)
        return added
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass
    return added


def ct_lookup(
    root: str,
    fetcher: Fetcher,
    max_results: int,
    timeout: float,
) -> List[str]:
    params = urlencode(
        {"q": f"%.{root}", "output": "json", "exclude": "expired"}
    )
    url = f"https://crt.sh/?{params}"
    raw = fetcher.get(
        url,
        DESKTOP_UA,
        read_limit=CT_READ_LIMIT,
        accept="application/json",
        retries=2,
        request_timeout=timeout,
    )
    if raw.error:
        LOGGER.warning("crt.sh request failed for %s: %s", root, raw.error)
        return []
    if raw.status != 200:
        LOGGER.warning("crt.sh HTTP %s for %s", raw.status, root)
        return []
    if raw.truncated:
        LOGGER.warning("crt.sh response truncated for %s", root)

    try:
        payload = json.loads(raw.content.decode("utf-8", errors="replace"))
    except Exception as exc:
        LOGGER.warning("crt.sh JSON parse failed for %s: %s", root, exc)
        return []

    if isinstance(payload, dict):
        payload = payload.get("data") or payload.get("certificates") or []
    if not isinstance(payload, list):
        return []

    names: List[str] = []
    seen: Set[str] = set()
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        values: List[str] = []
        for key in ("name_value", "common_name"):
            value = entry.get(key)
            if isinstance(value, str):
                values.extend(value.splitlines())
            elif isinstance(value, list):
                values.extend(str(item) for item in value)
        for value in values:
            name = value.strip().lower().rstrip(".")
            if name.startswith("*."):
                name = name[2:]
            name = name.lstrip(".")
            normalized = normalize_host(name)
            if not normalized:
                continue
            if normalized != root and not normalized.endswith("." + root):
                continue
            if normalized in seen:
                continue
            seen.add(normalized)
            names.append(normalized)
            if len(names) >= max_results:
                return names
    return names


def run_ct(
    seed_infos: Sequence[SeedInfo],
    pool: CandidatePool,
    fetcher: Fetcher,
    max_results: int,
    timeout: float,
) -> int:
    roots: List[str] = []
    seen_roots: Set[str] = set()
    for info in seed_infos:
        if info.root and info.root not in seen_roots:
            seen_roots.add(info.root)
            roots.append(info.root)

    added = 0
    for root in roots:
        LOGGER.info("CT lookup: %s", root)
        try:
            names = ct_lookup(root, fetcher, max_results, timeout)
        except Exception as exc:
            LOGGER.warning("CT lookup failed for %s: %s", root, exc)
            continue
        LOGGER.info("CT %s -> %d unique name(s)", root, len(names))
        for name in names:
            if pool.add(f"https://{name}/", "ct", priority=2):
                added += 1
    return added


def validate_candidates(
    pool: CandidatePool,
    fetcher: Fetcher,
    matcher: KeywordMatcher,
    seed_infos: Sequence[SeedInfo],
    seed_hosts: Set[str],
    *,
    max_urls: int,
    dedupe_by: str,
    cloak_check: str,
    include_seeds: bool,
) -> Dict[str, Result]:
    results: Dict[str, Result] = {}

    if include_seeds:
        for info in seed_infos:
            if info.primary is None or not info.primary.is_active:
                continue
            key = info.host if dedupe_by == "domain" else info.url
            results[key] = Result(
                domain=info.host,
                url=info.url,
                methods={"seed"},
                status=int(info.primary.status),  # type: ignore[arg-type]
                title=info.primary.title,
                cloaked=info.cloaked,
            )

    attempted = 0
    candidates = pool.items()
    LOGGER.info("Validating %d candidate URL(s)", len(candidates))

    for candidate in candidates:
        if max_urls and attempted >= max_urls:
            LOGGER.warning("Validation limit reached (%d); stopping", max_urls)
            break

        pre_key = (
            candidate.domain if dedupe_by == "domain" else candidate.url
        )
        existing = results.get(pre_key)
        if existing is not None:
            existing.methods.update(candidate.methods)
            continue

        attempted += 1
        limit_text = str(max_urls) if max_urls else "inf"
        LOGGER.info("[%d/%s] %s", attempted, limit_text, candidate.url)

        snapshot = fetch_page(fetcher, candidate.url, DESKTOP_UA, retries=1)
        if not snapshot.is_active:
            detail = snapshot.error or f"HTTP {snapshot.status}"
            LOGGER.info("  skip: %s", detail[:160])
            continue

        final_url = canonicalize_url(snapshot.final_url or candidate.url)
        if not final_url:
            LOGGER.info("  skip: final URL invalid")
            continue
        domain = host_from_url(final_url)
        if not domain or domain in seed_hosts:
            LOGGER.info("  skip: seed/private final host")
            continue

        score = matcher.score(snapshot.title, snapshot.text)
        if matcher.active and score <= 0:
            LOGGER.info(
                "  skip: keyword mismatch (title=%r)",
                clean_text(snapshot.title)[:90],
            )
            continue

        cloaked = False
        cloak_reason = ""
        if cloak_check == "all":
            bot_snapshot = fetch_page(
                fetcher, candidate.url, GOOGLEBOT_UA, retries=0
            )
            cloaked, cloak_reason = compare_snapshots(snapshot, bot_snapshot)
            if cloaked:
                LOGGER.warning(
                    "  cloaking signal on %s: %s", final_url, cloak_reason
                )

        key = domain if dedupe_by == "domain" else final_url
        existing = results.get(key)
        if existing is not None:
            existing.methods.update(candidate.methods)
            existing.cloaked = existing.cloaked or cloaked
            LOGGER.info("  merge: %s", key)
            continue

        results[key] = Result(
            domain=domain,
            url=final_url,
            methods=set(candidate.methods),
            status=int(snapshot.status),  # type: ignore[arg-type]
            title=snapshot.title,
            cloaked=cloaked,
        )
        LOGGER.info(
            "  keep: %s HTTP %s%s",
            domain,
            snapshot.status,
            " CLOAKED" if cloaked else "",
        )

    return results


# ---------------------------------------------------------------------------
# CSV output
# ---------------------------------------------------------------------------


def csv_safe(value: object) -> str:
    text = "" if value is None else str(value)
    text = _CONTROL_RE.sub(" ", text)
    text = text.replace("\r", " ").replace("\n", " ").strip()
    if text and text[0] in {"=", "+", "-", "@", "\t"}:
        text = "'" + text
    return text


def write_results(results: Dict[str, Result], output_path: str) -> None:
    rows = []
    for result in results.values():
        rows.append(
            {
                "domain": csv_safe(result.domain),
                "url": csv_safe(result.url),
                "source_method": ";".join(sorted(result.methods)),
                "http_status": result.status,
                "page_title": csv_safe(result.title)[:300],
                "is_cloaked": "true" if result.cloaked else "false",
            }
        )
    rows.sort(key=lambda row: (row["domain"], row["url"]))

    directory = os.path.dirname(os.path.abspath(output_path)) or "."
    os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(
        prefix=".domain_finder_", suffix=".csv.tmp", dir=directory
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "domain",
                    "url",
                    "source_method",
                    "http_status",
                    "page_title",
                    "is_cloaked",
                ],
            )
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, output_path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Input / CLI
# ---------------------------------------------------------------------------


def load_seeds(path: str) -> List[str]:
    seeds: List[str] = []
    seen_hosts: Set[str] = set()
    with open(path, "r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, start=1):
            value = line.split("#", 1)[0].strip()
            if not value:
                continue
            normalized = normalize_seed(value)
            if not normalized:
                LOGGER.warning("Invalid seed at line %d: %r", line_number, value)
                continue
            host = host_from_url(normalized)
            if host in seen_hosts:
                continue
            seen_hosts.add(host)
            seeds.append(normalized)
    return seeds


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Cari domain/URL terkait dari seeds.txt via crt.sh, DuckDuckGo, "
            "outbound link, redirect, dan UA cloaking check."
        )
    )
    parser.add_argument("--seeds", default="seeds.txt", help="File daftar seed (default: seeds.txt)")
    parser.add_argument(
        "--output",
        default="discovered_domains.csv",
        help="CSV output (default: discovered_domains.csv)",
    )
    parser.add_argument(
        "--keyword",
        action="append",
        default=[],
        help="Keyword target; bisa diulang. Jika kosong, diturunkan dari title/meta seed.",
    )
    parser.add_argument("--timeout", type=float, default=15.0, help="Timeout request halaman detik")
    parser.add_argument(
        "--ct-timeout",
        type=float,
        default=60.0,
        help="Timeout request crt.sh detik (default: 60)",
    )
    parser.add_argument("--delay-min", type=float, default=1.0, help="Delay acak minimum detik")
    parser.add_argument("--delay-max", type=float, default=3.0, help="Delay acak maksimum detik")
    parser.add_argument(
        "--max-urls",
        type=int,
        default=300,
        help="Maksimum kandidat yang divalidasi; 0 = tanpa batas",
    )
    parser.add_argument(
        "--max-candidates",
        type=int,
        default=3000,
        help="Maksimum kandidat yang disimpan sebelum validasi",
    )
    parser.add_argument(
        "--max-ct-results",
        type=int,
        default=500,
        help="Maksimum nama unik dari crt.sh per root domain",
    )
    parser.add_argument(
        "--max-dork-queries",
        type=int,
        default=16,
        help="Maksimum query DDG total",
    )
    parser.add_argument(
        "--max-search-results",
        type=int,
        default=10,
        help="Maksimum hasil per query DDG",
    )
    parser.add_argument(
        "--cloak-check",
        choices=("all", "seeds", "none"),
        default="all",
        help="UA comparison: semua URL tervalidasi, hanya seed, atau tidak",
    )
    parser.add_argument(
        "--dedupe-by",
        choices=("domain", "url"),
        default="domain",
        help="Dedupe output per domain (default) atau per URL",
    )
    parser.add_argument(
        "--dork-site",
        action="append",
        default=[],
        help="Override site: scope DDG (mis. .go.id); bisa diulang",
    )
    parser.add_argument(
        "--include-seeds",
        action="store_true",
        help="Sertakan seed yang aktif dalam CSV (source_method=seed)",
    )
    parser.add_argument(
        "--include-ignored",
        action="store_true",
        help="Jangan buang host sosial/analytics/CDN umum",
    )
    parser.add_argument("--skip-ct", action="store_true", help="Lewati crt.sh")
    parser.add_argument("--skip-ddg", action="store_true", help="Lewati DuckDuckGo")
    parser.add_argument("--insecure", action="store_true", help="Matikan verifikasi TLS")
    parser.add_argument("--verbose", action="store_true", help="Log debug")

    args = parser.parse_args(argv)
    if args.timeout <= 0:
        parser.error("--timeout harus > 0")
    if args.ct_timeout <= 0:
        parser.error("--ct-timeout harus > 0")
    if args.delay_min < 0 or args.delay_max < 0:
        parser.error("--delay-min/--delay-max tidak boleh negatif")
    if args.delay_max < args.delay_min:
        parser.error("--delay-max harus >= --delay-min")
    if args.max_urls < 0:
        parser.error("--max-urls tidak boleh negatif")
    if args.max_candidates < 1:
        parser.error("--max-candidates harus >= 1")
    if args.max_ct_results < 1:
        parser.error("--max-ct-results harus >= 1")
    if args.max_dork_queries < 0:
        parser.error("--max-dork-queries tidak boleh negatif")
    if args.max_search_results < 1:
        parser.error("--max-search-results harus >= 1")
    return args


def setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )


def run(args: argparse.Namespace) -> int:
    try:
        seeds = load_seeds(args.seeds)
    except FileNotFoundError:
        LOGGER.error("Seed file tidak ditemukan: %s", args.seeds)
        return 2
    except OSError as exc:
        LOGGER.error("Gagal membaca seed file: %s", exc)
        return 2

    if not seeds:
        LOGGER.error("Tidak ada seed valid di %s", args.seeds)
        return 2

    if args.insecure:
        try:
            import urllib3

            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        except Exception:
            pass

    LOGGER.info("Seeds: %d", len(seeds))
    seed_hosts = {host_from_url(url) for url in seeds}
    fetcher = Fetcher(
        timeout=args.timeout,
        verify=not args.insecure,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
    )
    pool = CandidatePool(
        seed_hosts=seed_hosts,
        max_candidates=args.max_candidates,
        ignore_common=not args.include_ignored,
    )

    seed_infos: List[SeedInfo] = []
    for seed_url in seeds:
        try:
            info = analyze_seed(seed_url, fetcher, pool, args.cloak_check)
        except Exception as exc:
            LOGGER.warning("Seed analysis failed for %s: %s", seed_url, exc)
            host = host_from_url(seed_url)
            info = SeedInfo(
                url=seed_url,
                host=host,
                root=registrable_domain(host),
            )
            info.terms = derive_seed_terms(None, host)
        seed_infos.append(info)

    explicit_terms = normalize_terms(args.keyword)
    target_terms = build_target_terms(seed_infos, explicit_terms)
    matcher = KeywordMatcher(target_terms)
    if matcher.active:
        preview = ", ".join(target_terms[:12])
        if len(target_terms) > 12:
            preview += ", ..."
        LOGGER.info("Target keywords: %s", preview)
    else:
        LOGGER.warning(
            "Tidak ada keyword target; semua halaman aktif akan diterima"
        )

    if not args.skip_ddg and args.max_dork_queries:
        queries = build_dork_queries(
            seed_infos,
            explicit_terms,
            args.dork_site,
            max_per_seed=6,
        )
        if len(queries) > args.max_dork_queries:
            LOGGER.info(
                "Dork query dipotong dari %d ke %d",
                len(queries),
                args.max_dork_queries,
            )
            queries = queries[: args.max_dork_queries]
        LOGGER.info("Dork queries: %d", len(queries))
        ddg_added = run_ddg_queries(
            queries,
            pool,
            timeout=args.timeout,
            max_results=args.max_search_results,
            delay_min=args.delay_min,
            delay_max=args.delay_max,
        )
        LOGGER.info("DDG new candidate(s): %d", ddg_added)
    elif args.skip_ddg:
        LOGGER.info("DDG expansion skipped")

    if not args.skip_ct:
        ct_added = run_ct(
            seed_infos,
            pool,
            fetcher,
            max_results=args.max_ct_results,
            timeout=args.ct_timeout,
        )
        LOGGER.info("CT new candidate(s): %d", ct_added)
    else:
        LOGGER.info("crt.sh expansion skipped")

    LOGGER.info("Candidate pool: %d URL(s)", len(pool))
    results = validate_candidates(
        pool,
        fetcher,
        matcher,
        seed_infos,
        seed_hosts,
        max_urls=args.max_urls,
        dedupe_by=args.dedupe_by,
        cloak_check=args.cloak_check,
        include_seeds=args.include_seeds,
    )

    try:
        write_results(results, args.output)
    except OSError as exc:
        LOGGER.error("Gagal menulis output %s: %s", args.output, exc)
        return 1

    cloaked_count = sum(1 for item in results.values() if item.cloaked)
    LOGGER.info(
        "Selesai: %d domain/URL unik, %d cloaked -> %s",
        len(results),
        cloaked_count,
        args.output,
    )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    setup_logging(args.verbose)
    try:
        return run(args)
    except KeyboardInterrupt:
        LOGGER.warning("Dibatalkan pengguna")
        return 130
    except Exception:
        LOGGER.exception("Fatal error")
        return 1


if __name__ == "__main__":
    sys.exit(main())
