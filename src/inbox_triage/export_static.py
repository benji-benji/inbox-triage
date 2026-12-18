"""Export the latest triage run as one static page for the portfolio.

The page is the same review screen, with the run's results built in.
Only the synthetic demo emails are included. Approving is simulated in the
browser: the static page has no Gmail access.

Usage: uv run python -m inbox_triage.export_static OUT_DIR
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEEP = ["from", "subject", "received", "body", "category", "urgency", "summary",
        "account_ref", "missing_info", "needs_human", "reason", "draft_reply"]

NOTICE = (
    '<div class="notice">A saved run of the real tool: 30 made-up customer emails, '
    'triaged and drafted by Claude. In the live version, approving saves the reply in Gmail drafts. '
    'Here it only changes this page. Nothing is sent.</div>'
)


def latest_run() -> Path:
    runs = sorted((ROOT / "runs").glob("*.jsonl"))
    if not runs:
        sys.exit("No runs yet. Run inbox_triage.triage first.")
    return runs[-1]


def rows() -> list[dict]:
    order = {"high": 0, "medium": 1, "low": 2}
    out = []
    for line in latest_run().read_text().splitlines():
        r = json.loads(line)
        mid = r.get("message_id", "")
        if not mid.startswith("<demo-"):
            continue  # skip anything that is not one of the synthetic emails
        item = {k: r.get(k) for k in KEEP}
        item["gmail_id"] = mid.strip("<>").split("@")[0].removeprefix("demo-")
        item["approved"] = False
        out.append(item)
    out.sort(key=lambda r: (order[r["urgency"]], r["received"]))
    return out


def build(out_dir: Path) -> None:
    html = (ROOT / "static" / "index.html").read_text()
    data = json.dumps({"me": "Demo inbox", "items": rows()}, ensure_ascii=False).replace("</", "<\\/")

    swaps = [
        ('const r = await fetch("/api/items"); const d = await r.json();', "const d = DATA;"),
        (
            """    const r = await fetch(`/api/approve/${i.gmail_id}`, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({text})});
    document.getElementById("msg").textContent = r.ok ? "Approved. The draft is ready in Gmail." : "Couldn't save. Try again.";
    if (r.ok) { i.draft_reply = text; await load(); }""",
            """    i.draft_reply = text; i.approved = true;
    DATA.items.sort((a, b) => a.approved - b.approved);
    await load();
    document.getElementById("msg").textContent = "Approved. In the live version this saves the draft in Gmail.";""",
        ),
        ("<script>\nlet items", f"<script>\nconst DATA = {data};\nlet items"),
        # Open an email from the address, e.g. #email-002, for links and screenshots.
        ("load();\n</script>", 'load().then(() => { const i = items.find(x => "#" + x.gmail_id === location.hash); if (i) show(i); });\n</script>'),
        ('<div class="stats" id="stats"></div>', NOTICE + '\n<div class="stats" id="stats"></div>'),
        ("<title>Inbox triage · review</title>", "<title>Inbox triage demo · Ben Bethell</title>"),
        ("</style>", "  .notice { margin:0 24px 12px; padding:8px 14px; border-radius:8px; background:rgba(255,255,255,.92); color:var(--ink); font-size:13px; }\n  header a { color:#fff; }\n</style>"),
        ('<span class="who" id="who"></span>', '<span class="who"><span id="who"></span> · <a href="../">Builds</a></span>'),
    ]
    for old, new in swaps:
        if old not in html:
            sys.exit(f"Template changed, could not find: {old[:60]!r}")
        html = html.replace(old, new, 1)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(html)
    print(f"Wrote {out_dir / 'index.html'} with {len(rows())} emails")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site")
