"""
Numbers for stat posters and charts, taken only from research evidence.

``find_figures`` scans the verbatim text of the pages research actually read
(``research["evidence"]``) for percentages, multipliers and amounts, and
returns each with the sentence it came from and the source. Nothing here is
generated: if the evidence has no numbers, the list is empty and the user
types their own values (shown on the poster as "Source: your data").
"""

import re
from typing import Any

_NUMBER = re.compile(
    r"""
    (?P<value>
        (?:[$€£₹]\s?)?                      # currency
        (?<![\w.,])\d+(?:[,.]\d+)*(?![\d])  # 1,234.5 (whole number only)
        \s?
        (?:%|percent|x\b|×|times\b|
           (?:million|billion|thousand|bn|m|k)\b)?
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)
# Sentence ends: . ! ? followed by space/end (not the dot in "4.2"), or a newline.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
YEAR = re.compile(r"^(19|20)\d{2}$")


def _number(value: str) -> float | None:
    digits = re.sub(r"[^\d.]", "", value.replace(",", ""))
    try:
        return float(digits)
    except ValueError:
        return None


def _unit(value: str) -> str:
    v = value.lower()
    if "%" in v or "percent" in v:
        return "%"
    if v.rstrip().endswith(("x", "×", "times")):
        return "x"
    for word in ("billion", "million", "thousand"):
        if word in v:
            return word
    if v[:1] in "$€£₹":
        return v[:1]
    return ""


def find_figures(evidence: list[dict[str, Any]], limit: int = 12) -> list[dict[str, Any]]:
    figures: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for source in evidence or []:
        text = str(source.get("text") or "")
        for sentence in _SENTENCE_END.split(text):
            sentence = " ".join(sentence.split())
            if len(sentence) < 12:
                continue
            for match in _NUMBER.finditer(sentence):
                raw = match.group("value").strip()
                unit = _unit(raw)
                number = _number(raw)
                if number is None:
                    continue
                # plain small integers and years are rarely meaningful figures
                if not unit and (YEAR.match(raw) or number < 10):
                    continue
                key = (raw, sentence)
                if key in seen:
                    continue
                seen.add(key)
                figures.append({
                    "value": raw,
                    "number": number,
                    "unit": unit,
                    "sentence": sentence[:300],
                    "url": source.get("url", ""),
                    "domain": source.get("domain", ""),
                    "title": source.get("title", ""),
                })
                if len(figures) >= limit:
                    return figures
    return figures


def figure_is_in_evidence(value: str, evidence: list[dict[str, Any]]) -> bool:
    """True when ``value`` appears verbatim in one of the sources."""

    needle = " ".join(str(value).split())
    return bool(needle) and any(needle in " ".join(str(s.get("text", "")).split()) for s in evidence or [])
