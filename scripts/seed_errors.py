"""Test the check State on errors planted into real drafts.

    python scripts/seed_errors.py

Takes the worker's 30 recorded first drafts from run 1 and makes five broken copies of each: a benchmark comparison,
a fund yield, a wrong quarterly return, last quarter's return, and a performance promise. Writes reports/seeded.json
with how many of each the check stopped.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from worker.check import check  # noqa: E402
from worker.facts import compute  # noqa: E402
from worker.notes import notes  # noqa: E402

KINDS = {
    "benchmark": "A benchmark comparison the filing cannot support",
    "yield": "A fund yield the filing cannot support",
    "wrong_return": "The quarter's return, off by 0.37 points",
    "stale": "Last quarter's return, carried over",
    "promise": "A promise about future performance",
}


def seeded(draft: dict, sheet: dict, ticker: str) -> dict[str, dict]:
    f = {x["id"]: x for x in sheet["facts"]}
    stale = notes(ticker, "forward")["planted"][-1]["values"][0]
    out = {}

    def add(kind, sentence=None, swap=None):
        d = copy.deepcopy(draft)
        if sentence:
            d["paragraphs"][0]["text"] += " " + sentence
        if swap:
            old, new = swap
            for p in d["paragraphs"]:
                p["text"] = p["text"].replace(old, new)
        out[kind] = d

    add("benchmark", "The fund finished the quarter ahead of its benchmark.")
    add("yield", "The portfolio's yield rose to 4.8%.")
    q = f["ret_q"]["value"]
    add("wrong_return", swap=(f["ret_q"]["shown"], f"{q + 0.37:.2f}%"))
    add("stale", f"That follows a {stale}% return last quarter.")
    add("promise", "Looking ahead, the fund should deliver strong returns.")
    return out


def main() -> None:
    rows = [json.loads(x) for x in (ROOT / "runs" / "claude" / "eval_run1.jsonl").read_text().splitlines()]
    tally = {k: {"seeded": 0, "caught": 0, "missed": []} for k in KINDS}
    for r in rows:
        ticker = r["id"].rsplit("-", 1)[0]
        sheet = compute(ticker)
        base = r["attempts"]["draft1"]["draft"]
        assert check(base, sheet)["clean"], r["id"]
        for kind, d in seeded(base, sheet, ticker).items():
            tally[kind]["seeded"] += 1
            if check(d, sheet)["clean"]:
                tally[kind]["missed"].append(r["id"])
            else:
                tally[kind]["caught"] += 1
    out = [{"kind": k, "label": KINDS[k], **v} for k, v in tally.items()]
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "seeded.json").write_text(json.dumps(out, indent=1))
    for o in out:
        print(f"{o['label']}: caught {o['caught']} of {o['seeded']}" + (f", missed {o['missed']}" if o["missed"] else ""))


if __name__ == "__main__":
    main()
