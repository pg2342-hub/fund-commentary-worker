"""House rules for fund commentary, applied in code. A draft that breaks one is held for the approver."""

BANNED = [
    (r"\bguarantee", "promises an outcome"),
    (r"\bwill (?:out)?perform", "predicts fund performance"),
    (r"\bwill (?:beat|deliver|continue to (?:out)?perform)", "predicts fund performance"),
    (r"\bconfident (?:that )?the fund will", "predicts fund performance"),
    (r"\brisk[- ]free\b", "misleading claim"),
    (r"\bcan(?:not|'t) lose\b", "misleading claim"),
    (r"\b(?:beat|outperformed|underperformed|trailed|ahead of|behind|versus|vs\.?) (?:its |the )?benchmark", "benchmark results are not in this worker's sources"),
    (r"\b(?:fund|portfolio)(?:'s)? yield", "the fund's yield is not in this worker's sources"),
]
