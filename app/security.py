"""Session, CSRF, rate limiting and response-header helpers.

No administrator credential is ever sent to the browser: the staff key is compared on the
server and only an HMAC-signed session cookie is stored. All state-changing requests must
carry an origin check plus a CSRF token bound to that session.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict

SESSION_COOKIE = "tpo_session"
CSRF_COOKIE = "tpo_csrf"
SESSION_TTL = 43200  # 12 hours


def admin_key() -> str:
    return os.environ.get("TPO_ADMIN_KEY", "")


def session_secret() -> str:
    return os.environ.get("TPO_SESSION_SECRET", "")


def admin_configured() -> bool:
    return bool(admin_key() and session_secret())


def secure_cookies() -> bool:
    return os.environ.get("TPO_SECURE_COOKIES", "false").strip().lower() == "true"


def site_url() -> str:
    return os.environ.get("TPO_SITE_URL", "").rstrip("/")


def issue_session() -> str:
    stamp = str(int(time.time()))
    nonce = secrets.token_hex(12)
    signature = hmac.new(session_secret().encode(), f"{stamp}.{nonce}".encode(), hashlib.sha256).hexdigest()
    return f"{stamp}.{nonce}.{signature}"


def session_valid(cookie: str) -> bool:
    if not admin_configured() or not cookie:
        return False
    try:
        stamp, nonce, signature = cookie.split(".")
        if abs(time.time() - int(stamp)) > SESSION_TTL:
            return False
        expected = hmac.new(session_secret().encode(), f"{stamp}.{nonce}".encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)
    except (ValueError, TypeError):
        return False


def request_authenticated(request) -> bool:
    return session_valid(request.cookies.get(SESSION_COOKIE, ""))


def check_password(candidate: str) -> bool:
    if not admin_configured() or not candidate:
        return False
    return secrets.compare_digest(candidate, admin_key())


def issue_csrf(session_cookie: str) -> str:
    """CSRF token derived from the session cookie, so it cannot be replayed across sessions."""
    seed = session_cookie or "anonymous"
    return hmac.new(session_secret().encode(), seed.encode(), hashlib.sha256).hexdigest()[:40]


def csrf_valid(request, submitted: str) -> bool:
    """Double-submit check: the token must be supplied with the request itself.

    The cookie is only a client-side convenience; validation never falls back to it, so a
    cross-site request that cannot read the page cannot forge a passing token.
    """
    if not admin_configured() or not submitted:
        return False
    expected = issue_csrf(request.cookies.get(SESSION_COOKIE, ""))
    return hmac.compare_digest(submitted, expected)


def origin_allowed(request) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True  # same-origin form posts and non-browser clients
    from urllib.parse import urlparse

    source = urlparse(origin)
    allowed = {(request.url.scheme, request.url.netloc)}
    configured = site_url()
    if configured:
        live = urlparse(configured)
        allowed.add((live.scheme, live.netloc))
    host = request.headers.get("host", "")
    if host:
        allowed.add((source.scheme, host))
    return (source.scheme, source.netloc) in allowed


_buckets: dict[str, list[float]] = defaultdict(list)
_last_sweep = 0.0


def rate_limit(bucket_key: str, limit: int = 7, window: int = 900) -> bool:
    """Sliding window limiter with periodic pruning so memory stays bounded."""
    global _last_sweep
    now = time.monotonic()
    if now - _last_sweep > 600:
        for key in list(_buckets):
            kept = [stamp for stamp in _buckets[key] if now - stamp < window]
            if kept:
                _buckets[key] = kept
            else:
                _buckets.pop(key, None)
        _last_sweep = now
    recent = [stamp for stamp in _buckets[bucket_key] if now - stamp < window]
    if len(recent) >= limit:
        _buckets[bucket_key] = recent
        return False
    recent.append(now)
    _buckets[bucket_key] = recent
    return True


def _trust_proxy() -> bool:
    return os.environ.get("TPO_TRUST_PROXY", "").strip().lower() in {"1", "true", "yes"}


def client_ip(request) -> str:
    """Client address used for rate limiting.

    X-Forwarded-For is only honoured when TPO_TRUST_PROXY is set, i.e. when the app runs behind a reverse
    proxy that overwrites the header. Trusting it unconditionally would let any client pick a fresh address
    per request and walk straight past the login and enquiry limits.
    """
    if _trust_proxy():
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            # The right-most entry is the one appended by our own proxy; earlier entries are client-supplied.
            return forwarded.split(",")[-1].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def reset_rate_limits() -> None:
    """Used by the test suite to keep cases independent."""
    _buckets.clear()


def env_limit(name: str, default: int) -> int:
    """Read a positive integer limit from the environment, falling back to the shipped default.

    Limits are configurable because a shared office or hotel network puts many legitimate guests
    behind one address: a deployment can widen a limit without touching code.
    """
    raw = os.environ.get(name, "").strip()
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def apply_security_headers(response) -> None:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), payment=(), camera=(self)"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        # blob: is required by the browser-only passport photo preview (URL.createObjectURL).
        "img-src 'self' blob: data: https://raw.githubusercontent.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "script-src 'self'; "
        "connect-src 'self'; "
        "form-action 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "object-src 'none'"
    )
    if secure_cookies():
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


def session_cookie_settings() -> dict:
    return {
        "key": SESSION_COOKIE, "max_age": SESSION_TTL, "httponly": True,
        "secure": secure_cookies(), "samesite": "strict", "path": "/",
    }


def csrf_cookie_settings() -> dict:
    return {
        "key": CSRF_COOKIE, "max_age": SESSION_TTL, "httponly": False,
        "secure": secure_cookies(), "samesite": "strict", "path": "/",
    }

