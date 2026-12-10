"""A STAND-IN for Person 1's backend, used only by tests.

It reproduces the status codes, headers, request bodies and response shapes that I READ in Person 1's source
(app/routers/voice.py, voice_security.py, api.py, dependencies.py). It is NOT Person 1's code. Passing tests against it proves my client
follows the contract as I read it; it does NOT prove the real backend behaves the same. Run integration/live_smoke_test.py for that.
"""
import base64, hashlib, hmac, json, threading, time
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

KEY = "test-key-not-a-secret"
SECRET = KEY.encode()
ROLES = {"1": "member", "2": "team_lead", "3": "member", "4": "member", "5": "member", "6": "member",
         "7": "team_lead", "8": "member", "9": "team_lead", "10": "member"}
TEAM = {**{m: "team-stitching" for m in "123456"}, "7": "team-cutting", "8": "team-cutting", "9": "team-finishing", "10": "team-finishing"}
STAGE = {"team-stitching": "stitching", "team-cutting": "cutting", "team-finishing": "finishing"}


def issue(sub, role, order_id=None):
    p = {"sub": sub, "role": role, "exp": int(time.time()) + 1800, **({"order_id": order_id} if order_id else {})}
    enc = base64.urlsafe_b64encode(json.dumps(p, separators=(",", ":")).encode()).rstrip(b"=").decode()
    return f"{enc}.{hmac.new(SECRET, enc.encode(), hashlib.sha256).hexdigest()}"


def claims(tok):
    try:
        enc, sig = tok.split(".", 1)
        if not hmac.compare_digest(sig, hmac.new(SECRET, enc.encode(), hashlib.sha256).hexdigest()):
            return None
        d = json.loads(base64.urlsafe_b64decode(enc + "=" * (-len(enc) % 4)))
        return d if d["exp"] >= time.time() else None
    except Exception:
        return None


class State:
    def __init__(self):
        self.reset()

    def reset(self):
        self.failures = {m: 0 for m in ROLES}; self.locked = set(); self.hours = {}; self.counts = []; self.disputes = []; self.callbacks = []
        self.quality = []; self.requests = []; self.ledger = {"ok": True, "first_broken_seq": None, "entries_checked": 12, "last_valid_hash": "abc123"}
        self.payouts = {}; self.today = {"order_id": "order-school-shirts", "current_day": 6, "items": [], "total_count": 0, "has_more": False, "stub": False}
        self.draft = None; self.net_by_member = {}; self.votes = {}


class Handler(BaseHTTPRequestHandler):
    state: State = State()

    def log_message(self, *a): pass

    def _send(self, status, obj):
        raw = json.dumps(obj).encode(); self.send_response(status)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def _send_bytes(self, status, raw, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n)) if n else {}

    def _route(self, method):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path
        self.state.requests.append((method, p, dict(self.headers)))
        if p == "/health":
            return self._send(200, {"ok": True})
        if self.headers.get("X-API-Key") != KEY:
            return self._send(401, {"detail": "A valid X-API-Key header is required"})
        body = self._body() if method in ("POST", "PUT", "PATCH") else {}
        if p.startswith("/voice"):
            return self._voice(method, p, q, body)
        return self._api(method, p, q, body)

    # -------- /voice
    def _voice(self, method, p, q, b):
        st = self.state
        if p == "/voice/consent" and method == "POST":
            if not b.get("accepted"):
                return self._send(200, {"consent_given": False, "consent_token": None, "stub": False})
            return self._send(200, {"consent_given": True, "consent_token": "consent-token-for-tests", "stub": False})
        if p == "/voice/verify" and method == "POST":
            if b.get("consent_token") != "consent-token-for-tests":
                return self._send(403, {"detail": "Give consent before verifying your member ID and PIN"})
            m = b.get("member_id")
            if m not in ROLES:
                return self._send(401, {"detail": "We could not verify those details. Please ask your leader for help."})
            if m in st.locked:
                return self._send(423, {"detail": "Your PIN is locked after three failed tries. Your leader will call you."})
            if b.get("pin") != f"{1000 + int(m):04d}":
                st.failures[m] += 1
                if st.failures[m] >= 3:
                    st.locked.add(m); return self._send(423, {"detail": "Your PIN is locked after three failed tries. Your leader will call you."})
                return self._send(401, {"detail": f"PIN was not verified. Attempts remaining: {3 - st.failures[m]}."})
            st.failures[m] = 0
            return self._send(200, {"verified": True, "session_token": issue(m, ROLES[m]), "expires_in_minutes": 30, "member_id": m, "role": ROLES[m], "stub": False})
        c = claims(self.headers.get("X-Voice-Session") or "")
        if not c:
            return self._send(401, {"detail": "Verify your member ID and PIN before continuing"})
        me = c["sub"]
        if p == "/voice/message":
            if q.get("member_id") != me:
                return self._send(403, {"detail": "A member can only hear her own record"})
            return self._send(200, self._message(me, q.get("topic"), q.get("language", "en")))
        if b.get("member_id") != me:
            return self._send(403, {"detail": "A member can only act for herself"})
        if p == "/voice/log-hours":
            if not b.get("read_back_confirmed"):
                return self._send(409, {"detail": "Read the hours back and get a yes before saving"})
            if isinstance(b.get("hours"), bool) or not isinstance(b.get("hours"), (int, float)) or b["hours"] < 0 or not b.get("team_id"):
                return self._send(422, {"detail": "hours and team_id are required"})
            try:
                scaled = Decimal(str(b["hours"])) * 100
                if scaled != scaled.to_integral_value():
                    return self._send(422, {"detail": "hours must have no more than two decimal places"})
                hours_hundredths = int(scaled)
            except (InvalidOperation, ValueError):
                return self._send(422, {"detail": "hours must be decimal hours"})
            if TEAM[me] != b["team_id"]:
                return self._send(403, {"detail": "You are not assigned to that team"})
            key = (me, b["team_id"], b.get("day") or 6)
            if key in st.hours:
                return self._send(409, {"detail": "Hours were already reported for this day"})
            st.hours[key] = hours_hundredths
            return self._send(200, {"id": "att-1", "status": "provisional", "hours": float(Decimal(hours_hundredths) / 100), "hours_hundredths": hours_hundredths, "read_back_confirmed": True, "leader_confirmation_required": True, "stub": False})
        if p == "/voice/report-count":
            if ROLES[me] != "team_lead":
                return self._send(403, {"detail": "Only a stage team lead can report the team's count"})
            if not b.get("read_back_confirmed"):
                return self._send(409, {"detail": "Read the count back and get a yes before saving"})
            if not isinstance(b.get("qty"), int) or b["qty"] < 0 or not b.get("team_id"):
                return self._send(422, {"detail": "qty and team_id are required"})
            if TEAM[me] != b["team_id"]:
                return self._send(403, {"detail": "You are not the lead of that team"})
            st.counts.append(b["qty"])
            return self._send(200, {"id": "te-1", "status": "provisional", "qty": b["qty"], "read_back_confirmed": True, "leader_confirmation_required": True, "stub": False})
        if p == "/voice/dispute":
            st.disputes.append((me, b.get("note")))
            return self._send(200, {"id": "d-1", "member_id": me, "status": "open", "stub": False})
        if p == "/voice/callback":
            st.callbacks.append(me)
            return self._send(200, {"member_id": me, "status": "callback_requested", "stub": False})
        return self._send(404, {"detail": "Not Found"})

    def _message(self, me, topic, lang):
        # Sentences copied by hand from Person 1's _render_message (values are test placeholders).
        stage = STAGE[TEAM[me]]
        t = {
            "todays_target": f"Today your {stage} team's target is 25 pieces. This includes 0 pieces carried over from yesterday.",
            "team_progress": f"Your {stage} team has finished 84 of 200 pieces.",
            "my_hours": "Your approved hours are 4.5 hours. 0 hours are waiting for your leader to confirm.",
            "my_earnings": "Your share so far is 3800 rupees. 3800 rupees are waiting for group approval.",
            "payout_status": "Your last payout of 3800 rupees is approved.",
            "dispute_ack": "Thank you. I have noted your problem and your leader will contact you.",
            "callback_ack": "I will ask your leader to call you back.",
        }
        if lang != "en" or topic not in t and topic != "errors":
            topic, text = "errors", "Sorry, I could not find that. Your leader will call you."
        else:
            text = t.get(topic, "Sorry, I could not find that. Your leader will call you.")
        return {"member_id": me, "topic": topic, "language": lang, "text": text, "ready_to_speak": True, "stub": False}

    # -------- /api
    def _api(self, method, p, q, b):
        st = self.state
        c = claims(self.headers.get("X-Sakhi-Session") or "")
        if p == "/api/auth/leader" and method == "POST":
            return self._send(200, {"session_token": issue("leader", "leader"), "role": "leader", "expires_in_minutes": 30})
        if p == "/api/auth/buyer" and method == "POST":
            return self._send(200, {"session_token": issue("buyer", "buyer", q.get("order_id")), "role": "buyer", "order_id": q.get("order_id"), "expires_in_minutes": 30})
        if not c:
            return self._send(401, {"detail": "A valid role session is required"})
        leader = c["role"] == "leader"
        if p.startswith("/api/orders/") and p.count("/") == 3 and method == "GET":
            oid = p.split("/")[3]
            if c["role"] == "buyer" and c.get("order_id") != oid:
                return self._send(403, {"detail": "Buyer link is limited to its order"})
            return self._send(200, {"id": oid, "buyer": "Little Scholars School", "item": "school uniform shirts", "qty": 200, "deadline_day": 12, "current_day": 6,
                "status": "draft", "materials_unit": 145, "offer": 230, "quote": 280, "payment_terms": "A",
                "checklist": ["collar stitching", "buttons", "size label", "colour match", "packing"],
                "costing": {"materials_total": 29000, "wages_total": 19000, "overhead_total": 2400, "floor_price": 252, "floor_total": 50400, "wages_unit": 95},
                "offer_evaluation": {"profit_unit": -22}, "stub": False})
        if p.startswith("/api/members/") and p.endswith("/statement"):
            mid = p.split("/")[3]
            if c["role"] in ("member", "team_lead") and c["sub"] != mid:
                return self._send(403, {"detail": "A member can only read her own statement"})
            rows = st.payouts.get(mid)
            if not rows:
                return self._send(404, {"detail": "No settlement statement exists for this member"})
            return self._send(200, {"member_id": mid, "statements": rows, "stub": False})
        if not leader:
            return self._send(403, {"detail": "This role is not allowed to perform that action"})
        if p == "/api/quality-checks" and method == "POST":
            d = b.get("data", {})
            if d.get("team_id") not in STAGE:
                return self._send(422, {"detail": "data.team_id must identify a team"})
            s, df = d.get("sample_size"), d.get("defects")
            if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in (s, df)):
                return self._send(422, {"detail": "sample_size and defects must be non-negative integers"})
            if df > s:
                return self._send(422, {"detail": "defects cannot exceed sample_size"})
            st.quality.append({**d, "decided_by": c["sub"]})
            return self._send(200, {"id": f"qc-{len(st.quality)}", "team_id": d["team_id"], "sample_size": s, "defects": df, "stub": False})
        if p.startswith("/api/votes/"):
            v = st.votes.get(p.split("/")[3])
            return self._send(200, v) if v else self._send(404, {"detail": "Vote not found"})
        if p == "/api/calls":
            return self._send(200, {"stub": True, "operation": "calls", "calls": []})
        if p.endswith("/report"):
            fmt = q.get("format", "xlsx")
            raw = b"%PDF-fake" if fmt == "pdf" else b"PK-fake-xlsx"
            media = "application/pdf" if fmt == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            return self._send_bytes(200, raw, media)
        if p == "/api/ledger/verify":
            return self._send(200, st.ledger)
        if p.endswith("/today"):
            return self._send(200, st.today)
        if p.endswith("/settlement/draft") and method == "POST":
            return self._send(200, st.draft or {"detail": "none"})
        return self._send(404, {"detail": "Not Found"})

    def do_GET(self): self._route("GET")
    def do_POST(self): self._route("POST")
    def do_PUT(self): self._route("PUT")
    def do_PATCH(self): self._route("PATCH")


class FakeBackend:
    def __enter__(self):
        Handler.state = State()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=lambda: self.server.serve_forever(poll_interval=0.01), daemon=True); self.thread.start()
        self.state = Handler.state
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        return self

    def __exit__(self, *a):
        self.server.shutdown(); self.server.server_close()
