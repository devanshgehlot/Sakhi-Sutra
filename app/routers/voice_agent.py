"""Public, rate-limited session broker for the worker-facing Lyzr voice client.

The Lyzr API key stays on this server. The browser receives only the short-lived
LiveKit user token returned by Lyzr and an HMAC proof allowing it to end its room.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
from collections import defaultdict, deque
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import settings

router = APIRouter(prefix="/voice-agent", tags=["worker voice app"])

_WINDOW_SECONDS = 60
_MAX_STARTS_PER_WINDOW = 8
_start_times: dict[str, deque[float]] = defaultdict(deque)
_start_lock = threading.Lock()


class StartResponse(BaseModel):
    userToken: str
    roomName: str
    sessionId: str
    livekitUrl: str
    agentDispatched: bool
    endToken: str = Field(description="Short-lived proof for ending this session; do not log it.")


class EndRequest(BaseModel):
    roomName: str = Field(min_length=1, max_length=200)
    endToken: str = Field(min_length=20, max_length=200)


class SessionStartConsent(BaseModel):
    accepted: bool
    notice_version: Literal["worker-voice-privacy-v1"]


def _configuration() -> tuple[str, str, str]:
    if (not settings.lyzr_voice_api_key or not settings.lyzr_voice_agent_id
            or not settings.lyzr_voice_end_signing_secret):
        raise HTTPException(
            status_code=503,
            detail="Worker voice sessions are not fully configured on this service.",
        )
    return (
        settings.lyzr_voice_api_key,
        settings.lyzr_voice_agent_id,
        settings.lyzr_voice_api_base_url.rstrip("/"),
    )


def _provider_post(path: str, payload: dict, api_key: str, base_url: str) -> dict:
    request = UrlRequest(
        f"{base_url}/{path.lstrip('/')}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-api-key": api_key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=25) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        # Never echo provider response bodies; they may contain identifying data.
        raise HTTPException(502, detail="The voice provider could not complete the session request.") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise HTTPException(502, detail="The voice provider is temporarily unreachable.") from exc
    if not isinstance(data, dict):
        raise HTTPException(502, detail="The voice provider returned an invalid session response.")
    return data


def _allow_start(client_id: str) -> None:
    now = time.monotonic()
    with _start_lock:
        starts = _start_times[client_id]
        while starts and now - starts[0] >= _WINDOW_SECONDS:
            starts.popleft()
        if len(starts) >= _MAX_STARTS_PER_WINDOW:
            raise HTTPException(429, detail="Too many voice sessions started. Please wait a minute.")
        starts.append(now)


def _end_token(room_name: str, issued_at: int) -> str:
    secret = settings.lyzr_voice_end_signing_secret
    message = f"{issued_at}:{room_name}".encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return f"{issued_at}.{signature}"


def _valid_end_token(room_name: str, token: str) -> bool:
    try:
        issued_raw, signature = token.split(".", 1)
        issued_at = int(issued_raw)
    except (ValueError, TypeError):
        return False
    if abs(int(time.time()) - issued_at) > 60 * 60:
        return False
    expected = _end_token(room_name, issued_at).split(".", 1)[1]
    return hmac.compare_digest(signature, expected)


@router.post("/sessions/start", response_model=StartResponse)
def start_worker_voice_session(payload: SessionStartConsent, request: Request):
    """Start only after explicit agreement to the current worker voice notice."""
    if not payload.accepted:
        raise HTTPException(403, detail="Voice session consent is required before starting.")
    client_id = request.client.host if request.client else "unknown"
    _allow_start(client_id)
    api_key, agent_id, base_url = _configuration()
    provider = _provider_post(
        "/sessions/start",
        {"agentId": agent_id, "userIdentity": f"worker_{uuid4().hex}"},
        api_key,
        base_url,
    )
    required = ("userToken", "roomName", "sessionId", "livekitUrl")
    if any(not isinstance(provider.get(name), str) or not provider[name] for name in required):
        raise HTTPException(502, detail="The voice provider returned an incomplete session response.")
    issued_at = int(time.time())
    return {
        **{name: provider[name] for name in required},
        "agentDispatched": bool(provider.get("agentDispatched", False)),
        "endToken": _end_token(provider["roomName"], issued_at),
    }


@router.post("/sessions/end")
def end_worker_voice_session(payload: EndRequest):
    """End only a room for which the caller has the signed start response proof."""
    if not _valid_end_token(payload.roomName, payload.endToken):
        raise HTTPException(403, detail="This voice session cannot be ended with the supplied proof.")
    api_key, _, base_url = _configuration()
    _provider_post("/sessions/end", {"roomName": payload.roomName}, api_key, base_url)
    return {"ended": True}
