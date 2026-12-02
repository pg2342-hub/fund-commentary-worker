"""The Connection: pull each fund's two latest N-PORT filings from SEC EDGAR.

    python scripts/fetch_edgar.py

Writes data/nport/<TICKER>/<period>.xml (the filing's primary_doc.xml). N-PORT is filed quarterly
and made public about 60 days after quarter end, so the latest public quarter is the one this worker reports on.
SEC asks automated clients to identify themselves; set SEC_USER_AGENT to a name and contact email.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
UA = os.environ.get("SEC_USER_AGENT", "fund-commentary-worker github.com/pg2342-hub/fund-commentary-worker")


def get(url: str) -> bytes:
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as exc:  # SEC throttles at 10 requests a second; back off and retry
            err = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{url}: {err}")


def filings(cik: int, series: str, n: int = 2) -> list[tuple[str, bytes]]:
    """A trust files one N-PORT per series. Walk the trust's N-PORT filings, newest first, and keep this series' two latest."""
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    recent = sub["filings"]["recent"]
    rows = [(recent["reportDate"][i], recent["accessionNumber"][i], recent["primaryDocument"][i])
            for i, form in enumerate(recent["form"]) if form == "NPORT-P"]
    rows.sort(reverse=True)
    out: list[tuple[str, bytes]] = []
    periods = sorted({r[0] for r in rows}, reverse=True)
    for period in periods:
        for _, acc, _doc in [r for r in rows if r[0] == period]:
            xml = get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/primary_doc.xml")
            time.sleep(0.15)
            if f"<seriesId>{series}</seriesId>".encode() in xml:
                out.append((period, xml))
                break
        if len(out) == n:
            break
    return out


def main() -> None:
    funds = yaml.safe_load((ROOT / "funds.yml").read_text())["funds"]
    for f in funds:
        folder = ROOT / "data" / "nport" / f["ticker"]
        folder.mkdir(parents=True, exist_ok=True)
        found = filings(f["cik"], f["series"])
        if len(found) < 2:
            raise RuntimeError(f"{f['ticker']}: found {len(found)} N-PORT filings")
        for _, xml in found:
            period = re.search(rb"<repPdDate>([0-9-]+)</repPdDate>", xml).group(1).decode()
            (folder / f"{period}.xml").write_bytes(xml)
            print(f["ticker"], period, len(xml), "bytes")
    return None


if __name__ == "__main__":
    sys.exit(main())
