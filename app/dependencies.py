import secrets

from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import APIKeyHeader

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", scheme_name="SakhiApiKey", auto_error=False,
                              description="Service API key. Store as a Lyzr static secret; never ask the model to provide it.")


def require_api_key(request: Request, x_api_key: str | None = Depends(api_key_header),
                    x_sakhi_session: str | None = Header(default=None, alias="X-Sakhi-Session")):
    # The dashboard login is password protected and is the one browser route
    # allowed before a signed leader session exists.
    if request.url.path == "/api/auth/dashboard-leader" and request.method == "POST":
        return
    if x_api_key and secrets.compare_digest(x_api_key, settings.api_key):
        return
    from app.routers.voice_security import read_session_claims
    claims = read_session_claims(x_sakhi_session or "")
    if claims and claims.get("role") == "leader":
        return
    raise HTTPException(status_code=401, detail="A valid API key or signed leader session is required")


def require_identity(x_sakhi_session: str | None = Header(default=None, alias="X-Sakhi-Session"),
                     x_voice_session: str | None = Header(default=None, alias="X-Voice-Session")):
    from app.routers.voice_security import read_session_claims
    claims = read_session_claims(x_sakhi_session or x_voice_session or "")
    if not claims:
        raise HTTPException(401, detail="A valid role session is required")
    return claims


def require_vote_identity(x_sakhi_session: str | None = Header(default=None, alias="X-Sakhi-Session"),
                          x_voice_session: str | None = Header(default=None, alias="X-Voice-Session")):
    """Resolve a member vote from its member session when both sessions are sent.

    Dashboard requests may carry the leader session for API access as well as
    the verified member session for the vote. Prefer the explicitly supplied
    voice session, and never fall back to the leader if that member token is
    invalid or expired.
    """
    from app.routers.voice_security import read_session_claims
    token = x_voice_session if x_voice_session is not None else (x_sakhi_session or "")
    claims = read_session_claims(token)
    if not claims:
        raise HTTPException(401, detail="A valid voter session is required")
    return claims


def require_roles(*allowed: str):
    def dependency(claims: dict = Depends(require_identity)):
        if claims.get("role") not in allowed:
            raise HTTPException(403, detail="This role is not allowed to perform that action")
        return claims
    return dependency
