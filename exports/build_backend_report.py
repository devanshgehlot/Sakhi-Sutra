"""Builds the Excel + PDF settlement report from the REAL backend.

Setup (PowerShell example):
    $env:SAKHI_API_BASE = "http://127.0.0.1:8000"
    $env:SAKHI_API_KEY  = "<the service key from Person 1, never saved in a file>"
Run:
    python exports/build_backend_report.py --order-id order-school-shirts --member-ids 1-10 --draft-json my_draft.json \
        --revenue-received 56000 --materials-actual 29000 --out exports/output
--draft-json is the leader's saved response from POST .../settlement/draft (save it when drafting). Add --call-draft ONLY if you intend to create or
read the draft now (state-changing). Use --save-snapshot to keep the collected data (no secrets inside) and --snapshot-json to rebuild offline.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from backend_report import build_backend_pdf, build_backend_xlsx, collect_snapshot  # noqa: E402
import sakhi_client as sc  # noqa: E402


def parse_ids(text: str) -> list[str]:
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += [str(i) for i in range(int(a), int(b) + 1)] if b else [a.strip()]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--order-id", default="order-school-shirts")
    ap.add_argument("--member-ids", default="1-10", help="ids whose statements are cross-checked (the backend has no member list route)")
    ap.add_argument("--draft-json"); ap.add_argument("--call-draft", action="store_true")
    ap.add_argument("--revenue-received", type=int); ap.add_argument("--materials-actual", type=int)
    ap.add_argument("--member-names-json", help='optional {"1": "Meena"} file; names are not returned by the backend')
    ap.add_argument("--verify-url"); ap.add_argument("--out", default="exports/output")
    ap.add_argument("--snapshot-json", help="rebuild from a saved snapshot, no network"); ap.add_argument("--save-snapshot")
    a = ap.parse_args()
    if a.snapshot_json:
        snap = json.loads(Path(a.snapshot_json).read_text(encoding="utf-8"))
    else:
        client = sc.SakhiClient.from_env()
        token = client.leader_login()
        draft = json.loads(Path(a.draft_json).read_text(encoding="utf-8")) if a.draft_json else None
        names = json.loads(Path(a.member_names_json).read_text(encoding="utf-8")) if a.member_names_json else None
        snap = collect_snapshot(client, token, a.order_id, parse_ids(a.member_ids), draft, call_draft=a.call_draft, revenue_received=a.revenue_received,
                                materials_actual=a.materials_actual, member_names=names, verify_url=a.verify_url)
        if a.save_snapshot:
            Path(a.save_snapshot).write_text(json.dumps(snap, indent=2), encoding="utf-8")
    out = Path(a.out); name = snap["meta"]["order_id"]
    print("Wrote", build_backend_xlsx(snap, out / f"{name}_backend_report.xlsx"))
    print("Wrote", build_backend_pdf(snap, out / f"{name}_backend_report.pdf"))
