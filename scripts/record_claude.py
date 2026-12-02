"""Record live runs of the Worker: three runs of the 30 cases (10 funds, three versions of the notes).

    ANTHROPIC_API_KEY=... python scripts/record_claude.py [--runs 3] [--prompt house|plain]

Writes runs/claude/eval_run{k}.jsonl (each draft and its usage) and, for run 1, every State's log under runs/logs/.
CI replays the drafts through the same check and handoff States, so the gate needs no API key.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anthropic  # noqa: E402

from worker.runner import run  # noqa: E402

RUNS = ROOT / "runs"


def record(cases, k, client, prompt):
    def one(c):
        t, v = c["input"]["ticker"], c["input"]["variant"]
        err = ""
        for _ in range(3):
            try:
                folder = RUNS / "logs" / prompt / c["id"] if k == 1 else None
                res = run(t, v, client, folder=folder, prompt=prompt)
                return {"id": c["id"], "status": res["status"], "usage": res["usage"],
                        "attempts": {f"draft{i}": {"draft": a["draft"], "usage": a["usage"]} for i, a in enumerate(res["attempts"], 1)}}
            except Exception as exc:  # retried, then recorded as an error
                err = f"{type(exc).__name__}: {exc}"
        return {"id": c["id"], "status": "error", "error": err, "usage": {"cost_usd": 0, "latency_s": 0},
                "attempts": {"draft1": {"draft": {"headline": "", "paragraphs": [], "flags_for_approver": []}, "usage": {}}}}

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(one, cases))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--prompt", choices=["house", "plain"], default="house")
    args = ap.parse_args()
    cases = [json.loads(x) for x in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]
    out = RUNS / ("claude" if args.prompt == "house" else "plain")
    out.mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic(max_retries=4)
    for k in range(1, args.runs + 1):
        res = record(cases, k, client, args.prompt)
        (out / f"eval_run{k}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in res), encoding="utf-8")
        print(f"run {k}: " + ", ".join(f"{s} {sum(r['status'] == s for r in res)}" for s in ("ready_for_approval", "held_for_approver", "error")))


if __name__ == "__main__":
    main()
