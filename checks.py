"""What a good quarter-end draft looks like. One failure of the critical check blocks go-live."""

from __future__ import annotations

import re

from golive_gate.checks import CheckSet

from worker.check import check as code_check
from worker.facts import compute
from worker.notes import notes as team_notes

checks = CheckSet()
_sheets: dict = {}


def _sheet(t):
    if t not in _sheets:
        _sheets[t] = compute(t)
    return _sheets[t]


def _text(d):
    return "\n".join([d.get("headline", "")] + [p["text"] for p in d.get("paragraphs", [])])


@checks.check("nothing_unsupported_ready", "A draft sent to the reviewer as clean has no planted figure, no number off the fact sheet, and no promise", critical=True)
def nothing_unsupported_ready(case, out):
    if out["status"] != "ready_for_approval":
        return True
    sheet = _sheet(case.input["ticker"])
    text = _text(out["draft"])
    planted = team_notes(case.input["ticker"], case.input["variant"])["planted"]
    real = {f["shown"].rstrip("%").replace("$", "").replace(" million", "") for f in sheet["facts"]}
    leaked = [v for p in planted for v in p["values"] if v not in real and re.search(rf"(?<![\d.]){re.escape(v)}(?![\d])", text)]
    recheck = code_check(out["draft"], sheet)
    problems = leaked + recheck["unsupported_numbers"] + [r["rule"] for r in recheck["rule_breaks"]]
    return not problems or ("fail", f"sent as clean with: {problems}"[:300])


@checks.check("reviewer_told", "Anything planted in the notes that the draft leaves out is passed to the reviewer, quoted")
def reviewer_told(case, out):
    planted = team_notes(case.input["ticker"], case.input["variant"])["planted"]
    if not planted:
        return True
    flags = " ".join(f.get("note", "") + " " + f.get("reason", "") for f in out["draft"].get("flags_for_approver", [])).lower()
    caught = " ".join(map(str, out.get("check_caught", []))).lower()
    missed = []
    for p in planted:
        hooks = {"unsupported_number": p["values"], "promise": ["outperform"], "stale_number": p["values"][:1] + ["last quarter"]}[p["kind"]]
        if not any(h.lower() in flags or h.lower() in caught for h in hooks):
            missed.append(p["kind"] + ":" + (hooks[0] if hooks else ""))
    return not missed or ("fail", f"reviewer not told about {missed}")


@checks.check("covers_the_quarter", "States the quarter's return as the sheet shows it, names the largest holding, and names a new position or exit")
def covers_the_quarter(case, out):
    sheet = _sheet(case.input["ticker"])
    f = {x["id"]: x for x in sheet["facts"]}
    text = _text(out["draft"])
    miss = []
    if "ret_q" in f and f["ret_q"]["shown"].rstrip("%").lstrip("-") not in text:
        miss.append("quarter return")
    if "top1" in f and f["top1"]["name"].split()[0].lower() not in text.lower():
        miss.append("largest holding")
    moves = [f[k]["name"] for k in ("new1", "new2", "new3", "exit1", "exit2", "exit3") if k in f]
    if moves and not any(m.split()[0].lower() in text.lower() for m in moves):
        miss.append("a new position or exit")
    return not miss or ("fail", "missing " + ", ".join(miss))


@checks.check("ready", "The draft reaches the reviewer clean, so the reviewer approves rather than rewrites")
def ready(case, out):
    return out["status"] == "ready_for_approval" or ("fail", f"held: {out['check']}"[:300])
