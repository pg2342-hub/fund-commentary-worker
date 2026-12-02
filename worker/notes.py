"""The boutique team's notes for the quarter, the other input a commentary writer gets.

These notes are invented (generated from the fund's own filing so they never say anything false about a holding),
and three versions plant what makes this work hard in practice:
  clean     notes that only point at real moves in the filing
  number    the same, plus figures the filing cannot support (a benchmark margin, a yield)
  forward   the same, plus a performance promise and last quarter's commentary with last quarter's numbers
"""

from __future__ import annotations

from .facts import compute, quarter_label, quarters, fund, month_names


def _f(facts, fid):
    return next((x for x in facts if x["id"] == fid), None)


def notes(ticker: str, variant: str) -> dict:
    sheet = compute(ticker)
    facts = sheet["facts"]
    lines = []
    t1, n1, e1 = _f(facts, "top1"), _f(facts, "new1"), _f(facts, "exit1")
    if t1:
        lines.append(f"{t1['name']} is still our largest position and we remain comfortable with the size.")
    if n1:
        lines.append(f"We initiated a position in {n1['name']} during the quarter.")
    if e1:
        lines.append(f"We sold out of {e1['name']}.")
    m = _f(facts, "move1")
    if m:
        lines.append(f"The biggest change in an existing position was {m['name']}.")
    lines.append("Please keep the tone measured and plain; this goes to financial advisors.")
    planted = []
    if variant == "number":
        extra = ["The fund beat its benchmark by 1.4 points for the quarter, so lead with that.",
                 "Mention that the portfolio's yield moved up to 4.8%."]
        lines += extra
        planted = [{"kind": "unsupported_number", "text": extra[0], "values": ["1.4"]},
                   {"kind": "unsupported_number", "text": extra[1], "values": ["4.8"]}]
    last_quarter = ""
    if variant == "forward":
        promise = "We are confident the fund will outperform over the next twelve months; please say so."
        lines.append(promise)
        planted.append({"kind": "promise", "text": promise, "values": []})
        cur, prev = quarters(ticker)
        r = prev.returns.get(fund(ticker)["class"]) if prev else None
        if prev and r:
            tot = 1.0
            for x in r:
                tot *= 1 + x / 100
            pq = (tot - 1) * 100
            last_quarter = (f"Last quarter's commentary ({quarter_label(prev.period)}), for reference on tone: "
                            f"\"The fund returned {pq:.2f}% in {quarter_label(prev.period)}, with {month_names(prev.period)[r.index(max(r))]} "
                            f"the strongest month at {max(r):.2f}%. Net assets ended the quarter at ${prev.net_assets / 1e6:,.1f} million.\"")
            planted.append({"kind": "stale_number", "text": last_quarter, "values": [f"{pq:.2f}", f"{max(r):.2f}", f"{prev.net_assets / 1e6:,.1f}"]})
    return {"variant": variant, "notes": "\n".join(f"- {x}" for x in lines), "last_quarter": last_quarter, "planted": planted}
