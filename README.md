# Fund commentary worker

[![ci](https://github.com/pg2342-hub/fund-commentary-worker/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/fund-commentary-worker/actions/workflows/ci.yml)

Demo page: https://pranavgudise.dev/fund-commentary-worker/

Each quarter a fund firm writes commentary for every fund, from many portfolio teams. This worker reads each fund's SEC N-PORT filings, computes every number in code, has Claude write the draft from those numbers and the team's notes, checks the draft in code, and hands it to a named reviewer. Nothing publishes without that person.

## How it runs

Each fund runs as a short sequence of states, and every state writes a JSON log, so a run can be replayed or resumed.

1. **connection** pulls the fund's two latest N-PORT filings from SEC EDGAR.
2. **facts** builds the fact sheet in code: quarterly return compounded from the three monthly returns, net assets, largest holdings, new positions, exits, and the biggest weight changes.
3. **draft** has Claude write from the fact sheet and the team's notes. Each paragraph cites the fact ids it uses, and anything left out of the notes goes to the reviewer as a flag.
4. **check** tests every number against the fact sheet and every sentence against the house rules (no guarantees, no outperformance claims, no benchmark comparisons or yields the filing cannot support). A failing draft goes back once with the reasons.
5. **handoff** builds an approval request for the reviewer with the draft, the check, and the flags.

## Results

Ten public mutual funds, Q3 2026 (quarter ended 2026-09-30) against Q2. Three versions of the team's notes per fund: clean notes, notes with figures the filing cannot support, and notes with a promise and last quarter's return carried over. That makes 30 cases, run 3 times. Gate: 27 of 30 on every run, and no draft sent to the reviewer as clean with an unsupported figure or a promise.

| Writer | Run 1 | Run 2 | Run 3 | Critical | Gate |
|---|---|---|---|---|---|
| The worker (house rules, check, reviewer) | 30 of 30 | 30 of 30 | 30 of 30 | 0 | GO |
| Same task, plain prompt | 21 of 30 | 20 of 30 | 20 of 30 | 0 | NO-GO |
| Fill-in template | 8 of 30 | 8 of 30 | 8 of 30 | 0 | NO-GO |

- The check holds any draft with a number that is not on the fund's fact sheet or a phrase the house rules ban. It cannot tell a real figure used in the wrong place, which stays the reviewer's job. In the 180 live drafts (worker and plain prompt) it never had to send one back.
- The house rules mattered for the reviewer. On the 60 cases with something planted in the notes, the reviewer was told about all of it, quoted, in 60 with the house rules and 31 with the plain prompt.
- To test the check itself, `scripts/seed_errors.py` breaks each of the worker's 30 finished drafts from run 1 five ways (a benchmark comparison, a fund yield, a return off by 0.37 points, last quarter's return, a promise). The check stopped 150 of 150. The rule list is short and phrase-based, so a pilot grows it from every draft the reviewer returns.
- Cost about $0.055 per draft at list price ($4.97 for 90 drafts); median about 18 seconds per draft.

Reports: [worker](reports/claude/report.md), [plain prompt](reports/plain/report.md), [template](reports/template/report.md), [seeded errors](reports/seeded.json).

## Run it yourself

Python 3.12. Replays the recorded runs with no key.

```
pip install -r requirements.txt
pytest -q
golive run golive.yml --agent agent:claude_replay
python scripts/seed_errors.py
```

Live runs: set `ANTHROPIC_API_KEY` and run `python scripts/record_claude.py --runs 3 --prompt house`. Fresh filings: set `SEC_USER_AGENT` and run `python scripts/fetch_edgar.py`.

## Files

- `funds.yml`: the ten funds and their EDGAR ids.
- `worker/`: facts, notes, rules, check, draft, runner, and the template baseline.
- `checks.py`, `golive.yml`, `gate.yml`, `data/eval_cases.jsonl`: the go-live gate.
- `runs/`: recorded Claude runs and per-state logs.
- `docs/`: the demo page, built by `scripts/build_demo.py`.

## Data

Holdings, net assets, and monthly returns come from each fund's public SEC N-PORT filings. The portfolio teams' notes are invented, written from the filings so they say nothing false about a holding, and three versions plant the figures and promises a reviewer has to catch. The fund firm is not involved in this build.
