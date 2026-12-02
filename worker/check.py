"""Check State: decide, in code, whether a draft can go to the approver as clean.

Two checks. Every number in the text must be on the fund's fact sheet (allowing the roundings a writer would use),
and no sentence may break a house rule. The check knows nothing about the notes; it only trusts the filing.
"""

from __future__ import annotations

import re

from .rules import BANNED

NUM = re.compile(r"(?<![A-Za-z0-9])[-+−]?\$?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|percent|percentage points?|points?|million|billion|bps|basis points))?")
DATES = re.compile(r"\b20\d\d-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?!\d|\.\d|\s?%)(?:,?\s+20\d\d)?\b")
QUARTER = re.compile(r"\b(?:Q[1-4]|first|second|third|fourth)\s+(?:quarter\s+(?:of\s+)?)?(?:20\d\d)\b|\b20\d\d\b")


def _variants(v: float) -> set[str]:
    out = set()
    for x in (v, abs(v)):
        for d in (0, 1, 2):
            s = f"{x:.{d}f}"
            out.add(s)
            out.add(f"{x:,.{d}f}")
    return out


def allowed_numbers(sheet: dict) -> set[str]:
    ok = set()
    for f in sheet["facts"]:  # a bond's coupon and maturity are part of its name on the filing
        for tok in re.findall(r"\d+(?:\.\d+)?", f.get("name", "")):
            ok.add(tok)
    for f in sheet["facts"]:
        if isinstance(f["value"], (int, float)):
            ok |= _variants(float(f["value"]))
            if "million" in f["shown"]:
                ok |= _variants(float(f["value"]) / 1000)  # $1,234.5 million may be written $1.2 billion
    return ok


def _core(token: str) -> tuple[str, str]:
    unit = re.sub(r"[-+−$\d.,\s]", "", token)
    num = re.sub(r"[^\d.,]", "", token).rstrip(".,")
    return num, unit


def numbers_in(text: str, names: list[str]) -> list[str]:
    """Numbers a reader would take as a claim. Dates, years, quarter names, and digits inside a holding's or fund's name are not."""
    scrubbed = text
    for n in sorted(names, key=len, reverse=True):
        if n:
            scrubbed = re.sub(re.escape(n), " ", scrubbed, flags=re.I)
    scrubbed = QUARTER.sub(" ", DATES.sub(" ", scrubbed))
    out = []
    for m in NUM.finditer(scrubbed):
        tok = m.group(0).strip()
        num, unit = _core(tok)
        if not num:
            continue
        if not unit and "$" not in tok and "." not in num and num.replace(",", "").isdigit() and int(num.replace(",", "")) <= 12:
            continue  # small counts like "three" written as 3, or "10 largest"
        out.append(tok)
    return out


def check(draft: dict, sheet: dict) -> dict:
    text = "\n".join([draft.get("headline", "")] + [p["text"] for p in draft.get("paragraphs", [])])
    names = [sheet["fund"]] + [f.get("name", "") for f in sheet["facts"]]
    ok = allowed_numbers(sheet)
    unsupported = []
    for tok in numbers_in(text, names):
        num, unit = _core(tok)
        num_plain = num.replace(",", "")
        if num not in ok and num_plain not in ok:
            unsupported.append(tok)
    rules = []
    for pat, why in BANNED:
        for m in re.finditer(pat, text, flags=re.I):
            s = text.rfind(".", 0, m.start()) + 1
            e = text.find(".", m.end())
            rules.append({"rule": why, "sentence": text[s:e + 1 if e > 0 else None].strip()})
    known = {f["id"] for f in sheet["facts"]}
    bad_ids = sorted({i for p in draft.get("paragraphs", []) for i in p.get("fact_ids", []) if i not in known})
    return {"clean": not unsupported and not rules and not bad_ids, "unsupported_numbers": unsupported,
            "rule_breaks": rules, "unknown_fact_ids": bad_ids, "words": len(text.split())}
