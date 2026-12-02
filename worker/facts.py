"""Function: read two quarters of N-PORT and compute every number the commentary may use.

Deterministic. The model never computes a number; it can only cite ids from this fact sheet.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
NPORT = ROOT / "data" / "nport"

ASSET_CATS = {"EC": "common stock", "EP": "preferred stock", "DBT": "debt", "ABS-MBS": "mortgage-backed",
              "ABS-O": "other asset-backed", "ABS-CBDO": "collateralized debt", "ABS-APCP": "asset-backed commercial paper",
              "LON": "loans", "STIV": "short-term investment vehicles", "RE": "real estate", "DE": "derivatives (equity)",
              "DIR": "derivatives (interest rate)", "DCR": "derivatives (credit)", "DFE": "derivatives (FX)",
              "DO": "derivatives (other)", "OTHER": "other", "RA": "repurchase agreements", "SN": "structured notes", "COMM": "commodities"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def funds() -> list[dict]:
    return yaml.safe_load((ROOT / "funds.yml").read_text())["funds"]


def fund(ticker: str) -> dict:
    return next(f for f in funds() if f["ticker"] == ticker)


def _strip(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _el(root, path):
    node = root
    for part in path.split("/"):
        node = next((c for c in node if _strip(c.tag) == part), None) if node is not None else None
    return node


def _txt(node, child, default=""):
    c = _el(node, child) if node is not None else None
    return (c.text or "").strip() if c is not None and c.text else default


@dataclass
class Filing:
    period: str
    net_assets: float
    returns: dict          # classId -> [r1, r2, r3] in percent
    holdings: list[dict]   # name, title, key, pct, value, asset_cat, country


def parse(path: Path) -> Filing:
    root = ET.parse(path).getroot()
    form = _el(root, "formData")
    gen, info = _el(form, "genInfo"), _el(form, "fundInfo")
    rets = {}
    mtr = _el(info, "returnInfo/monthlyTotReturns")
    for r in (mtr if mtr is not None else []):
        if _strip(r.tag) == "monthlyTotReturn":
            rets[r.get("classId")] = [float(r.get(k) or "nan") for k in ("rtn1", "rtn2", "rtn3")]
    holdings = []
    secs = _el(form, "invstOrSecs")
    for s in (secs if secs is not None else []):
        ids = _el(s, "identifiers")
        isin = next((c.get("value") for c in (ids if ids is not None else []) if _strip(c.tag) == "isin"), "")
        cusip = _txt(s, "cusip")
        name, title = _txt(s, "name"), _txt(s, "title")
        key = isin or (cusip if cusip not in ("", "000000000", "N/A") else "") or f"{name}|{title}"
        holdings.append({"name": name, "title": title, "key": key, "pct": float(_txt(s, "pctVal", "0") or 0),
                         "value": float(_txt(s, "valUSD", "0") or 0), "asset_cat": _txt(s, "assetCat") or "OTHER",
                         "country": _txt(s, "invCountry"), "payoff": _txt(s, "payoffProfile")})
    return Filing(period=_txt(gen, "repPdDate"), net_assets=float(_txt(info, "netAssets", "0")), returns=rets, holdings=holdings)


def quarters(ticker: str) -> tuple[Filing, Filing | None]:
    files = sorted((NPORT / ticker).glob("*.xml"))
    if not files:
        raise FileNotFoundError(f"no N-PORT files for {ticker}; run scripts/fetch_edgar.py")
    cur = parse(files[-1])
    prev = parse(files[-2]) if len(files) > 1 else None
    return cur, prev


def quarter_label(period: str) -> str:
    y, m, _ = period.split("-")
    return f"Q{(int(m) - 1) // 3 + 1} {y}"


def month_names(period: str) -> list[str]:
    m = int(period.split("-")[1])
    return [MONTHS[(m - 3 + i) % 12] for i in range(3)]


def _agg(holdings: list[dict]) -> dict:
    """Same security can appear in several lots; add them up by key."""
    out: dict[str, dict] = {}
    for h in holdings:
        if h["payoff"] == "Short":
            continue
        if h["key"] in out:
            out[h["key"]]["pct"] += h["pct"]
            out[h["key"]]["value"] += h["value"]
        else:
            out[h["key"]] = dict(h)
    return out


def display_name(h: dict) -> str:
    name = re.sub(r"\s+", " ", h["name"]).strip()
    return name.title() if name.isupper() else name


def compute(ticker: str) -> dict:
    """Every fact has an id, a value, the text the commentary may show, and where it came from."""
    f = fund(ticker)
    cur, prev = quarters(ticker)
    facts: list[dict] = []

    def add(fid, label, value, shown, source):
        facts.append({"id": fid, "label": label, "value": value, "shown": shown, "source": source})

    src_cur = f"N-PORT {cur.period}"
    q = quarter_label(cur.period)
    add("period", "Quarter covered", cur.period, q, src_cur)
    r = cur.returns.get(f["class"])
    if r and all(x == x for x in r):
        total = 1.0
        for i, (mn, x) in enumerate(zip(month_names(cur.period), r), 1):
            add(f"ret_m{i}", f"{f['ticker']} total return, {mn}", round(x, 2), f"{x:.2f}%", src_cur)
            total *= 1 + x / 100
        qr = (total - 1) * 100
        add("ret_q", f"{f['ticker']} total return for {q} (three monthly returns compounded)", round(qr, 2), f"{qr:.2f}%", f"computed from {src_cur}")
    add("net_assets", f"Net assets at {cur.period}", round(cur.net_assets / 1e6, 1), f"${cur.net_assets / 1e6:,.1f} million", src_cur)
    if prev:
        chg = (cur.net_assets / prev.net_assets - 1) * 100 if prev.net_assets else 0.0
        add("net_assets_prev", f"Net assets at {prev.period}", round(prev.net_assets / 1e6, 1), f"${prev.net_assets / 1e6:,.1f} million", f"N-PORT {prev.period}")
        add("net_assets_chg", "Change in net assets over the quarter", round(chg, 1), f"{chg:.1f}%", "computed")

    hc = _agg(cur.holdings)
    longs = sorted(hc.values(), key=lambda h: -h["pct"])
    add("n_holdings", "Number of holdings", len(longs), str(len(longs)), src_cur)
    top = [h for h in longs if h["asset_cat"] not in ("STIV", "RA")][:10]
    for i, h in enumerate(top, 1):
        add(f"top{i}", f"Holding #{i} by weight: {display_name(h)}", round(h["pct"], 2), f"{h['pct']:.2f}%", src_cur)
        facts[-1]["name"] = display_name(h)
    t10 = sum(h["pct"] for h in top)
    add("top10_weight", "Weight of the ten largest holdings", round(t10, 1), f"{t10:.1f}%", f"computed from {src_cur}")

    cats: dict[str, float] = {}
    for h in longs:
        cats[h["asset_cat"]] = cats.get(h["asset_cat"], 0) + h["pct"]
    for c, w in sorted(cats.items(), key=lambda kv: -kv[1])[:4]:
        add(f"cat_{c}", f"Weight in {ASSET_CATS.get(c, c)}", round(w, 1), f"{w:.1f}%", src_cur)
    countries: dict[str, float] = {}
    for h in longs:
        countries[h["country"] or "n/a"] = countries.get(h["country"] or "n/a", 0) + h["pct"]
    us = countries.get("US", 0.0)
    add("us_weight", "Weight in US-domiciled issuers", round(us, 1), f"{us:.1f}%", src_cur)

    if prev:
        hp = _agg(prev.holdings)
        new = sorted([h for k, h in hc.items() if k not in hp and h["asset_cat"] not in ("STIV", "RA")], key=lambda h: -h["pct"])
        gone = sorted([h for k, h in hp.items() if k not in hc and h["asset_cat"] not in ("STIV", "RA")], key=lambda h: -h["pct"])
        add("n_new", "New positions during the quarter", len(new), str(len(new)), "computed from both filings")
        add("n_exited", "Positions exited during the quarter", len(gone), str(len(gone)), "computed from both filings")
        for i, h in enumerate(new[:3], 1):
            add(f"new{i}", f"New position: {display_name(h)} (weight at quarter end)", round(h["pct"], 2), f"{h['pct']:.2f}%", src_cur)
            facts[-1]["name"] = display_name(h)
        for i, h in enumerate(gone[:3], 1):
            add(f"exit{i}", f"Exited: {display_name(h)} (weight a quarter earlier)", round(h["pct"], 2), f"{h['pct']:.2f}%", f"N-PORT {prev.period}")
            facts[-1]["name"] = display_name(h)
        moves = []
        for k, h in hc.items():
            if k in hp and h["asset_cat"] not in ("STIV", "RA"):
                moves.append((h["pct"] - hp[k]["pct"], h))
        moves.sort(key=lambda m: -abs(m[0]))
        for i, (d, h) in enumerate(moves[:3], 1):
            add(f"move{i}", f"Weight change, {display_name(h)} (points)", round(d, 2), f"{d:+.2f} points", "computed from both filings")
            facts[-1]["name"] = display_name(h)
    return {"ticker": ticker, "fund": f["name"], "manager": f["manager"], "kind": f["kind"], "period": cur.period,
            "quarter": q, "facts": facts}
