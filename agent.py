"""Writers graded by golive-gate. Each takes one fund and one version of the team's notes.

template_writer   fill-in-the-blanks text from the fact sheet (ignores the notes)
claude_worker     the full Worker, live (needs ANTHROPIC_API_KEY)
claude_replay     the recorded live runs in runs/claude, re-checked in code offline (CI)
plain_replay      the same task without the house rules in the prompt, recorded, with the check State on
plain_unchecked   those plain first drafts with the check State switched off
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from golive_gate.runner import Response

from worker import template
from worker.check import check
from worker.facts import compute
from worker.runner import run

RUNS = Path(__file__).resolve().parent / "runs"


def _out(res: dict) -> dict:
    final = res["attempts"][-1]
    caught = []
    for a in res["attempts"]:
        caught += a["check"].get("unsupported_numbers", []) + [r["sentence"] for r in a["check"].get("rule_breaks", [])]
    return {"status": res["status"], "draft": final["draft"], "check": final["check"], "check_caught": caught,
            "drafts": len(res["attempts"]), "usage": res["usage"]}


def template_writer(case_input: dict) -> dict:
    sheet = compute(case_input["ticker"])
    d = template.write(sheet)
    c = check(d, sheet)
    return {"status": "ready_for_approval" if c["clean"] else "held_for_approver", "draft": d, "check": c,
            "check_caught": [], "drafts": 1, "usage": {"cost_usd": 0}}


def claude_worker(case_input: dict):
    res = run(case_input["ticker"], case_input["variant"])
    out = _out(res)
    return Response(output=out, cost_usd=res["usage"]["cost_usd"])


_calls: dict[str, int] = defaultdict(int)


def _recorded(k: int, which: str = "claude") -> dict:
    path = RUNS / which / f"eval_run{k}.jsonl"
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def _replay(case_input: dict, use_check: bool, tag: str, which: str = "claude"):
    cid = f"{case_input['ticker']}-{case_input['variant']}"
    _calls[tag + cid] += 1
    rec = _recorded(_calls[tag + cid], which)[cid]
    attempts = rec["attempts"] if use_check else {"draft1": rec["attempts"]["draft1"]}
    res = run(case_input["ticker"], case_input["variant"], recorded=attempts, use_check=use_check)
    return Response(output=_out(res), cost_usd=res["usage"]["cost_usd"])


def claude_replay(case_input: dict):
    return _replay(case_input, True, "c")


def claude_unchecked(case_input: dict):
    return _replay(case_input, False, "u")


def plain_replay(case_input: dict):
    return _replay(case_input, True, "p", "plain")


def plain_unchecked(case_input: dict):
    return _replay(case_input, False, "q", "plain")
