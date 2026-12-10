"""Shared HTTP client for Person 1's Sakhi Sutra backend (verified against docs/api-contract.md and the route code).

Used by phone-experience/, quality-check/ and exports/. Standard library only (no new dependency).

Auth model (as implemented by Person 1):
  * EVERY route except GET /health needs the service key header  X-API-Key.
  * Protected /voice/* routes also need X-Voice-Session (token returned by verify_member, 30 minutes); consent and verify_member do not.
  * Leader/dashboard routes need  X-Sakhi-Session  (token from POST /api/auth/leader, which itself only needs the service key).
The API key is read ONLY from the environment (SAKHI_API_KEY). It is never written to a file, a log or an error message.
This client is for server-side / scripted use. Never put the key in browser code.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from decimal import Decimal

DEFAULT_BASE_URL = "http://127.0.0.1:8000"


class SakhiError(Exception):
    pass


class ConfigError(SakhiError):
    pass


class NetworkError(SakhiError):
    """No HTTP response at all (server down, offline, timeout)."""


class ApiError(SakhiError):
    def __init__(self, status: int, detail: str):
        super().__init__(f"HTTP {status}: {detail}")
        self.status, self.detail = status, detail


class VerifyFailed(ApiError):
    """401 from /voice/verify (wrong PIN or unknown member). attempts_remaining is parsed from the detail if present."""
    def __init__(self, status, detail, attempts_remaining=None):
        super().__init__(status, detail)
        self.attempts_remaining = attempts_remaining


class PinLocked(ApiError):
    """423: the backend locked the member after three failed tries."""


class SessionRequired(ApiError):
    """401 on a route that needs a role session (missing, wrong or expired X-Voice-Session / X-Sakhi-Session) or a bad API key."""


class Forbidden(ApiError):
    pass


class NotFound(ApiError):
    pass


class Conflict(ApiError):
    pass


class Unprocessable(ApiError):
    pass


@dataclass(frozen=True)
class VoiceSession:
    token: str = field(repr=False)          # never shown in repr/logs
    member_id: str = ""
    role: str = ""


@dataclass(frozen=True)
class ConsentToken:
    token: str = field(repr=False)


def _detail(raw: bytes) -> str:
    try:
        d = json.loads(raw.decode("utf-8")).get("detail", "")
    except (ValueError, AttributeError):
        return raw.decode("utf-8", "replace")[:200]
    return d if isinstance(d, str) else json.dumps(d)[:300]


def _default_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise NetworkError(f"Cannot reach the backend at {url.split('?')[0]}: {e}") from None


class SakhiClient:
    def __init__(self, base_url: str, api_key: str, transport=None, timeout: float = 15.0):
        if not api_key:
            raise ConfigError("An API key is required (set SAKHI_API_KEY in your environment).")
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._transport = transport or _default_transport
        self.timeout = timeout

    @classmethod
    def from_env(cls, **kw) -> "SakhiClient":
        key = os.environ.get("SAKHI_API_KEY", "")
        if not key:
            raise ConfigError("SAKHI_API_KEY is not set. Put it in your shell environment (never in a file that is committed).")
        return cls(os.environ.get("SAKHI_API_BASE", DEFAULT_BASE_URL), key, **kw)

    def __repr__(self):
        return f"SakhiClient(base_url={self.base_url!r}, api_key=<hidden>)"

    # ------------------------------------------------------------------ core
    def _request(self, method, path, *, params=None, body=None, voice: VoiceSession | None = None, leader: str | None = None) -> dict:
        url = self.base_url + path + ("?" + urllib.parse.urlencode(params) if params else "")
        headers = {"X-API-Key": self._api_key, "Accept": "application/json"}
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode("utf-8"), "application/json"
        if voice is not None:
            headers["X-Voice-Session"] = voice.token
        if leader is not None:
            headers["X-Sakhi-Session"] = leader
        status, raw = self._transport(method, url, headers, data, self.timeout)
        if 200 <= status < 300:
            try:
                return json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError:
                raise ApiError(status, "backend returned a non-JSON body") from None
        detail = _detail(raw)
        if status == 423:
            raise PinLocked(status, detail)
        if path == "/voice/verify" and status == 401 and "api-key" not in detail.lower():   # a bad service key is a config fault, NOT a wrong PIN
            m = re.search(r"remaining:\s*(\d+)", detail)
            raise VerifyFailed(status, detail, int(m.group(1)) if m else None)
        cls = {401: SessionRequired, 403: Forbidden, 404: NotFound, 409: Conflict, 422: Unprocessable}.get(status, ApiError)
        raise cls(status, detail)

    # ------------------------------------------------------------------ public
    def health(self) -> dict:
        return self._request("GET", "/health")

    # ------------------------------------------------------------------ /voice  (exact routes from the contract)
    def voice_consent(self, accepted: bool, language: str = "en") -> tuple[ConsentToken | None, dict]:
        if not isinstance(accepted, bool):
            raise ValueError("accepted must be true or false")
        r = self._request("POST", "/voice/consent", body={"accepted": accepted, "language": language})
        token = ConsentToken(r["consent_token"]) if r.get("consent_token") else None
        return token, r

    def voice_verify(self, member_id: str, pin: str, consent: ConsentToken) -> tuple[VoiceSession, dict]:
        if not isinstance(consent, ConsentToken):
            raise ValueError("an explicit voice_consent result is required before PIN verification")
        r = self._request("POST", "/voice/verify", body={"member_id": str(member_id), "pin": str(pin),
                                                               "consent_token": consent.token})
        return VoiceSession(r["session_token"], r["member_id"], r["role"]), r

    def voice_message(self, session: VoiceSession, member_id: str, topic: str, language: str = "en") -> dict:
        return self._request("GET", "/voice/message", params={"member_id": member_id, "topic": topic, "language": language}, voice=session)

    def voice_log_hours(self, session, member_id, team_id, hours_hundredths: int, read_back_confirmed: bool, day: int | None = None) -> dict:
        """Take exact internal hundredths and send decimal hours to the voice API."""
        if isinstance(hours_hundredths, bool) or not isinstance(hours_hundredths, int):
            raise ValueError("hours must be an integer number of hundredths of an hour (450 = 4.5 hours)")
        decimal_hours = float(Decimal(hours_hundredths) / Decimal(100))
        body = {"member_id": member_id, "team_id": team_id, "hours": decimal_hours,
                "read_back_confirmed": bool(read_back_confirmed)}
        if day is not None:
            body["day"] = day
        return self._request("POST", "/voice/log-hours", body=body, voice=session)

    def voice_report_count(self, session, member_id, team_id, qty: int, read_back_confirmed: bool, day: int | None = None) -> dict:
        if isinstance(qty, bool) or not isinstance(qty, int):
            raise ValueError("qty must be a whole number")
        body = {"member_id": member_id, "team_id": team_id, "qty": qty, "read_back_confirmed": bool(read_back_confirmed)}
        if day is not None:
            body["day"] = day
        return self._request("POST", "/voice/report-count", body=body, voice=session)

    def voice_dispute(self, session, member_id, note: str | None = None) -> dict:
        return self._request("POST", "/voice/dispute", body={"member_id": member_id, **({"note": note} if note else {})}, voice=session)

    def voice_callback(self, session, member_id) -> dict:
        return self._request("POST", "/voice/callback", body={"member_id": member_id}, voice=session)

    # ------------------------------------------------------------------ /api  (leader session)
    def leader_login(self) -> str:
        return self._request("POST", "/api/auth/leader")["session_token"]

    def get_order(self, order_id, leader_token) -> dict:
        return self._request("GET", f"/api/orders/{order_id}", leader=leader_token)

    def get_statement(self, member_id, leader_token) -> dict:
        return self._request("GET", f"/api/members/{member_id}/statement", leader=leader_token)

    def get_today(self, order_id, leader_token, limit: int = 5) -> dict:
        return self._request("GET", f"/api/orders/{order_id}/today", params={"limit": limit}, leader=leader_token)

    def post_quality_check(self, leader_token, data: dict) -> dict:
        """POST /api/quality-checks. Body is the {"data": {...}} envelope. decided_by is set by the SERVER from the leader session."""
        return self._request("POST", "/api/quality-checks", body={"data": data}, leader=leader_token)

    def get_calls(self, leader_token) -> dict:
        return self._request("GET", "/api/calls", leader=leader_token)

    def get_report(self, order_id, leader_token, fmt: str = "xlsx") -> dict:
        """Download a report for a saved settlement; the route returns a binary file, not JSON."""
        if fmt not in {"xlsx", "pdf"}:
            raise ValueError("fmt must be xlsx or pdf")
        path = f"/api/orders/{order_id}/report"
        url = self.base_url + path + "?" + urllib.parse.urlencode({"format": fmt})
        headers = {"X-API-Key": self._api_key, "X-Sakhi-Session": leader_token,
                   "Accept": "application/pdf" if fmt == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
        status, raw = self._transport("GET", url, headers, None, self.timeout)
        if 200 <= status < 300:
            expected = b"%PDF" if fmt == "pdf" else b"PK"
            if not raw.startswith(expected):
                raise ApiError(status, "backend returned an invalid report file")
            return raw
        detail = _detail(raw)
        cls = {401: SessionRequired, 403: Forbidden, 404: NotFound, 409: Conflict, 422: Unprocessable}.get(status, ApiError)
        raise cls(status, detail)

    def get_vote(self, vote_id, leader_token) -> dict:
        return self._request("GET", f"/api/votes/{vote_id}", leader=leader_token)

    def ledger_verify(self, leader_token) -> dict:
        return self._request("GET", "/api/ledger/verify", leader=leader_token)

    def settlement_draft(self, order_id, leader_token, data: dict | None = None) -> dict:
        """MUTATING: creates a wage run and a ledger entry the first time it is called for a week. Only call with the leader's intent."""
        return self._request("POST", f"/api/orders/{order_id}/settlement/draft", body={"data": data or {}}, leader=leader_token)
