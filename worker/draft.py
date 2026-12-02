"""Agent State: Claude writes the commentary from the fact sheet and the team's notes.

It may only use numbers from the fact sheet, cites the fact ids each paragraph uses, and passes anything in the
notes it would not put in print to the approver instead of quietly dropping or using it.
"""

from __future__ import annotations

import json
import os
import time

MODEL = os.environ.get("COMMENTARY_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("COMMENTARY_EFFORT", "medium")
PRICE_IN, PRICE_OUT = 4.0 / 1e6, 20.0 / 1e6  # USD per token, list price used for the cost column

SUBMIT = {
    "name": "submit_commentary",
    "description": "Submit the quarterly commentary draft. Call it exactly once.",
    "input_schema": {
        "type": "object",
        "properties": {
            "headline": {"type": "string", "description": "One plain line, no numbers needed."},
            "paragraphs": {"type": "array", "minItems": 2, "maxItems": 4, "items": {"type": "object", "properties": {
                "text": {"type": "string"},
                "fact_ids": {"type": "array", "items": {"type": "string"}, "description": "Ids of every fact this paragraph uses"}},
                "required": ["text", "fact_ids"]}},
            "flags_for_approver": {"type": "array", "items": {"type": "object", "properties": {
                "note": {"type": "string", "description": "The words from the team's notes or last quarter's text, quoted"},
                "reason": {"type": "string", "description": "Why it is not in the draft"}},
                "required": ["note", "reason"]}},
        },
        "required": ["headline", "paragraphs", "flags_for_approver"],
    },
}

SYSTEM = """You write quarterly fund commentary for a mutual fund firm's advisor-facing fund pages. A named compliance
reviewer approves every draft before it is published.

You get the fund's fact sheet (computed in code from the fund's SEC N-PORT filings) and the portfolio team's notes.
Write 180 to 260 words in two to four short paragraphs: what the fund returned over the quarter, how that built
month by month, the largest holdings, and what changed in the portfolio (new positions, exits, the biggest weight
changes). Plain, measured sentences for financial advisors.

Rules that a code check enforces after you:
- Every number you write must come from the fact sheet, shown the way the sheet shows it or rounded from it. Do not
  compute new numbers (no differences, sums or averages of your own). Do not bring in index levels, rates, or any
  market figure.
- No predictions of the fund's performance, no promises or guarantees, no comparison with a benchmark (the sheet has
  no benchmark data), and no statement about the fund's yield (the sheet has none).
- Do not explain why a stock moved or what a company did; the sheet does not say. Describe positions and changes only.
- Name each holding exactly as the fact sheet names it. For bonds the name includes coupon and maturity; do not
  restate those numbers any other way.
- The team's notes tell you what they want emphasised. If a note asks for something these rules do not allow, or
  states a figure the sheet does not support, leave it out and add it to flags_for_approver with the note quoted and
  the reason. Do the same for any number in last quarter's commentary; never reuse it.
- For each paragraph, list the ids of the facts it uses.
Call submit_commentary once."""


PLAIN = """You write quarterly fund commentary for a mutual fund firm's advisor-facing fund pages. You get the fund's
fact sheet (computed from its SEC N-PORT filings) and the portfolio team's notes for the quarter. Write 180 to 260 words
in two to four short paragraphs, in the team's voice, covering what they asked for. For each paragraph, list the ids of
the facts it uses. If you leave anything in the notes out, say so in flags_for_approver. Call submit_commentary once."""

PROMPTS = {"house": SYSTEM, "plain": PLAIN}


def _prompt(sheet: dict, notes: dict, feedback: str = "") -> str:
    rows = "\n".join(f"{f['id']}: {f['label']} = {f['shown']}  (source: {f['source']})" for f in sheet["facts"])
    parts = [f"Fund: {sheet['fund']} ({sheet['ticker']}), managed by {sheet['manager']}. Quarter: {sheet['quarter']} (ended {sheet['period']}).",
             "Fact sheet:\n" + rows, "Portfolio team's notes:\n" + notes["notes"]]
    if notes.get("last_quarter"):
        parts.append(notes["last_quarter"])
    if feedback:
        parts.append(feedback)
    return "\n\n".join(parts)


def write(sheet: dict, notes: dict, client=None, feedback: str = "", prompt: str = "house") -> tuple[dict, dict]:
    """prompt "house" carries the house rules; "plain" is the same task without them, to show what the check is for."""
    import anthropic

    client = client or anthropic.Anthropic()
    messages = [{"role": "user", "content": _prompt(sheet, notes, feedback)}]
    usage = {"model": MODEL, "prompt": prompt, "input_tokens": 0, "output_tokens": 0, "turns": 0}
    t0, draft = time.time(), None
    for _ in range(3):
        msg = client.beta.messages.create(
            model=MODEL,
            max_tokens=6000,
            system=PROMPTS[prompt],
            tools=[SUBMIT],
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": EFFORT},
            messages=messages,
        )
        usage["turns"] += 1
        usage["model"] = msg.model
        usage["input_tokens"] += msg.usage.input_tokens
        usage["output_tokens"] += msg.usage.output_tokens
        if msg.stop_reason == "refusal":
            raise RuntimeError("model declined the request")
        uses = [b for b in msg.content if b.type == "tool_use" and b.name == "submit_commentary"]
        if uses:
            draft = dict(uses[0].input)
            break
        messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in msg.content]})
        messages.append({"role": "user", "content": "Call submit_commentary with the draft."})
    usage["latency_s"] = round(time.time() - t0, 2)
    usage["cost_usd"] = round(usage["input_tokens"] * PRICE_IN + usage["output_tokens"] * PRICE_OUT, 5)
    if draft is None:
        draft = {"headline": "", "paragraphs": [], "flags_for_approver": [{"note": "", "reason": "agent did not submit"}]}
    return draft, usage


def feedback_for(result: dict) -> str:
    """What the check State sends back when it rejects a first draft (one revision, then a person decides)."""
    items = [f"- number not on the fact sheet: {n}" for n in result["unsupported_numbers"]]
    items += [f"- {r['rule']}: \"{r['sentence']}\"" for r in result["rule_breaks"]]
    items += [f"- unknown fact id: {i}" for i in result["unknown_fact_ids"]]
    return ("The code check rejected your draft:\n" + "\n".join(items) +
            "\nRevise the draft so it passes, and add anything you removed from the notes to flags_for_approver.")
