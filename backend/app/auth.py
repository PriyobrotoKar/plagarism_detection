"""Simple instructor authentication: bearer tokens configured in CODEPLAG_API_TOKENS."""

from __future__ import annotations

import hashlib
import hmac

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer = HTTPBearer(auto_error=False)


def require_instructor(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    """Returns a short instructor id (hash prefix of the token)."""
    settings = request.app.state.settings
    if settings.dev_no_auth:
        return "dev"
    token = creds.credentials if creds else request.query_params.get("token", "")
    if token and any(hmac.compare_digest(token, t) for t in settings.api_tokens):
        return hashlib.sha256(token.encode()).hexdigest()[:8]
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing or invalid token",
                        headers={"WWW-Authenticate": "Bearer"})
