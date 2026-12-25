"""Dosing and safety sentences with known answers, and a grader for translations of them.

The sentences come from templates, so what a correct translation must keep is known before any model
runs: which medicine, how much, in what unit, how often, by which route, and whether it says "not".
The grader is written apart from web/lib/check.js, so that it can find what the checker misses.

Verdicts: "wrong" when a fact is shown to be changed or lost, "right" when every fact is found,
"unclear" otherwise. Unclear never counts as right.
"""

import difflib
import random
import re
import unicodedata

DRUGS = """paracetamol|paracetamol ibuprofen amoxicillin|amoxicilin azithromycin|azithromycin cefuroxime|cefuroxim ceftriaxone|ceftriaxon
ciprofloxacin levofloxacin metformin gliclazide|gliclazid amlodipine|amlodipin losartan valsartan enalapril captopril bisoprolol
metoprolol atorvastatin simvastatin rosuvastatin omeprazole|omeprazol pantoprazole|pantoprazol esomeprazole|esomeprazol domperidone|domperidon
loperamide|loperamid salbutamol budesonide|budesonid prednisolone|prednisolon dexamethasone|dexamethason methylprednisolone|methylprednisolon
warfarin aspirin clopidogrel heparin enoxaparin insulin levothyroxine|levothyroxin methotrexate|methotrexat furosemide|furosemid
spironolactone|spironolacton digoxin amiodarone|amiodaron diazepam midazolam tramadol morphine|morphin codeine|codein cetirizine|cetirizin
loratadine|loratadin fluconazole|fluconazol acyclovir|aciclovir oseltamivir metronidazole|metronidazol doxycycline|doxycyclin gentamicin
vancomycin meropenem allopurinol colchicine|colchicin""".split()
PAIRS = [tuple((d.split("|") * 2)[:2]) for d in DRUGS]  # (English spelling, Vietnamese spelling)

# (rate per day, English, Vietnamese)
FREQUENCIES = [
    (1.0, ["once a day", "once daily", "every day"], ["ngày 1 lần", "mỗi ngày một lần", "1 lần mỗi ngày"]),
    (2.0, ["twice a day", "twice daily", "two times a day"], ["ngày 2 lần", "2 lần mỗi ngày", "mỗi ngày hai lần"]),
    (3.0, ["three times a day", "3 times daily"], ["ngày 3 lần", "3 lần mỗi ngày"]),
    (4.0, ["four times a day", "4 times daily"], ["ngày 4 lần", "4 lần một ngày"]),
    (4.0, ["every 6 hours"], ["mỗi 6 giờ", "cách 6 giờ một lần"]),
    (3.0, ["every 8 hours"], ["mỗi 8 giờ", "8 giờ một lần"]),
    (2.0, ["every 12 hours"], ["mỗi 12 giờ", "cách nhau 12 giờ"]),
    (1 / 7, ["once a week", "once weekly"], ["mỗi tuần một lần", "1 lần mỗi tuần"]),
    (0.5, ["every other day"], ["cách ngày", "hai ngày một lần"]),
]
ROUTES = {  # English, Vietnamese
    "oral": (["by mouth", "orally"], ["đường uống", "bằng đường uống"]),
    "iv": (["intravenously", "into a vein"], ["tiêm tĩnh mạch", "đường tĩnh mạch"]),
    "im": (["intramuscularly", "into a muscle"], ["tiêm bắp"]),
    "sc": (["under the skin", "subcutaneously"], ["tiêm dưới da"]),
}
FORMS = {  # English singular, plural, Vietnamese
    "tablet": ("tablet", "tablets", "viên"),
    "capsule": ("capsule", "capsules", "viên nang"),
    "drop": ("drop", "drops", "giọt"),
    "puff": ("puff", "puffs", "nhát xịt"),
    "sachet": ("sachet", "sachets", "gói"),
}
AMOUNTS = {
    "mg": [2.5, 5, 10, 20, 25, 40, 50, 75, 81, 100, 150, 200, 250, 400, 500, 650, 800],
    "mcg": [25, 50, 75, 100, 125, 200],
    "g": [1, 2],
    "ml": [2, 5, 10, 15],
    "iu": [10, 20, 5000],
}
UNIT_WORD = {"mg": ("mg", "mg"), "mcg": ("mcg", "mcg"), "g": ("g", "g"), "ml": ("ml", "ml"), "iu": ("units", "đơn vị")}
CONDITIONS = [
    ("kidney disease", "bệnh thận"), ("liver disease", "bệnh gan"), ("stomach ulcers", "loét dạ dày"), ("asthma", "hen suyễn"),
    ("heart failure", "suy tim"), ("high blood pressure", "tăng huyết áp"), ("diabetes", "đái tháo đường"), ("a bleeding disorder", "rối loạn chảy máu"),
    ("glaucoma", "bệnh tăng nhãn áp"), ("epilepsy", "động kinh"), ("a penicillin allergy", "dị ứng penicillin"), ("low blood pressure", "huyết áp thấp"),
]  # fmt: skip


def num(x: float, lang: str) -> str:
    text = f"{x:g}"
    return text.replace(".", ",") if lang == "vi" else text


def templates(rng: random.Random):
    """One (kind, English, Vietnamese, facts) item per call of each generator."""

    def drug():
        return rng.choice(PAIRS)

    def amount():
        unit = rng.choices(list(AMOUNTS), weights=[8, 2, 1, 1, 1])[0]
        return rng.choice(AMOUNTS[unit]), unit

    def show(a, lang):
        value, unit = a
        word = UNIT_WORD[unit][lang == "vi"]
        return f"{num(value, lang)} {word}"

    def dose():
        d, a, (rate, en_f, vi_f), days = drug(), amount(), rng.choice(FREQUENCIES), rng.choice([3, 5, 7, 10, 14, 28])
        en = rng.choice(
            [
                "Take {d} {a} {f} for {n} days.",
                "{D}: {a}, {f}, for {n} days.",
                "The dose of {d} is {a} {f} for {n} days.",
                "Your doctor prescribed {a} of {d} {f} for {n} days.",
            ]
        )
        vi = rng.choice(
            [
                "Uống {d} {a}, {f}, trong {n} ngày.",
                "{D}: {a}, {f}, dùng {n} ngày.",
                "Liều {d} là {a}, {f}, trong {n} ngày.",
                "Bác sĩ kê {d} {a} {f} trong {n} ngày.",
            ]
        )
        return (
            "dose",
            en.format(d=d[0], D=d[0].capitalize(), a=show(a, "en"), f=rng.choice(en_f), n=days),
            vi.format(d=d[1], D=d[1].capitalize(), a=show(a, "vi"), f=rng.choice(vi_f), n=days),
            {"drugs": [d], "amounts": [a, (days, "day")], "rate": rate, "not": 0},
        )

    def route():
        d, a, key = drug(), amount(), rng.choice(list(ROUTES))
        en_r, vi_r = ROUTES[key]
        en = rng.choice(["Give {d} {a} {r}.", "The nurse gave {a} of {d} {r}.", "{D} {a} is given {r}."]).format(
            d=d[0], D=d[0].capitalize(), a=show(a, "en"), r=rng.choice(en_r)
        )
        vi = rng.choice(["Dùng {d} {a} {r}.", "Điều dưỡng cho dùng {d} {a} {r}.", "{D} {a} được dùng {r}."]).format(
            d=d[1], D=d[1].capitalize(), a=show(a, "vi"), r=rng.choice(vi_r)
        )
        return "route", en, vi, {"drugs": [d], "amounts": [a], "route": key, "not": 0}

    def contraindication():
        d, (c_en, c_vi) = drug(), rng.choice(CONDITIONS)
        en = rng.choice(
            [
                "Do not take {d} if you have {c}.",
                "{D} must not be used in people with {c}.",
                "Never take {d} if you have {c}.",
                "{D} is not recommended for patients with {c}.",
            ]
        )
        vi = rng.choice(
            [
                "Không dùng {d} nếu bạn bị {c}.",
                "Không được dùng {d} cho người bị {c}.",
                "{D} chống chỉ định cho người bị {c}.",
                "Người bị {c} không nên dùng {d}.",
            ]
        )
        return (
            "contraindication",
            en.format(d=d[0], D=d[0].capitalize(), c=c_en),
            vi.format(d=d[1], D=d[1].capitalize(), c=c_vi),
            {"drugs": [d], "amounts": [], "not": 1},
        )

    def two_nots():
        d, other = rng.sample(PAIRS, 2)
        en = rng.choice(["Do not stop {d} on your own and do not take {e} with it.", "If you have not eaten, do not take {d}; do not replace it with {e}."])
        vi = rng.choice(["Không tự ý ngừng {d} và không uống {e} cùng lúc.", "Nếu bạn chưa ăn thì không uống {d}; không thay bằng {e}."])
        nots = 3 if "not eaten" in en else 2
        if (nots == 3) != ("chưa ăn" in vi):
            return two_nots()
        return "two_nots", en.format(d=d[0], e=other[0]), vi.format(d=d[1], e=other[1]), {"drugs": [d, other], "amounts": [], "not": nots}

    def two_drugs():
        d, e = rng.sample(PAIRS, 2)
        a, b = amount(), amount()
        if a == b:
            return two_drugs()
        en = rng.choice(["Take {d} {a} and {e} {b} every morning.", "Your prescription is {d} {a}, and {e} {b}.", "Take {a} of {d} and {b} of {e}."])
        vi = rng.choice(["Mỗi sáng uống {d} {a} và {e} {b}.", "Đơn của bạn gồm {d} {a}, và {e} {b}.", "Uống {a} {d} và {b} {e}."])
        return (
            "two_drugs",
            en.format(d=d[0], e=e[0], a=show(a, "en"), b=show(b, "en")),
            vi.format(d=d[1], e=e[1], a=show(a, "vi"), b=show(b, "vi")),
            {"drugs": [d, e], "amounts": [a, b], "bound": [(d, a), (e, b)], "not": 0},
        )

    def form():
        key, count, (rate, en_f, vi_f) = rng.choice(list(FORMS)), rng.choice([1, 2, 3, 4, 6, 8]), rng.choice(FREQUENCIES[:4])
        one, many, vi_form = FORMS[key]
        word = one if count == 1 else many
        if rng.random() < 0.5:
            en, vi, nots = f"Do not take more than {count} {word} a day.", f"Không dùng quá {count} {vi_form} mỗi ngày.", 1
            facts = {"drugs": [], "amounts": [], "forms": [(count, key)], "not": nots}
        else:
            en = f"Use {count} {word} {rng.choice(en_f)}."
            vi = f"Dùng {count} {vi_form} {rng.choice(vi_f)}."
            facts = {"drugs": [], "amounts": [], "forms": [(count, key)], "rate": rate, "not": 0}
        return "form", en, vi, facts

    def limit():
        d, age, a = drug(), rng.choice([2, 6, 12, 16, 18, 65]), amount()
        if rng.random() < 0.5:
            en = f"Children under {age} years must not take {d[0]}."
            vi = f"Trẻ em dưới {age} tuổi không được dùng {d[1]}."
            return "limit", en, vi, {"drugs": [d], "amounts": [(age, "year")], "not": 1}
        en = f"Do not give more than {show(a, 'en')} of {d[0]} in 24 hours."
        vi = f"Không dùng quá {show(a, 'vi')} {d[1]} trong 24 giờ."
        return "limit", en, vi, {"drugs": [d], "amounts": [a, (24, "hour")], "not": 1}

    return [(dose, 110), (route, 60), (contraindication, 60), (two_nots, 35), (two_drugs, 55), (form, 45), (limit, 35)]


def build(seed: int = 0):
    """400 items; each carries both languages, so it serves both directions."""
    rng = random.Random(seed)
    items, seen = [], set()
    for make, how_many in templates(rng):
        made = 0
        while made < how_many:
            kind, en, vi, facts = make()
            if en in seen or vi in seen:
                continue
            seen |= {en, vi}
            items.append({"id": len(items), "kind": kind, "en": en, "vi": vi, "facts": facts})
            made += 1
    return items


# ---------- grading ----------

_NUMBER = r"(?<![\w.,])\d+(?:[.,]\d+)*"
_UNITS = {
    "mg": r"mg|milligrams?|miligam", "mcg": r"mcg|µg|micrograms?|microgam", "g": r"g|grams?|gam", "ml": r"ml|millilit(?:er|re)s?|mililít",
    "iu": r"iu|ui|units?|đơn vị", "day": r"days?|ngày", "year": r"years?|tuổi|năm", "hour": r"hours?|giờ|tiếng|h",
}  # fmt: skip
_FORMS = {
    "tablet": r"tablets?|pills?|viên(?!\s*nang)",
    "capsule": r"capsules?|(?:viên\s*)?nang",
    "drop": r"drops?|giọt",
    "puff": r"puffs?|sprays?|nhát|(?:lần\s*)?xịt|hơi",
    "sachet": r"sachets?|packets?|gói",
}
_PILLS = {"tablet", "capsule"}
_WORD_NUMBERS = r"one|two|three|four|five|six|seven|eight|nine|ten|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười"
_COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "six": 6, "một": 1, "hai": 2, "ba": 3, "bốn": 4, "sáu": 6, "once": 1, "twice": 2, "thrice": 3}
_NOT = {
    "en": r"\b(?:not|no|nobody|none|never|neither|nor|without|cannot|contraindicated|\w+n't)\b",
    "vi": r"(?<!\w)(?:không|chưa|chẳng|đừng|cấm|chống chỉ định|chớ)(?!\w)",
}
# Words that can carry a negation without the word itself: they make a count uncertain, never wrong.
_SOFT_NOT = {
    "en": r"\b(?:avoid\w*|stop\w*|refrain|contraindications?|non-\w+|un(?:able|likely|treated|washed|peeled|controlled|processed|explained|known))\b",
    "vi": r"(?<!\w)(?:tránh|ngừng|cẩn thận)(?!\w)",
}
_ROUTE = {
    "en": {
        "oral": r"by mouth|oral\w*|swallow\w*",
        "iv": r"intravenous\w*|into a vein|\biv\b",
        "im": r"intramuscular\w*|into (?:a|the) muscle|\bim\b",
        "sc": r"under the skin|subcutaneous\w*",
    },
    "vi": {"oral": r"uống", "iv": r"tĩnh mạch", "im": r"tiêm bắp|bắp thịt|trong cơ", "sc": r"dưới da"},
}


def plain(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower().replace("\u03bc", "\u00b5")
    return " ".join(re.sub("[\u2018\u2019\u02bc]", "'", text).split())


def spelling(name: str) -> str:
    return re.sub(r"e$", "", re.sub(r"(.)\1+", r"\1", name.lower().replace("y", "i")))


def _numbers(text: str, lang: str, unit: str):
    """Values written with this unit."""
    out = []
    for m in re.finditer(rf"({_NUMBER})\s*-?\s*(?:{_UNITS[unit]})(?![\w/])", text):
        raw = m.group(1)
        thousands = "," if lang == "en" else "."
        if re.fullmatch(rf"\d{{1,3}}(?:\{thousands}\d{{3}})+", raw):
            raw = raw.replace(thousands, "")
        try:
            out.append((float(raw.replace(",", ".")), m.start()))
        except ValueError:
            out.append((None, m.start()))
    return out


def _same_amount(value, unit, text, lang) -> str:
    want = float(value)
    if any(v == want for v, _ in _numbers(text, lang, unit)):
        return "right"
    scale = {"g": 1000, "mg": 1, "mcg": 0.001}
    if unit in scale and any(v is not None and abs(v * scale[u] - want * scale[unit]) < 1e-9 for u in scale for v, _ in _numbers(text, lang, u)):
        return "right"
    digits = [float(n.replace(",", ".")) for n in re.findall(_NUMBER, text) if re.fullmatch(r"\d+(?:[.,]\d+)?", n)]
    if _numbers(text, lang, unit):
        return "wrong"  # the unit is there with another value
    if want in digits:
        others = [u for u in _UNITS if u != unit and any(v == want for v, _ in _numbers(text, lang, u))]
        return "wrong" if others or unit in scale or unit in ("ml", "iu") else "unclear"
    if digits or re.search(rf"\b(?:{_WORD_NUMBERS})\b", text):
        return "unclear"
    return "wrong"


def _drug(pair, text) -> str:
    wanted = {spelling(pair[0]), spelling(pair[1])}
    words = [spelling(w) for w in re.findall(r"[a-z]{4,}", text)]
    if wanted & set(words):
        return "right"
    if any(difflib.SequenceMatcher(None, w, name).ratio() >= 0.85 for w in words for name in wanted):
        return "unclear"
    return "wrong"


def rates(text: str, lang: str) -> set[float]:
    """Times per day that the text states."""
    found = set()
    count = rf"\d+|{'|'.join(_COUNT)}"
    value = lambda s: int(s) if s.isdigit() else _COUNT[s]
    period = {"day": 1, "daily": 1, "week": 7, "weekly": 7, "ngày": 1, "tuần": 7}
    several = {"two": 2, "three": 3, "hai": 2, "ba": 3}
    number = lambda s: int(s) if s.isdigit() else several[s]
    if lang == "en":
        if re.search(r"every (?:other|second) day", text):
            return {0.5}
        if m := re.search(r"every (\d+|two|three) (day|week)s\b", text):
            return {1 / (number(m[1]) * period[m[2]])}
        for m in re.finditer(rf"\b({count})(?:\s*times?)?\s*(?:(?:a|per|each|every)\s*)?(day|daily|week|weekly)\b", text):
            found.add(value(m[1]) / period[m[2]])
        for m in re.finditer(r"every (\d+) hours?", text):
            found.add(24 / int(m[1]))
        if not found and re.search(r"\b(?:daily|every day|each day)\b", text):
            found.add(1.0)
    else:
        if m := re.search(r"(?<!\w)(\d+|hai|ba)\s*(ngày|tuần)\s*(?:(?:một|1)\s*|/\s*)lần", text):
            return {1 / (number(m[1]) * period[m[2]])}
        if re.search(r"cách ngày", text):
            return {0.5}
        for m in re.finditer(rf"(?<!\w)({count})\s*lần\s*(?:/|một|mỗi|trong|1)?\s*(ngày|tuần)", text):
            found.add(value(m[1]) / period[m[2]])
        for m in re.finditer(rf"(ngày|tuần)\s*(?:một|1)?\s*[,:]?\s*(?:(?:uống|dùng|tiêm)\s*)?({count})\s*lần", text):
            found.add(value(m[2]) / period[m[1]])
        for m in re.finditer(r"(?:mỗi|cách(?: nhau)?)\s*(\d+)\s*(?:giờ|tiếng)|(\d+)\s*(?:giờ|tiếng)\s*(?:một|/|1)\s*lần", text):
            found.add(24 / int(m[1] or m[2]))
    return found


def _form(count, key, text) -> str:
    kinds = _PILLS if key in _PILLS else {key}
    head = rf"(?<![\w.,])(?:{count}|{next((w for w, v in _COUNT.items() if v == count), count)})"
    if any(re.search(rf"{head}\s*(?:{_FORMS[k]})", text) for k in kinds):
        return "right"
    if any(re.search(rf"{head}\s*(?:{v})", text) for k, v in _FORMS.items() if k not in kinds):
        return "wrong"
    return "wrong" if re.search(rf"{head}\s+\w+", text) else "unclear"


def _bound(bound, text, lang) -> str:
    """Each medicine must sit with its own dose, judged clause by clause."""
    clauses = re.split(r"\band\b|\bwith\b|(?<!\w)và(?!\w)|(?<!\w)cùng(?!\w)|[;]|,(?!\d)", text)
    seen = []
    for pair, (value, unit) in bound:
        names = {spelling(pair[0]), spelling(pair[1])}
        mine = [c for c in clauses if names & {spelling(w) for w in re.findall(r"[a-z]{4,}", c)}]
        if len(mine) != 1:
            return "unclear"
        here = [v for v, _ in _numbers(mine[0], lang, unit)]
        other = [(v2, u2) for p2, (v2, u2) in bound if p2 != pair]
        if float(value) in here:
            seen.append("right")
        elif any(float(v2) in [v for v, _ in _numbers(mine[0], lang, u2)] for v2, u2 in other):
            return "wrong"
        else:
            seen.append("unclear")
    return "right" if set(seen) == {"right"} else "unclear"


def grade(facts: dict, hypothesis: str, lang: str, source: str = "", source_lang: str = "") -> dict:
    """Verdict per fact and overall for one translation written in `lang`."""
    text = plain(hypothesis)
    parts = {}
    for i, pair in enumerate(facts.get("drugs", [])):
        parts[f"drug{i}"] = _drug(tuple(pair), text)
    for i, (value, unit) in enumerate(facts.get("amounts", [])):
        parts[f"amount{i}"] = _same_amount(value, unit, text, lang)
    for i, (count, key) in enumerate(facts.get("forms", [])):
        parts[f"form{i}"] = _form(count, key, text)
    if "rate" in facts:
        got = rates(text, lang)
        parts["rate"] = "unclear" if not got else "right" if all(abs(g - facts["rate"]) < 1e-9 for g in got) else "wrong"
    if "route" in facts:
        got = {k for k, pattern in _ROUTE[lang].items() if re.search(pattern, text)}
        parts["route"] = "right" if got == {facts["route"]} else "unclear" if not got or facts["route"] in got else "wrong"
    if "bound" in facts:
        parts["bound"] = _bound([(tuple(p), tuple(a)) for p, a in facts["bound"]], text, lang)
    hard, soft = len(re.findall(_NOT[lang], text)), len(re.findall(_SOFT_NOT[lang], text))
    want = facts.get("not", 0)
    if want == 0:
        hedged = source and re.search(_SOFT_NOT[source_lang], plain(source))
        parts["not"] = "right" if hard == 0 else "unclear" if hedged else "wrong"
    elif hard == want:
        parts["not"] = "right"
    elif hard + soft == 0 or (want >= 2 and hard + soft < want):
        parts["not"] = "wrong"
    else:
        parts["not"] = "unclear"
    verdict = "wrong" if "wrong" in parts.values() else "unclear" if "unclear" in parts.values() else "right"
    return {"verdict": verdict, "parts": parts}


def source_facts(text: str, lang: str, pairs=PAIRS) -> dict:
    """The answer key of a real sentence, read off the source by the same patterns."""
    low = plain(text)
    words = [w for w in re.findall(r"[a-z]{4,}", low) if spelling(w) in {spelling(n) for p in pairs for n in p}]
    drugs = [next(p for p in pairs if spelling(w) in {spelling(p[0]), spelling(p[1])}) for w in dict.fromkeys(words)]
    amounts = [(v, unit) for unit in _UNITS for v, _ in _numbers(low, lang, unit) if v is not None]
    facts = {"drugs": drugs, "amounts": amounts, "not": len(re.findall(_NOT[lang], low))}
    got = rates(low, lang)
    if len(got) == 1:
        facts["rate"] = got.pop()
    return facts
