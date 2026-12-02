import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from worker import facts  # noqa: E402

NS = "http://www.sec.gov/edgar/nport"


def _xml(period, net, rets, holdings):
    secs = "".join(
        f"<invstOrSec><name>{n}</name><title>{n} COM</title><cusip>{c}</cusip><identifiers><isin value=\"US{c}0\"/></identifiers>"
        f"<balance>1</balance><units>NS</units><curCd>USD</curCd><valUSD>{p * net / 100:.2f}</valUSD><pctVal>{p}</pctVal>"
        f"<payoffProfile>Long</payoffProfile><assetCat>{cat}</assetCat><issuerCat>CORP</issuerCat><invCountry>{cty}</invCountry></invstOrSec>"
        for n, c, p, cat, cty in holdings)
    r = "".join(f'<monthlyTotReturn classId="{k}" rtn1="{a}" rtn2="{b}" rtn3="{c}"/>' for k, (a, b, c) in rets.items())
    return (f'<?xml version="1.0"?><edgarSubmission xmlns="{NS}"><headerData/><formData>'
            f"<genInfo><seriesName>Test Fund</seriesName><repPdEnd>{period}</repPdEnd><repPdDate>{period}</repPdDate></genInfo>"
            f"<fundInfo><totAssets>{net}</totAssets><netAssets>{net}</netAssets><returnInfo><monthlyTotReturns>{r}</monthlyTotReturns></returnInfo></fundInfo>"
            f"<invstOrSecs>{secs}</invstOrSecs></formData></edgarSubmission>")


@pytest.fixture()
def testfund(tmp_path, monkeypatch):
    d = tmp_path / "TESTX"
    d.mkdir()
    (d / "2026-06-30.xml").write_text(_xml("2026-06-30", 500_000_000, {"C1": (1.0, 2.0, -0.5)}, [
        ("ALPHA CORP", "111111111", 5.0, "EC", "US"), ("BETA INC", "222222222", 4.0, "EC", "US"),
        ("GAMMA PLC", "333333333", 3.0, "EC", "GB"), ("OLDCO", "444444444", 2.5, "EC", "US"),
        ("CASH FUND", "555555555", 1.0, "STIV", "US")]))
    (d / "2026-09-30.xml").write_text(_xml("2026-09-30", 450_000_000, {"C1": (1.30870000, 3.11220000, -8.20050000)}, [
        ("ALPHA CORP", "111111111", 6.2, "EC", "US"), ("BETA INC", "222222222", 3.1, "EC", "US"),
        ("GAMMA PLC", "333333333", 3.0, "EC", "GB"), ("NEWCO 2030 HOLDINGS", "666666666", 2.75, "EC", "US"),
        ("CASH FUND", "555555555", 1.5, "STIV", "US")]))
    monkeypatch.setattr(facts, "NPORT", tmp_path)
    monkeypatch.setattr(facts, "funds", lambda: [{"ticker": "TESTX", "name": "Test Growth Fund", "manager": "Test Advisers",
                                                   "kind": "equity", "cik": 1, "series": "S1", "class": "C1"}])
    return "TESTX"
