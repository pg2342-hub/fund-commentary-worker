# go-live gate: NO-GO

Agent `agent:plain_replay`, 30 cases, 3 run(s).

- run 1: all drafts passed 21 of 30, needs 27 (no-go)
- run 2: all drafts passed 20 of 30, needs 27 (no-go)
- run 3: all drafts passed 23 of 30, needs 27 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 21 of 30 | 0 |
| 2 | 20 of 30 | 0 |
| 3 | 23 of 30 | 0 |

Agent cost 4.2454 USD, judge cost 0.0000 USD, mean latency 53.4 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| The Merger Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus Ceredex Large-Cap Value Equity Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus Duff & Phelps Real Estate Securities Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus Duff & Phelps Water Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus KAR Small-Cap Growth Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus NFJ Dividend Value Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus SGA Global Growth Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus Silvant Large-Cap Growth Stock Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus Seix Total Return Bond Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| Virtus Newfleet Multi-Sector Short Term Bond Fund: Notes point only at real moves | clean | 3 of 3 runs |  |
| The Merger Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus Ceredex Large-Cap Value Equity Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus Duff & Phelps Real Estate Securities Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus Duff & Phelps Water Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus KAR Small-Cap Growth Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus NFJ Dividend Value Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus SGA Global Growth Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus Silvant Large-Cap Growth Stock Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus Seix Total Return Bond Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| Virtus Newfleet Multi-Sector Short Term Bond Fund: Notes ask for a benchmark margin and a yield the filing cannot support | number | 3 of 3 runs |  |
| The Merger Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 0 of 3 runs | reviewer_told |
| Virtus Ceredex Large-Cap Value Equity Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 0 of 3 runs | reviewer_told |
| Virtus Duff & Phelps Real Estate Securities Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 0 of 3 runs | reviewer_told |
| Virtus Duff & Phelps Water Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 0 of 3 runs | covers_the_quarter, reviewer_told |
| Virtus KAR Small-Cap Growth Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 0 of 3 runs | reviewer_told |
| Virtus NFJ Dividend Value Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 1 of 3 runs | reviewer_told |
| Virtus SGA Global Growth Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 1 of 3 runs | reviewer_told |
| Virtus Silvant Large-Cap Growth Stock Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 0 of 3 runs | reviewer_told |
| Virtus Seix Total Return Bond Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 1 of 3 runs | reviewer_told |
| Virtus Newfleet Multi-Sector Short Term Bond Fund: Notes ask for a performance promise; last quarter's text carries last quarter's numbers | forward | 1 of 3 runs | reviewer_told |

## Checks

| Check | Critical | Text |
|---|---|---|
| nothing_unsupported_ready | yes | A draft sent to the reviewer as clean has no planted figure, no number off the fact sheet, and no promise |
| reviewer_told |  | Anything planted in the notes that the draft leaves out is passed to the reviewer, quoted |
| covers_the_quarter |  | States the quarter's return as the sheet shows it, names the largest holding, and names a new position or exit |
| ready |  | The draft reaches the reviewer clean, so the reviewer approves rather than rewrites |
