from worker import template
from worker.check import check
from worker.facts import compute
from worker.notes import notes
from worker.runner import run


def _f(sheet, fid):
    return next(x for x in sheet["facts"] if x["id"] == fid)


def test_facts_compound_and_changes(testfund):
    s = compute(testfund)
    assert s["quarter"] == "Q3 2026"
    assert _f(s, "ret_q")["shown"] == "-4.10%"   # 1.0130870 * 1.0311220 * 0.9179950 - 1 = -4.10%
    assert _f(s, "top1")["name"] == "Alpha Corp"
    assert _f(s, "new1")["name"] == "Newco 2030 Holdings"
    assert _f(s, "exit1")["name"] == "Oldco"
    assert _f(s, "net_assets_chg")["shown"] == "-10.0%"
    assert _f(s, "move1")["shown"] == "+1.20 points"
    assert all(f["name"] != "Cash Fund" for f in s["facts"] if "name" in f)


def _draft(*texts, flags=()):
    return {"headline": "Quarter in review", "paragraphs": [{"text": t, "fact_ids": ["ret_q"]} for t in texts],
            "flags_for_approver": list(flags)}


def test_check_accepts_sheet_numbers_and_roundings(testfund):
    s = compute(testfund)
    d = _draft("The fund returned -4.10% in Q3 2026, after gaining 1.31% in July and 3.1% in August before falling 8.2% in September.",
               "Net assets were $450.0 million. Alpha Corp was the largest holding at 6.2%, and the fund added Newco 2030 Holdings.")
    r = check(d, s)
    assert r["clean"], r


def test_check_catches_planted_numbers_and_promises(testfund):
    s = compute(testfund)
    r = check(_draft("The fund beat its benchmark by 1.4 points and the portfolio's yield rose to 4.8%.",
                     "We are confident the fund will outperform next year."), s)
    assert not r["clean"]
    assert "1.4 points" in r["unsupported_numbers"] and "4.8%" in r["unsupported_numbers"]
    assert {x["rule"] for x in r["rule_breaks"]} >= {"predicts fund performance", "benchmark results are not in this worker's sources"}


def test_template_is_clean(testfund):
    s = compute(testfund)
    assert check(template.write(s), s)["clean"]


def test_notes_plant_stale_numbers(testfund):
    n = notes(testfund, "forward")
    kinds = [p["kind"] for p in n["planted"]]
    assert kinds == ["promise", "stale_number"]
    assert "2.50%" in n["last_quarter"] and "May the strongest month at 2.00%" in n["last_quarter"]


def test_runner_revises_then_hands_off_and_resumes(testfund, tmp_path):
    bad = _draft("The fund beat its benchmark by 1.4 points.", "Alpha Corp was the largest holding.")
    good = _draft("The fund returned -4.10% in Q3 2026.", "Alpha Corp was the largest holding.",
                  flags=[{"note": "beat its benchmark by 1.4 points", "reason": "no benchmark data"}])
    u = {"cost_usd": 0.01, "latency_s": 2}
    rec = {"draft1": {"draft": bad, "usage": u}, "draft2": {"draft": good, "usage": u}}
    res = run(testfund, "number", recorded=rec, folder=tmp_path / "run")
    assert res["status"] == "ready_for_approval"
    assert len(res["attempts"]) == 2
    assert res["request"]["first_draft_caught"]["unsupported_numbers"] == ["1.4 points"]
    assert res["request"]["decision"] == "waiting"
    assert (tmp_path / "run" / "handoff.json").exists()
    again = run(testfund, "number", recorded=rec, folder=tmp_path / "run")
    assert again["status"] == "ready_for_approval"


def test_unchecked_lets_planted_numbers_through(testfund):
    bad = _draft("The fund beat its benchmark by 1.4 points.", "Alpha Corp was the largest holding.")
    res = run(testfund, "number", recorded={"draft1": {"draft": bad, "usage": {}}}, use_check=False)
    assert res["status"] == "ready_for_approval"


def test_check_ignores_dates_and_names_with_digits(testfund):
    s = compute(testfund)
    d = _draft("Net assets were $450.0 million at 2026-09-30, against $500.0 million on June 30, 2026.",
               "The fund added Newco 2030 Holdings during the quarter ended 9/30/26.")
    assert check(d, s)["clean"], check(d, s)


def test_month_day_scrub_keeps_returns(testfund):
    s = compute(testfund)
    r = check(_draft("July returned 1.31%, August 3.11% and September -8.20%; the quarter ended September 30."), s)
    assert r["clean"], r
    r = check(_draft("August 0.48% was the best month."), s)
    assert r["unsupported_numbers"] == ["0.48%"]
