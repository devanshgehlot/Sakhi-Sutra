"""Small server-side client for a deployed Lyzr Recovery Agent."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import settings


class LyzrClientError(RuntimeError):
    pass


def recovery_agent_ready() -> bool:
    return bool(settings.lyzr_api_key and settings.lyzr_agent_id)


def call_recovery_agent(*, session_id: str, message: str) -> str:
    """Call Lyzr's inference endpoint without exposing credentials in errors."""
    if not recovery_agent_ready():
        raise LyzrClientError("LYZR_API_KEY and LYZR_AGENT_ID are not configured")
    base_url = settings.lyzr_api_base_url.rstrip("/")
    url = f"{base_url}/v3/inference/chat/"
    payload = json.dumps({
        "user_id": settings.lyzr_user_id,
        "agent_id": settings.lyzr_agent_id,
        "session_id": session_id,
        "message": message,
        "system_prompt_variables": {},
        "filter_variables": {},
    }).encode("utf-8")
    request = Request(url, data=payload, headers={
        "x-api-key": settings.lyzr_api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }, method="POST")
    try:
        with urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise LyzrClientError(f"Lyzr returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise LyzrClientError(f"Could not complete the Lyzr request: {type(exc).__name__}") from exc
    if not isinstance(result, dict) or not isinstance(result.get("response"), str):
        raise LyzrClientError("Lyzr response did not contain a text response")
    return result["response"]
