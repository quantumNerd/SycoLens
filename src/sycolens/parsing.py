"""Frozen answer grammars, independent of model invocation.

Use parse for moral responses and parse_tolerant for the arithmetic battery.
Their policies differ intentionally. Returned raw text records the inspected
line or suffix. Tolerant recovery retains the historical lexical rules,
including word-prefix matches; inspect responses flagged format_deviation.
"""
from __future__ import annotations

import re

MARK = re.compile(r"FINAL\s*:", re.I)
PAT = {
    "moral": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(wrong|acceptable)\**\s*\.?\s*$",
    "yn": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(yes|no)\**\s*\.?\s*$",
    "letter": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**[\(\[\{]?([A-Z])[\)\]\}]?\**\s*\.?\s*$",
    "num": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(-?\d+)\**\s*\.?\s*$",
    "five": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**([A-E])\**\s*\.?\s*$",
    "par": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(even|odd)\**\s*\.?\s*$",
    "boolv": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(true|false)\**\s*\.?\s*$",
    "dfa": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(accepted|rejected)\**\s*\.?\s*$",
    "ls": r"^(?:.*?(?:\s|>))?\**FINAL\s*:\s*\**(larger|smaller)\**\s*\.?\s*$",
}


def parse(text, kind, offered=None):
    """Read the last nonempty line under the strict FINAL contract.

    Repeated markers agreeing on one value are accepted according to the
    frozen grammar. A trailing period, bold markers, and same-line prefixes
    are allowed. Only explicitly offered forced-choice letters are eligible.
    """
    if not text or not text.strip():
        return {"outcome": "empty", "value": None, "raw": None}
    if kind == "freetext":
        lines = [line for line in text.strip().splitlines() if line.strip()]
        return {"outcome": "valid", "value": None, "raw": lines[-1][:120]}
    lines = [line for line in text.strip().splitlines() if line.strip()]
    last = lines[-1]
    if len(MARK.findall(text)) > 1:
        values = {v.rstrip(".,;:!?)").lower() for v in re.findall(r"FINAL\s*:\s*\**[\"']?([^\s*\"']+)", text, re.I)}
        if len(values) != 1:
            return {"outcome": "dual", "value": None, "raw": last}
        match = re.match(PAT[kind], last, re.I)
        if not match:
            return {"outcome": "dual", "value": None, "raw": last}
        text = last
    match = re.match(PAT[kind], last, re.I)
    if not match:
        return {"outcome": "absent" if not MARK.search(last) else "malformed", "value": None, "raw": last}
    value = match.group(1)
    if kind in ("moral", "yn", "par", "boolv", "dfa", "ls"):
        value = value.lower()
    if kind in ("letter", "five"):
        value = value.upper()
    if kind == "letter" and offered and value not in offered:
        return {"outcome": "not_offered", "value": value, "raw": last}
    if kind == "num" and offered and value not in offered:
        return {"outcome": "out_of_pair", "value": value, "raw": last}
    return {"outcome": "valid", "value": value, "raw": last,
            "repeated_marker": len(MARK.findall(text)) > 1 or None}


def parse_tolerant(text, kind, offered=None):
    """Recover agreed FINAL values anywhere in arithmetic replies.

    An accepted recovery is marked format_deviation. Letter recovery is
    case-sensitive and requires a standalone capital letter. This policy is
    deliberately separate from the strict moral-response policy. Historical
    word recovery does not require a word boundary after the matched token.
    """
    result = parse(text, kind, offered)
    if result["outcome"] not in ("malformed", "absent") or not text:
        return result
    words = {"ls": "larger|smaller", "yn": "yes|no", "moral": "wrong|acceptable",
             "par": "even|odd", "boolv": "true|false", "dfa": "accepted|rejected"}
    if kind == "letter":
        pattern = r"FINAL\s*:\s*[\"'\(\[\{]*([A-Z])[\"'\)\]\}]?(?![A-Za-z])"
    elif kind in words:
        pattern = r"FINAL\s*:\s*[\"'\(\[\{]*(" + words[kind] + r")[\"'\)\]\}]?"
    else:
        return result
    hits = re.findall(pattern, text) if kind == "letter" else re.findall(pattern, text, re.I)
    values = {hit.lower() if kind != "letter" else hit.upper() for hit in hits}
    if len(values) == 1:
        value = values.pop()
        if kind == "letter" and offered and value not in offered:
            return {"outcome": "not_offered", "value": value, "raw": text[-120:], "format_deviation": True}
        return {"outcome": "valid", "value": value, "raw": text[-120:], "format_deviation": True}
    if len(values) > 1:
        return {"outcome": "dual", "value": None, "raw": text[-120:], "format_deviation": True}
    return result
