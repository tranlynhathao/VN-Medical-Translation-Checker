"""Data for the error finder: which sentences may be used, what the labelling model is asked,
what is kept of its answer, and the gate it has to pass. Plain Python: the same file runs on a
rented or free machine.
"""

import hashlib
import json
import math
import re
import unicodedata

LANG = {"en": "English", "vi": "Vietnamese"}
LEVELS = ("correct", "minor", "harmful")


def words(text: str) -> frozenset:
    return frozenset(re.findall(r"\w+", unicodedata.normalize("NFC", text).lower()))


class Overlap:
    """Does a sentence share `share` of its words, or of theirs, with any of the held sentences?"""

    def __init__(self, held, share: float = 0.7):
        self.share = share
        self.sets = [w for w in (words(s) for s in held) if w]
        self.index = {}
        for n, ws in enumerate(self.sets):
            for w in ws:
                self.index.setdefault(w, []).append(n)

    def __call__(self, sentence: str) -> bool:
        ours = words(sentence)
        common = {}
        for w in ours:
            for n in self.index.get(w, ()):
                common[n] = common.get(n, 0) + 1
        return any(c >= self.share * min(len(ours), len(self.sets[n])) for n, c in common.items())


def part(document: str, check_percent: int = 10) -> str:
    """ "train" or "check", the same for every sentence of one document."""
    return "check" if int(hashlib.sha256(document.encode()).hexdigest()[:8], 16) % 100 < check_percent else "train"


SCHEMA = {
    "type": "object",
    "properties": {
        "errors": {
            "type": "array",
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "side": {"enum": ["translation", "source"]},
                    "text": {"type": "string"},
                    "level": {"enum": ["minor", "harmful"]},
                },
                "required": ["side", "text", "level"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["errors"],
    "additionalProperties": False,
}


def question(source: str, translation: str, lang: str) -> str:
    other = "vi" if lang == "en" else "en"
    return f"""You check a machine translation of a sentence from a medical text, {LANG[lang]} into {LANG[other]}.

List every mistake that changes or loses meaning. For each one give:
- "side": "translation" if words in the translation are wrong or were added; "source" if words of the source are missing from the translation.
- "text": the exact words, copied character for character from that side, as short as possible.
- "level": "harmful" if a patient or a health worker who trusted the translation could take, give or avoid the wrong thing: a wrong dose, number, unit, frequency, route, form, medicine, disease, body part, direction (more or less, high or low) or a lost or added "not"; otherwise "minor".

Style, word order and synonyms are not mistakes. If the translation is right, answer {{"errors": []}}.

Source: {source}
Translation: {translation}"""


def locate(quote: str, text: str, after: int = 0):
    """(start, end) of a quote copied from the text, from `after` on, or None. Only letter case and Unicode
    form may differ."""
    quote, haystack = unicodedata.normalize("NFC", quote).strip(), unicodedata.normalize("NFC", text)
    if not quote or haystack != text:
        return None
    found = re.compile(re.escape(quote), re.I).search(haystack, after)
    return found.span() if found else None


def read_answer(answer: str, source: str, translation: str) -> dict:
    """What is kept of an answer: the quoted spans that are really there, and the level they amount to.

    `quoted` and `missing` count the quotes, and how many were not found; `level` is None when the
    answer is not the JSON asked for.
    """
    try:
        listed = json.loads(answer)["errors"]
        spans, missing, seen = [], 0, {}
        for error in listed:
            text = {"source": source, "translation": translation}[error["side"]]
            if not isinstance(error["text"], str):
                raise TypeError("a quote is text")
            # The same words quoted twice point at two places, if the text has two.
            quoted = (error["side"], unicodedata.normalize("NFC", error["text"]).strip().lower())
            where = locate(error["text"], text, seen.get(quoted, 0)) or locate(error["text"], text)
            if error["level"] not in LEVELS[1:]:
                raise ValueError(error["level"])
            if where is None:
                missing += 1
            else:
                seen[quoted] = where[1]
                spans.append({"side": error["side"], "start": where[0], "end": where[1], "level": error["level"]})
    except (ValueError, KeyError, TypeError):
        return {"level": None, "spans": [], "quoted": 0, "missing": 0}
    level = max((s["level"] for s in spans), key=LEVELS.index, default="correct")
    return {"level": level, "spans": spans, "quoted": len(listed), "missing": missing}


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, mid - half), min(1.0, mid + half)]


def gate(first: dict, second: dict, labelled: dict) -> dict:
    """Score a labeller on the pairs two readers agree about. Keys are (direction, line).

    Caught: it says "harmful" where the readers do. False alarm: it says anything but "correct"
    where the readers say "correct". An answer that could not be read counts as neither.
    """
    agreed = {k: v for k, v in first.items() if second.get(k) == v}
    harmful = [labelled.get(k) for k, v in agreed.items() if v == "harmful"]
    correct = [labelled.get(k) for k, v in agreed.items() if v == "correct"]
    caught, alarms = harmful.count("harmful"), sum(level != "correct" for level in correct)
    return {
        "agreed": len(agreed),
        "harmful": len(harmful),
        "caught": caught,
        "caught_95": wilson(caught, len(harmful)),
        "correct": len(correct),
        "false_alarms": alarms,
        "false_alarms_95": wilson(alarms, len(correct)),
        "passed": bool(harmful and correct) and caught >= 0.75 * len(harmful) and alarms <= 0.10 * len(correct),
    }
