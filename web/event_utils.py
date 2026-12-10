"""Small shared heuristics for event records."""

import re

DIGEST_MARKERS = (
    "планы на следующую",
    "планы на эту",
    "планы на неделю",
    "планами на",
    "дайджест",
    "афиша выходных",
    "итоги недели",
    "tnt weekend",
    "tnt rock week",
)

_WEEKDAY_DATE_RE = re.compile(
    r"\b\d{1,2}[./]\d{1,2}\s*[|•\-–—(]?\s*(?:пт|сб|вс|чт|ср|вт|пн)\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b\d{1,2}[./]\d{1,2}\b")
_MONTH_DATE_RE = re.compile(
    r"\b\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|"
    r"сентября|октября|ноября|декабря)\b",
    re.IGNORECASE,
)
_WEEKDAY_WORD_RE = re.compile(
    r"\b(?:понедельник|вторник|среда|четверг|пятница|суббота|воскресенье)\b",
    re.IGNORECASE,
)


def is_digest_entry(entry) -> bool:
    """True for weekly roundups / multi-event digest posts.

    Such posts list bands from several different gigs under one parser date.
    They must not be merged with a specific gig and must not create pairwise
    "played together" edges.
    """
    text = (
        (entry.get("message_description") or "")
        + " "
        + (entry.get("photo_text") or "")
    ).casefold()
    groups = entry.get("groups") or []

    if any(marker in text for marker in DIGEST_MARKERS):
        return True
    weekday_dates = len(_WEEKDAY_DATE_RE.findall(text))
    if weekday_dates >= 2 and len(groups) >= 3:
        return True
    if len(groups) >= 10 and len(set(_DATE_RE.findall(text))) >= 2:
        return True
    if len(groups) >= 10 and len(set(_MONTH_DATE_RE.findall(text))) >= 2:
        return True
    if len(groups) >= 10 and "недел" in text:
        return True
    if len(groups) >= 8 and len(_WEEKDAY_WORD_RE.findall(text)) >= 2:
        return True
    return False
