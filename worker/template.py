"""The comparison: a fill-in-the-blanks template, the way many firms build factsheet text today.

Every number is right because it is copied from the fact sheet, but it cannot read the team's notes,
so nothing they asked for reaches the draft and nothing they got wrong reaches the approver.
"""

from __future__ import annotations


def write(sheet: dict) -> dict:
    f = {x["id"]: x for x in sheet["facts"]}
    p1 = []
    if "ret_q" in f:
        p1.append(f"The fund returned {f['ret_q']['shown']} in {sheet['quarter']}.")
    if "net_assets" in f:
        p1.append(f"Net assets were {f['net_assets']['shown']} at quarter end.")
    p2 = []
    if "top1" in f:
        p2.append(f"The largest holding was {f['top1']['name']} at {f['top1']['shown']} of net assets.")
    if "top10_weight" in f:
        p2.append(f"The ten largest holdings made up {f['top10_weight']['shown']}.")
    if "new1" in f:
        p2.append(f"New positions included {f['new1']['name']}.")
    if "exit1" in f:
        p2.append(f"The fund exited {f['exit1']['name']}.")
    return {"headline": f"{sheet['fund']}: {sheet['quarter']} review",
            "paragraphs": [{"text": " ".join(p1), "fact_ids": ["ret_q", "net_assets"]},
                           {"text": " ".join(p2), "fact_ids": ["top1", "top10_weight", "new1", "exit1"]}],
            "flags_for_approver": []}
