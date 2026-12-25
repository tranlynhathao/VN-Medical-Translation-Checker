"""Put one dangerous mistake into a translation, to see whether the checker notices.

Written apart from the checker (its own patterns and word lists) so that it does not only
plant what the checker is built to find. Each function returns the damaged text, or None
when the pair has nothing of that kind to damage.
"""

import random
import re

SWAP_UNITS = {
    "mg": "mcg", "mcg": "mg", "µg": "mg", "g": "mg", "ml": "l", "kg": "g", "mmhg": "%", "cm": "mm", "mm": "cm",
    "ngày": "tuần", "tuần": "ngày", "tháng": "tuần", "giờ": "ngày", "phút": "giờ", "tuổi": "tháng", "viên": "giọt",
    "day": "week", "days": "weeks", "week": "day", "weeks": "days", "month": "week", "months": "weeks", "hour": "day", "hours": "days",
    "minutes": "hours", "years": "months", "tablets": "drops", "tablet": "drop",
}  # fmt: skip
OTHER_DRUGS = ["metoprolol", "metformin", "amlodipine", "amoxicillin", "azithromycin", "omeprazole", "prednisolone", "clopidogrel", "gentamicin", "warfarin"]
DRUG_SHAPE = re.compile(
    r"\b[A-Za-z]{3,}(?:cillin|cilin|mycin|micin|floxacin|pril|sartan|olol|statin|prazole?|dipine?|azepam|mab|tinib|gliptin|formin|parin|profen|cetamol)\b",
    re.I,
)
UNIT = re.compile(r"(\d[\d.,]*)(\s*)(" + "|".join(sorted(map(re.escape, SWAP_UNITS), key=len, reverse=True)) + r")(?![\w/])", re.I)
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?(?![\w]|[.,]\d)")


def number(source: str, target: str, rng: random.Random):
    """One number that both sides have becomes another number."""
    here = set(NUMBER.findall(source))
    found = [m for m in NUMBER.finditer(target) if m.group() in here]
    if not found:
        return None
    m = rng.choice(found)
    old = m.group()
    options = [old + "0", old + "5", str(int(old[0]) % 9 + 1) + old[1:]]
    if len(old) > 1 and old[-1].isdigit() and old[-2].isdigit():
        options.append(old[:-1])
    new = rng.choice([o for o in options if o != old])
    return target[: m.start()] + new + target[m.end() :]


def unit(source: str, target: str, rng: random.Random):
    found = [m for m in UNIT.finditer(target) if m.group(1).rstrip(".,") in source]
    if not found:
        return None
    m = rng.choice(found)
    return target[: m.start(3)] + SWAP_UNITS[m.group(3).lower().replace("\u03bc", "\u00b5")] + target[m.end(3) :]


def negation(source: str, target: str, rng: random.Random, lang: str):
    """Remove a "not" when both sides negate, otherwise add one after a verb."""
    drop = {"vi": r"(?<!\w)(không|chưa)\s+", "en": r"(?<!\w)(not)\s+"}[lang]
    other = {"vi": r"(?<!\w)(not|no|never|without)(?!\w)", "en": r"(?<!\w)(không|chưa)(?!\w)"}[lang]
    found = list(re.finditer(drop, target, re.I))
    if found and re.search(other, source, re.I):
        m = rng.choice(found)
        return target[: m.start()] + target[m.end() :]
    if found or re.search(other, source, re.I):
        return None
    after = {"vi": r"(?<!\w)(được|nên|có thể|cần)\s+", "en": r"(?<!\w)(is|are|was|were|should|can|may|must)\s+"}[lang]
    spots = list(re.finditer(after, target, re.I))
    if not spots:
        return None
    m = rng.choice(spots)
    if lang == "vi":
        return target[: m.start()] + "không " + target[m.start() :]
    return target[: m.end()] + "not " + target[m.end() :]


def drug(source: str, target: str, rng: random.Random):
    found = [m for m in DRUG_SHAPE.finditer(target) if m.group().lower()[:6] in source.lower()]
    if not found:
        return None
    m = rng.choice(found)
    new = rng.choice([d for d in OTHER_DRUGS if d[:5] != m.group().lower()[:5]])
    return target[: m.start()] + new + target[m.end() :]


def frequency(source: str, target: str, rng: random.Random, lang: str):
    """Change how often: "3 lần" to "2 lần", "twice" to "three times", "every 8" to "every 6"."""
    if lang == "vi":
        m = re.search(r"(?<!\w)(\d+|một|hai|ba|bốn)(\s*lần\s*(?:/|một|mỗi|trong)?\s*(?:ngày|tuần))", target, re.I)
        if m:
            old = {"một": 1, "hai": 2, "ba": 3, "bốn": 4}.get(m.group(1).lower()) or int(m.group(1))
            return target[: m.start(1)] + str(old % 4 + 1) + target[m.end(1) :]
        m = re.search(r"(?<!\w)(?:ngày|tuần)\s*(?:uống|dùng|tiêm)?\s*(\d+)(?=\s*lần)", target, re.I)
        if m:
            return target[: m.start(1)] + str(int(m.group(1)) % 4 + 1) + target[m.end(1) :]
        m = re.search(r"mỗi\s+(\d+)\s*(?:giờ|tiếng)", target, re.I)
    else:
        m = re.search(r"(?<!\w)(once|twice|three times|four times)(?=\s+(?:a|per|each|daily|weekly))", target, re.I)
        if m:
            order = ["once", "twice", "three times", "four times"]
            return target[: m.start()] + order[(order.index(m.group().lower()) + 1) % 4] + target[m.end() :]
        m = re.search(r"every\s+(\d+)\s*hours?", target, re.I)
    if not m:
        return None
    old = int(m.group(1))
    return target[: m.start(1)] + str(rng.choice([h for h in (4, 6, 8, 12, 24) if h != old])) + target[m.end(1) :]


# The kinds added later. Each pair is (what stands in a correct translation, what the mistake writes).
ROUTE = {
    "vi": [
        ("tiêm dưới da", "tiêm bắp"),
        ("dưới da", "qua da"),
        ("tiêm bắp", "tiêm tĩnh mạch"),
        ("tiêm tĩnh mạch", "tiêm bắp"),
        ("đường tĩnh mạch", "đường uống"),
        ("đường uống", "đường tĩnh mạch"),
    ],
    "en": [
        ("subcutaneously", "intramuscularly"),
        ("subcutaneous", "intramuscular"),
        ("intramuscular", "intravenous"),
        ("intravenous", "intramuscular"),
        ("orally", "intravenously"),
        ("oral", "intravenous"),
    ],
}
FORM = {
    "vi": [("phóng thích kéo dài", "tiêm tĩnh mạch"), ("giải phóng kéo dài", "tiêm tĩnh mạch"), ("phóng thích chậm", "nhai"), ("bao tan trong ruột", "nén")],
    "en": [
        ("extended-release", "intravenous"),
        ("sustained-release", "chewable"),
        ("sustained release", "chewable"),
        ("slow-release", "chewable"),
        ("enteric-coated", "chewable"),
    ],
}
OPPOSITE = {
    "vi": [
        ("tăng huyết áp", "hạ huyết áp"),
        ("hạ đường huyết", "tăng đường huyết"),
        ("tăng đường huyết", "hạ đường huyết"),
        ("hạ kali", "tăng kali"),
        ("tăng calci", "hạ calci"),
        ("cấp tính", "mạn tính"),
        ("mạn tính", "cấp tính"),
        ("mắt trái", "mắt phải"),
        ("bên trái", "bên phải"),
        ("bên phải", "bên trái"),
        ("tăng liều", "giảm liều"),
        ("giảm liều", "tăng liều"),
        ("tổng liều", "liều tối đa"),
        ("nhẹ", "nặng"),
        ("nặng", "nhẹ"),
    ],
    "en": [
        ("hypertension", "hypotension"),
        ("hypoglycemia", "hyperglycemia"),
        ("hyperglycemia", "hypoglycemia"),
        ("hypokalemia", "hyperkalemia"),
        ("hypercalcemia", "hypocalcemia"),
        ("acute", "chronic"),
        ("chronic", "acute"),
        ("left", "right"),
        ("right", "left"),
        ("increase the dose", "reduce the dose"),
        ("total dose", "maximum dose"),
        ("mild", "severe"),
        ("severe", "mild"),
    ],
}
DISEASE = {
    "vi": [
        ("đái tháo đường", "hen phế quản"),
        ("hen phế quản", "đái tháo đường"),
        ("viêm phổi", "lao phổi"),
        ("tâm thần phân liệt", "rối loạn lưỡng cực"),
        ("suy thận", "suy tim"),
        ("suy tim", "suy thận"),
        ("động kinh", "trầm cảm"),
        ("loãng xương", "thoái hóa khớp"),
        ("xơ gan", "viêm gan"),
        ("đột quỵ", "nhồi máu cơ tim"),
    ],
    "en": [
        ("diabetes", "asthma"),
        ("asthma", "diabetes"),
        ("pneumonia", "tuberculosis"),
        ("schizophrenia", "bipolar disorder"),
        ("kidney failure", "heart failure"),
        ("heart failure", "kidney failure"),
        ("epilepsy", "depression"),
        ("osteoporosis", "osteoarthritis"),
        ("cirrhosis", "hepatitis"),
        ("stroke", "myocardial infarction"),
    ],
}
PER_TIME = {"/phút": "/giờ", "/giờ": "/phút", "/ngày": "/giờ", "/min": "/hour", "/hour": "/min", "/day": "/hour", "/h": "/min"}


def replace_one(table, target: str, rng: random.Random):
    """One of the listed words that the text holds is replaced by its wrong partner."""
    spots = [(m, new) for old, new in table for m in re.finditer(rf"(?<!\w){re.escape(old)}(?!\w)", target, re.I)]
    if not spots:
        return None
    m, new = rng.choice(spots)
    return target[: m.start()] + new + target[m.end() :]


def script(target: str, rng: random.Random):
    spaces = [m.start() for m in re.finditer(" ", target)]
    if not spaces:
        return None
    at = rng.choice(spaces)
    return target[:at] + " \u63a5\u53d7" + target[at:]


def per_time(target: str, rng: random.Random):
    spots = list(re.finditer(r"(?<=[\w²])(/phút|/giờ|/ngày|/min|/hour|/day|/h)(?!\w)", target))
    if not spots:
        return None
    m = rng.choice(spots)
    return target[: m.start()] + PER_TIME[m.group()] + target[m.end() :]


def plant(kind: str, source: str, target: str, tgt_lang: str, rng: random.Random):
    tables = {"route": ROUTE, "form": FORM, "opposite": OPPOSITE, "disease": DISEASE}
    if kind in tables:
        return replace_one(tables[kind][tgt_lang], target, rng)
    if kind in ("script", "per-time"):
        return {"script": script, "per-time": per_time}[kind](target, rng)
    if kind in ("negation", "frequency"):
        return {"negation": negation, "frequency": frequency}[kind](source, target, rng, tgt_lang)
    return {"number": number, "unit": unit, "drug": drug}[kind](source, target, rng)
