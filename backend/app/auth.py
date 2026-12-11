"""Simple instructor authentication: bearer tokens configured in CODEPLAG_API_TOKENS."""

from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer = HTTPBearer(auto_error=False)


def require_instructor(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    """Returns a short instructor id (hash prefix of the token)."""
    settings = request.app.state.settings
    if settings.dev_no_auth:
        return "dev"
    token = creds.credentials if creds else ""
    if token and any(hmac.compare_digest(token, t) for t in settings.api_tokens):
        return hashlib.sha256(token.encode()).hexdigest()[:8]
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or invalid token",
                        headers={"WWW-Authenticate": "Bearer"})


# Links to the static HTML report are opened in a new browser tab, which cannot send an Authorization
# header. Instead of putting the instructor's token in the URL (where it would end up in proxy logs and
# browser history), the API hands out a short-lived link signed for one analysis.
REPORT_LINK_TTL_S = 3600


def _link_key(settings) -> bytes:
    material = "\0".join(sorted(settings.api_tokens)) or "dev-no-auth"
    return hashlib.sha256(b"codeplag-report-link\0" + material.encode()).digest()


def sign_report_link(settings, analysis_id: str, now: float | None = None) -> str:
    expires = int((now or time.time()) + REPORT_LINK_TTL_S)
    sig = hmac.new(_link_key(settings), f"{analysis_id}:{expires}".encode(), hashlib.sha256).hexdigest()[:32]
    return f"{expires}.{sig}"


def verify_report_link(settings, analysis_id: str, signed: str, now: float | None = None) -> bool:
    expires_s, _, sig = signed.partition(".")
    if not expires_s.isdigit() or int(expires_s) < (now or time.time()):
        return False
    good = hmac.new(_link_key(settings), f"{analysis_id}:{expires_s}".encode(), hashlib.sha256).hexdigest()[:32]
    return hmac.compare_digest(sig, good)
