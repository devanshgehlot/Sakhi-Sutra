"""LIVE check against a RUNNING backend. I could not run this (no backend/network in my build sandbox): you run it.

    $env:SAKHI_API_BASE = "http://127.0.0.1:8000"     (or the Render URL)
    $env:SAKHI_API_KEY  = "<service key from Person 1>"
    python integration/live_smoke_test.py            # read-only checks + one voice login
    python integration/live_smoke_test.py --write    # also: log hours, dispute, callback, one quality check (CHANGES backend data)
    python integration/live_smoke_test.py --lockout  # also: 3 wrong PINs on member 10 (LOCKS that member until /api/admin/reset)

Default demo seed: member IDs 1 to 10, PIN = 1000 + id. Prints PASS / FAIL / INFO per check and exits 1 on any FAIL. It never prints the key or tokens.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "phone-experience"))
sys.path.insert(0, str(ROOT / "quality-check"))
import backend_conformance as bc  # noqa: E402
import quality_check as q  # noqa: E402
import sakhi_client as sc  # noqa: E402
import voice_backend as vb  # noqa: E402
from backend_quality import checklist_from_order  # noqa: E402

fails = 0


def show(kind, name, detail=""):
    global fails
    fails += kind == "FAIL"
    print(f"{kind:5} {name}" + (f": {detail}" if detail else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--member", default="1"); ap.add_argument("--pin", default=None, help="default: 1000 + member id (demo seed)")
    ap.add_argument("--order-id", default="order-school-shirts"); ap.add_argument("--team-id", default="team-stitching")
    ap.add_argument("--write", action="store_true"); ap.add_argument("--lockout", action="store_true")
    a = ap.parse_args()
    try:
        client = sc.SakhiClient.from_env()
    except sc.ConfigError as e:
        print("FAIL config:", e); return 1
    print("Backend:", client.base_url)
    try:
        show("PASS", "GET /health", str(client.health()))
    except sc.NetworkError as e:
        show("FAIL", "GET /health", str(e)); return 1
    try:
        client.get_order(a.order_id, "bad-token")
        show("FAIL", "bad role session is refused")
    except sc.SessionRequired:
        show("PASS", "bad role session is refused (401)")
    pin = a.pin or f"{1000 + int(a.member):04d}"
    call = vb.VoiceCall(client)
    step = call.login(a.member, pin)
    show("PASS" if step.action == "verified" else "FAIL", "POST /voice/verify", step.action)
    if call.session:
        found = {}
        for topic in vb.TOPICS[:-1]:
            sp = call.read(topic)
            show("PASS" if sp.ok else "FAIL", f"GET /voice/message topic={topic}", sp.text if sp.ok else sp.status)
            if sp.ok:
                found[topic] = sp.text
        for topic, r in bc.check_all(found).items():
            show("PASS" if r["matches"] else "INFO", f"sentence vs approved template: {topic}", "; ".join(r["missing_template_sentences"] + r["unexpected_sentences"] + r["notes"]))
        try:
            client.voice_message(call.session, str(int(a.member) % 10 + 1), "my_hours")
            show("FAIL", "member cannot read another member's record")
        except sc.Forbidden:
            show("PASS", "member cannot read another member's record (403)")
    leader = client.leader_login()
    show("PASS", "POST /api/auth/leader")
    order = client.get_order(a.order_id, leader)
    try:
        checklist_from_order(order); show("PASS", "order checklist matches the five-point checklist")
    except ValueError as e:
        show("FAIL", "order checklist", str(e))
    led = client.ledger_verify(leader)
    show("PASS" if led.get("ok") else "INFO", "GET /api/ledger/verify", json.dumps({k: led.get(k) for k in ("ok", "first_broken_seq", "entries_checked")}))
    calls = client.get_calls(leader)
    show("INFO", "GET /api/calls", "STUB: returns no rows" if calls.get("stub") else f"{len(calls.get('calls', []))} rows")
    try:
        rep = client.get_report(a.order_id, leader)
        show("PASS", "GET /api/orders/{id}/report", f"downloaded {len(rep)} bytes")
    except sc.Conflict:
        show("INFO", "GET /api/orders/{id}/report", "no saved settlement yet; draft one before downloading")
    if a.write:
        sp = call.submit_hours(a.team_id, 450, "yes")
        show("PASS" if sp.ok else "INFO", "POST /voice/log-hours (4.5 hours, provisional)", sp.status)
        show("PASS" if call.dispute("integration test").ok else "FAIL", "POST /voice/dispute")
        show("PASS" if call.callback().ok else "FAIL", "POST /voice/callback")
        payload = q.build_quality_payload(a.team_id, order.get("current_day") or 1, 5, 0, None, None, None, True, "leader")
        try:
            from backend_quality import record_quality_check
            record_quality_check(client, leader, payload); show("PASS", "POST /api/quality-checks")
        except sc.SakhiError as e:
            show("FAIL", "POST /api/quality-checks", str(e))
    if a.lockout:
        c2 = vb.VoiceCall(client)
        steps = [c2.login("10", "0000").action for _ in range(3)]
        show("PASS" if steps == ["retry", "retry", "locked"] else "FAIL", "three wrong PINs lock the member (member 10)", str(steps))
    print("\nResult:", "ALL CHECKS PASSED (INFO lines are known gaps)" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
