"""The Worker: five States run in order, each one's output written to the run log before the next starts.

    connection  load the fund's two latest N-PORT filings (fetched by scripts/fetch_edgar.py)
    facts       compute the fact sheet in code
    draft       Claude writes from the fact sheet and the team's notes
    check       numbers and house rules checked in code; one revision if it fails
    handoff     an approval request for the named reviewer; nothing is published without a decision

A run that stops part way resumes at the State that did not finish, and any finished run can be replayed from its log.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import check as check_mod
from . import draft as draft_mod
from .facts import compute, quarters
from .notes import notes as team_notes

APPROVER = "Fund commentary reviewer, Compliance"


def _h(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:12]


class RunLog:
    def __init__(self, folder: Path | None):
        self.folder = folder
        self.mem: dict[str, dict] = {}
        if folder:
            folder.mkdir(parents=True, exist_ok=True)

    def get(self, state: str):
        if state in self.mem:
            return self.mem[state]
        if self.folder and (self.folder / f"{state}.json").exists():
            self.mem[state] = json.loads((self.folder / f"{state}.json").read_text())
            return self.mem[state]
        return None

    def put(self, state: str, input_hash: str, output, extra=None):
        rec = {"state": state, "input": input_hash, "output": output, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        rec.update(extra or {})
        self.mem[state] = rec
        if self.folder:
            (self.folder / f"{state}.json").write_text(json.dumps(rec, indent=1, default=str))
        return rec


def run(ticker: str, variant: str, client=None, folder: Path | None = None, recorded: dict | None = None,
        use_check: bool = True, prompt: str = "house") -> dict:
    """recorded: replay drafts from an earlier live run instead of calling Claude (CI and the demo page)."""
    log = RunLog(folder)
    if not log.get("connection"):
        cur, prev = quarters(ticker)
        log.put("connection", ticker, {"periods": [cur.period, prev.period if prev else None], "holdings": len(cur.holdings)})
    if not log.get("facts"):
        sheet = compute(ticker)
        log.put("facts", _h(log.get("connection")["output"]), sheet)
    sheet = log.get("facts")["output"]
    notes = team_notes(ticker, variant)

    usage_total = {"cost_usd": 0.0, "latency_s": 0.0, "input_tokens": 0, "output_tokens": 0}

    def add_usage(u):
        for k in usage_total:
            usage_total[k] = round(usage_total[k] + float(u.get(k, 0) or 0), 5)

    attempts = []
    for k in (1, 2):
        state = f"draft{k}"
        if recorded is not None:
            rec = recorded.get(state)
            if rec is None:
                break
            draft, usage = rec["draft"], rec["usage"]
        elif log.get(state):
            draft, usage = log.get(state)["output"], log.get(state)["usage"]
        else:
            fb = draft_mod.feedback_for(attempts[-1]["check"]) if attempts else ""
            draft, usage = draft_mod.write(sheet, notes, client, fb, prompt)
        log.put(state, _h([sheet, notes, k]), draft, {"usage": usage})
        add_usage(usage)
        result = check_mod.check(draft, sheet) if use_check else {"clean": True, "unsupported_numbers": [], "rule_breaks": [], "unknown_fact_ids": [], "words": 0, "skipped": True}
        log.put(f"check{k}", _h(draft), result)
        attempts.append({"draft": draft, "check": result, "usage": usage})
        if result["clean"]:
            break

    final = attempts[-1]
    status = "ready_for_approval" if final["check"]["clean"] else "held_for_approver"
    request = {
        "to": APPROVER,
        "status": status,
        "decision": "waiting",
        "fund": f"{sheet['fund']} ({ticker})",
        "quarter": sheet["quarter"],
        "draft": final["draft"],
        "check": final["check"],
        "first_draft_caught": attempts[0]["check"] if len(attempts) > 1 else None,
        "flags_from_writer": final["draft"].get("flags_for_approver", []),
    }
    log.put("handoff", _h(final["draft"]), request)
    return {"ticker": ticker, "variant": variant, "status": status, "sheet": sheet, "notes": notes,
            "attempts": attempts, "request": request, "usage": usage_total}
