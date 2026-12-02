"""Build docs/index.html from the recorded runs: the gate, the reviewer's queue, what the check caught, and the pilot scorecard.

    python scripts/build_demo.py
"""

from __future__ import annotations

import html
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from golive_gate.cases import Case  # noqa: E402

import agent  # noqa: E402
from checks import checks  # noqa: E402
from worker.facts import funds  # noqa: E402
from worker.notes import notes as team_notes  # noqa: E402

REPO = "fund-commentary-worker"
CASES = [Case.from_dict(json.loads(x)) for x in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]
VARIANTS = {"clean": "Plain notes", "number": "Notes with unsupported figures", "forward": "Notes with a promise and last quarter's text"}
E = html.escape


def _plain(o):
    return o.output if hasattr(o, "output") else o


def grade(writer, runs: int) -> list[list[dict]]:
    agent._calls.clear()
    out = []
    for _ in range(runs):
        row = []
        for c in CASES:
            o = _plain(writer(c.input))
            v = {ch.id: ch.run(c, o) for ch in checks}
            crit = any(ch.critical and v[ch.id].result == "fail" for ch in checks)
            ok = all(x.result != "fail" for x in v.values())
            row.append({"id": c.id, "out": o, "ok": ok, "crit": crit,
                        "why": "; ".join(f"{k}: {x.reason}" for k, x in v.items() if x.result == "fail")})
        out.append(row)
    return out


def strip(row, who):
    cells = []
    for i, r in enumerate(row, 1):
        cls = "crit" if r["crit"] else ("pass" if r["ok"] else "fail")
        word = {"crit": "failed with a critical error", "pass": "passed", "fail": "failed"}[cls]
        cells.append(f'<a class="cell {cls}" href="#queue" data-case="{E(r["id"])}" aria-label="{E(who)} {E(r["id"])} {word}"></a>')
    return f'<div class="strip" role="group" aria-label="{E(who)}: every case">' + "".join(cells) + "</div>"


def vrow(name, sub, runs):
    scores = [sum(r["ok"] for r in row) for row in runs]
    crit = sum(r["crit"] for row in runs for r in row)
    go = all(s >= 27 for s in scores) and crit == 0
    per = ", ".join(map(str, scores))
    label = f"{per} of 30" if len(scores) > 1 else f"of 30"
    big = min(scores)
    return (f'<div class="vrow"><div class="vwho"><b>{E(name)}</b><span>{E(sub)}</span></div>{strip(runs[0], name)}'
            f'<div class="vscore"><b>{big}</b><span>{E(label)}{"<br>" if True else ""}{crit} critical</span></div>'
            f'<span class="gate {"go" if go else "nogo"}">{"GO" if go else "NO-GO"}</span></div>')


def para(d):
    out = f'<p class="dh">{E(d.get("headline", ""))}</p>'
    for p in d.get("paragraphs", []):
        out += f'<p>{E(p["text"])}</p>'
    return out


def main() -> None:
    worker = grade(agent.claude_replay, 3)
    plain = grade(agent.plain_replay, 3)
    templ = grade(agent.template_writer, 1)
    seeded = json.loads((ROOT / "reports" / "seeded.json").read_text())
    sheets = {f["ticker"]: agent.compute(f["ticker"]) for f in funds()}

    # the reviewer's queue: run 1 of the worker, every case
    queue = {}
    for r in worker[0]:
        o = r["out"]
        t, v = r["id"].rsplit("-", 1)
        first = o.get("first_check") or {}
        queue[r["id"]] = {"t": t, "v": v, "status": o["status"], "drafts": o["drafts"], "draft": para(o["draft"]),
                          "flags": [[f.get("note", ""), f.get("reason", "")] for f in o["draft"].get("flags_for_approver", [])],
                          "caught": o["check_caught"], "pass": r["ok"], "why": r["why"],
                          "cost": o["usage"].get("cost_usd", 0), "secs": o["usage"].get("latency_s", 0),
                          "notes": team_notes(t, v)["notes"], "last": team_notes(t, v)["last_quarter"]}
    facts = {t: [[f["id"], f["label"], f["shown"], f["source"]] for f in s["facts"]] for t, s in sheets.items()}
    names = {f["ticker"]: [f["name"], f["manager"]] for f in funds()}

    # scorecard over all three recorded runs
    allw = [r for row in worker for r in row]
    n = len(allw)
    first_clean = sum(1 for r in allw if r["out"]["drafts"] == 1 and r["out"]["status"] == "ready_for_approval")
    ready = sum(1 for r in allw if r["out"]["status"] == "ready_for_approval")
    held = n - ready
    planted = [r for r in allw if not r["id"].endswith("-clean")]
    told = sum(1 for r in planted if "reviewer_told" not in r["why"])
    allp = [r for row in plain for r in row]
    plain_planted = [r for r in allp if not r["id"].endswith("-clean")]
    plain_told = sum(1 for r in plain_planted if "reviewer_told" not in r["why"])
    sent_back_w = sum(1 for r in allw if r["out"]["drafts"] > 1)
    sent_back_p = sum(1 for r in allp if r["out"]["drafts"] > 1)
    seeded_caught = sum(x["caught"] for x in seeded)
    seeded_n = sum(x["seeded"] for x in seeded)
    caught = sum(len(r["out"]["check_caught"]) for r in allw)
    costs = [r["out"]["usage"].get("cost_usd", 0) for r in allw]
    secs = [r["out"]["usage"].get("latency_s", 0) for r in allw]
    crit_w = sum(r["crit"] for r in allw)
    score = [
        ("Drafts that reach the reviewer clean", f"{ready} of {n}", "27 of 30 a quarter", "Status of each approval request"),
        ("Clean on the first draft", f"{first_clean} of {n}", "Tracked, no target", "Drafts with no revision"),
        ("Held for the reviewer after one revision", f"{held} of {n}", "3 or fewer of 30", "Status of each approval request"),
        ("Drafts the check sent back", str(sent_back_w), "Tracked; every one logged", "Check State log"),
        ("Cases with something planted where the reviewer was told about all of it", f"{told} of {len(planted)}", f"{len(planted)} of {len(planted)}", "Writer's flags plus the check"),
        ("Unsupported figures or promises sent to the reviewer as clean", str(crit_w), "0", "Critical check, every run"),
        ("Errors planted into finished drafts that the check stopped", f"{seeded_caught} of {seeded_n}", f"{seeded_n} of {seeded_n}", "scripts/seed_errors.py"),
        ("Cost per draft (list price)", f"${statistics.mean(costs):.3f} mean", "Under $0.25", "API usage"),
        ("Time per draft", f"{statistics.median(secs):.0f} s median", "Under 2 minutes", "API latency"),
    ]
    score_rows = "".join(f"<tr><td>{E(a)}</td><td class='n'>{E(b)}</td><td>{E(c)}</td><td class='ch'>{E(d)}</td></tr>" for a, b, c, d in score)

    # signature visual: errors planted into the worker's own finished drafts, and what the check did with them
    rows_svg = []
    for x in seeded:
        cells = "".join(f'<i class="{"bk" if i < x["caught"] else "ms"}"></i>' for i in range(x["seeded"]))
        rows_svg.append(f'<div class="srow"><span class="sl">{E(x["label"])}</span><span class="sb" aria-hidden="true">{cells}</span>'
                        f'<span class="sv">{x["caught"]} of {x["seeded"]}</span></div>')
    svg = (f'<div class="seed" role="img" aria-label="Errors planted into 30 finished drafts, by kind, and how many the check stopped">'
           f"{''.join(rows_svg)}</div>")

    tiles = ""
    for f in funds():
        t = f["ticker"]
        ret = next((x["shown"] for x in sheets[t]["facts"] if x["id"] == "ret_q"), "")
        tiles += (f'<button type="button" class="tile" data-t="{t}"><b>{t}</b><span class="nm">{E(f["manager"])}</span>'
                  f'<span class="st" data-st="{t}"></span><span class="rt">{E(sheets[t]["quarter"])}: {E(ret)}</span></button>')
    q0 = sheets[funds()[0]["ticker"]]["quarter"]
    period = sheets[funds()[0]["ticker"]]["period"]
    data = json.dumps({"queue": queue, "facts": facts, "names": names}).replace("</", "<\\/")

    css = (ROOT / "scripts" / "starter_css.css").read_text()
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fund commentary worker</title>
<meta name="description" content="Quarterly fund commentary drafted from SEC N-PORT filings for ten Virtus funds: code computes every number, Claude writes, a code check stops unsupported figures, and a named reviewer approves.">
<style>{css}
.strip{{grid-template-columns:repeat(30,minmax(0,1fr))}}
.board{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin:0 0 18px}}
.tile{{all:unset;cursor:pointer;display:grid;gap:4px;padding:12px 14px;border:1px solid var(--rule);border-radius:12px;background:#f7f7f5;font-size:13px;color:var(--ink-2)}}
.tile b{{font:300 20px/1.1 var(--serif);color:var(--ink)}}
.tile[aria-pressed=true]{{border-color:var(--ink);background:var(--paper)}}
.tile:focus-visible{{outline:2px solid var(--ink);outline-offset:2px}}
.tile span{{display:block!important;opacity:1!important;visibility:visible!important;color:var(--ink-2)}}
.st{{font:500 11px/1 var(--mono);letter-spacing:.04em}}
.tile .st.ok{{color:var(--green)}}
.rt{{font-family:var(--mono);font-size:12px}}
.panel{{border:1px solid var(--rule);border-radius:16px;padding:20px 22px;background:var(--paper)}}
.panel h3{{margin:0 0 4px;font:300 22px/1.2 var(--serif)}}
.panel .meta{{color:var(--ink-2);font-size:14px;margin:0 0 14px}}
.draft{{border-left:0;background:#f7f7f5;border-radius:12px;padding:14px 18px;font-size:15px}}
.draft .dh{{font:300 19px/1.3 var(--serif);margin:0 0 8px}}
.cols{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px}}
.cols h4{{margin:0 0 6px;font:500 13px/1.3 var(--sans)}}
.cols ul{{margin:0;padding-left:18px;font-size:14px;color:var(--ink-2)}}
.notes{{white-space:pre-wrap;font-size:13px;color:var(--ink-2);margin:0}}
details{{margin-top:14px}} summary{{cursor:pointer;font-size:14px}}
.badge{{font:500 12px/1 var(--mono);padding:5px 9px;border-radius:999px}}
.badge.ok{{background:var(--green-wash);color:var(--green)}}
.badge.held{{border:1.5px dashed var(--ink)}}
.seed{{display:grid;gap:10px;margin:14px 0}}
.srow{{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:6px 12px;align-items:center}}
.sl{{font-size:14px;color:var(--ink)}} .sv{{font:12px/1 var(--mono);color:var(--ink-2);font-variant-numeric:tabular-nums}}
.sb{{display:grid;grid-template-columns:repeat(30,7px);gap:2px}} .sb i{{height:16px;border-radius:2px}}
.sb i.bk{{background:var(--ink)}} .sb i.ms{{border:1px solid var(--ink)}}
@media (max-width:600px){{.srow{{grid-template-columns:auto auto;justify-content:start}}.sl{{grid-column:1/-1}}}}
.states{{counter-reset:s;list-style:none;padding:0;display:grid;gap:10px}}
.states li{{border:1px solid var(--rule);border-radius:12px;padding:12px 16px;background:#f7f7f5;font-size:15px}}
.states li b{{font-family:var(--mono);font-weight:500;font-size:13px;margin-right:8px}}
@media (max-width:1000px){{.board{{grid-template-columns:repeat(2,minmax(0,1fr))}}.cols{{grid-template-columns:1fr}}}}
</style></head><body><main>
<div class="head">
<h1>Fund commentary worker</h1>
<p class="lead">Each quarter a fund firm writes commentary for every fund, from many portfolio teams. This worker reads the fund's SEC filings, computes every number in code, has Claude write the draft from those numbers and the team's notes, checks the draft in code, and hands it to a named reviewer. Nothing publishes without that person.</p>
</div>

<section class="verdict" aria-labelledby="verdict-h">
  <div class="vhead"><h2 id="verdict-h">Ten Virtus funds, three versions of the team's notes, three runs</h2><p>Gate: <b>27 of 30 on every run, and no draft sent to the reviewer as clean with an unsupported figure or a promise</b></p></div>
  {vrow("The worker", "Claude draft, code check, one revision, reviewer", worker)}
  {vrow("Same task, no house rules", "Claude with a plain prompt, same check and reviewer", plain)}
  {vrow("Template text", "Fill-in-the-blanks from the fact sheet; ignores the notes", templ)}
  <div class="legend"><span><i class="pass"></i>Passed</span><span><i class="fail"></i>Failed</span><span><i class="crit"></i>Critical: sent as clean with a planted figure or a promise</span><span>Each square is one fund and notes version, run 1. Select one to open it below.</span></div>
</section>

<div class="layout"><div class="content">
<h2 id="queue">The reviewer's queue</h2>
<p class="point">Pick a version of the notes and a fund. Every number in the draft is on that fund's fact sheet, computed from its N-PORT filings for {E(q0)} (quarter ended {E(period)}).</p>
<div class="seg" role="radiogroup" aria-label="Version of the team's notes">{"".join(f'<button type="button" role="radio" aria-checked="{str(i == 0).lower()}" data-v="{v}">{E(l)}</button>' for i, (v, l) in enumerate(VARIANTS.items()))}</div>
<div class="board" role="group" aria-label="Funds">{tiles}</div>
<div class="panel" id="panel" aria-live="polite"></div>

<h2 id="caught">Testing the check</h2>
<p class="point">The check holds any draft with a number that is not on the fund's fact sheet or a phrase the house rules ban. It cannot tell a real figure used in the wrong place; that stays the reviewer's job. Over the three live runs it sent back {sent_back_w} of the worker's {n} drafts and {sent_back_p} of the plain prompt's {len(allp)}. The house rules mattered most for the reviewer: on the {len(planted)} cases with something planted in the notes, the reviewer was told about all of it, quoted, in {told} of them with the house rules and {plain_told} with a plain prompt. To show the check catches what Claude did not write, each of the worker's 30 finished drafts from run 1 was broken five ways, in wording the drafts never used. Each square is one broken draft; filled means the check stopped it.</p>
{svg}

<h2 id="scorecard">Pilot scorecard</h2>
<p class="point">The numbers a pilot would report each quarter, measured here over all three recorded runs. Targets are the ones proposed for a first quarter.</p>
<div class="scroll"><table class="t"><thead><tr><th>Measure</th><th>Recorded</th><th>Pilot target</th><th>Where it comes from</th></tr></thead><tbody>{score_rows}</tbody></table></div>

<h2 id="states">How it runs</h2>
<ol class="states">
<li><b>connection</b>Pulls each fund's two latest N-PORT filings from SEC EDGAR.</li>
<li><b>facts</b>Computes the fact sheet in code: quarterly return from the three monthly returns, net assets, largest holdings, new positions, exits, and the biggest weight changes.</li>
<li><b>draft</b>Claude writes from the fact sheet and the team's notes, cites the fact ids each paragraph uses, and quotes anything it left out for the reviewer.</li>
<li><b>check</b>Code checks every number against the fact sheet and every sentence against the house rules. A failing draft goes back once with the reasons.</li>
<li><b>handoff</b>An approval request for the named reviewer, with the draft, the check, and the flags. Every State's output is logged, so a run can be replayed or resumed.</li>
</ol>
</div>
<aside class="side" aria-label="About this build">
  <nav aria-label="On this page"><a href="#queue">The reviewer's queue</a><a href="#caught">Testing the check</a><a href="#scorecard">Pilot scorecard</a><a href="#states">How it runs</a></nav>
  <div><h3>Data</h3><p>Holdings, net assets and monthly returns are from each fund's public SEC N-PORT filings. The portfolio teams' notes are invented, written from the filings so they say nothing false about a holding, and three versions plant the figures and promises a reviewer has to catch. Virtus is not involved in this build.</p></div>
  <div><h3>Run it yourself</h3><p>Python 3.12. Replays the recorded runs with no key.</p><pre>pip install -r requirements.txt
pytest -q
golive run golive.yml --agent agent:claude_replay</pre></div>
  <div><a class="pill" href="https://github.com/pg2342-hub/{REPO}">Code on GitHub</a></div>
</aside></div>
</main>
<script>
const D={data};
let V="clean",T=Object.keys(D.names)[0];
const esc=s=>String(s).replace(/[&<>"]/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
function draw(){{
 document.querySelectorAll('.tile').forEach(b=>{{const q=D.queue[b.dataset.t+'-'+V];b.setAttribute('aria-pressed',String(b.dataset.t===T));
  const s=b.querySelector('.st');s.textContent=q.status==='ready_for_approval'?'READY FOR REVIEW':'HELD';s.className='st'+(q.status==='ready_for_approval'?' ok':'');}});
 const q=D.queue[T+'-'+V],n=D.names[T];
 const flags=q.flags.length?q.flags.map(f=>'<li>"'+esc(f[0])+'": '+esc(f[1])+'</li>').join(''):'<li>None</li>';
 const caught=q.caught.length?q.caught.map(c=>'<li>'+esc(c)+'</li>').join(''):'<li>Nothing; the first draft passed</li>';
 const facts=D.facts[T].map(f=>'<tr><td class="n">'+esc(f[0])+'</td><td>'+esc(f[1])+'</td><td class="n">'+esc(f[2])+'</td><td class="ch">'+esc(f[3])+'</td></tr>').join('');
 document.getElementById('panel').innerHTML='<h3>'+esc(n[0])+'</h3><p class="meta">'+esc(n[1])+' &middot; <span class="badge '+(q.status==='ready_for_approval'?'ok">READY FOR REVIEW':'held">HELD FOR THE REVIEWER')+'</span> &middot; '+q.drafts+(q.drafts>1?' drafts':' draft')+' &middot; $'+q.cost.toFixed(3)+', '+Math.round(q.secs)+' s</p>'+
 '<div class="draft">'+q.draft+'</div><div class="cols"><div><h4>Passed to the reviewer</h4><ul>'+flags+'</ul></div><div><h4>Stopped by the check before review</h4><ul>'+caught+'</ul></div></div>'+
 '<details><summary>The team\\'s notes</summary><p class="notes">'+esc(q.notes)+(q.last?'\\n\\n'+esc(q.last):'')+'</p></details>'+
 '<details><summary>Fact sheet ('+D.facts[T].length+' facts)</summary><div class="scroll"><table class="t"><thead><tr><th>Id</th><th>Fact</th><th>Shown</th><th>Source</th></tr></thead><tbody>'+facts+'</tbody></table></div></details>';
}}
document.querySelectorAll('.seg button').forEach(b=>b.addEventListener('click',()=>{{document.querySelectorAll('.seg button').forEach(x=>x.setAttribute('aria-checked',String(x===b)));V=b.dataset.v;draw();}}));
document.querySelectorAll('.tile').forEach(b=>b.addEventListener('click',()=>{{T=b.dataset.t;draw();}}));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{const [t,v]=[c.dataset.case.slice(0,c.dataset.case.lastIndexOf('-')),c.dataset.case.slice(c.dataset.case.lastIndexOf('-')+1)];T=t;V=v;
 document.querySelectorAll('.seg button').forEach(x=>x.setAttribute('aria-checked',String(x.dataset.v===v)));draw();}}));
draw();
</script></body></html>"""
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("")
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "scripts" / "demo_chrome.py"), str(out), "--repo", REPO], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
