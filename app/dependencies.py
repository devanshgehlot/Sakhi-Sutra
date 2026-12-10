import secrets

from fastapi import Depends, Header, HTTPException
from fastapi.security import APIKeyHeader

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", scheme_name="SakhiApiKey", auto_error=False,
                              description="Service API key. Store as a Lyzr static secret; never ask the model to provide it.")


def require_api_key(x_api_key: str | None = Depends(api_key_header)):
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="A valid X-API-Key header is required")


def require_identity(x_sakhi_session: str | None = Header(default=None, alias="X-Sakhi-Session"),
                     x_voice_session: str | None = Header(default=None, alias="X-Voice-Session")):
    from app.routers.voice_security import read_session_claims
    claims = read_session_claims(x_sakhi_session or x_voice_session or "")
    if not claims:
        raise HTTPException(401, detail="A valid role session is required")
    return claims


def require_roles(*allowed: str):
    def dependency(claims: dict = Depends(require_identity)):
        if claims.get("role") not in allowed:
            raise HTTPException(403, detail="This role is not allowed to perform that action")
        return claims
    return dependency
