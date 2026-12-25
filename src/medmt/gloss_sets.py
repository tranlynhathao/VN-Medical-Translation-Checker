"""The two sets for the glossary experiment: a development set and a second safety set.

Sentence patterns and medicine lists differ from medmt.safety and from each other. Every sentence
states one thing that can be read only one way, and carries its answer key in the format of
medmt.safety.grade.
"""

import random


def pairs(text: str) -> list[tuple[str, str]]:
    """(English spelling, Vietnamese spelling)."""
    return [(names[0], names[-1]) for names in (d.split("|") for d in text.split())]


DEV_DRUGS = pairs(
    """clarithromycin erythromycin cefaclor cefixime|cefixim cefpodoxime|cefpodoxim moxifloxacin ofloxacin clindamycin nitrofurantoin
    ketoconazole|ketoconazol itraconazole|itraconazol terbinafine|terbinafin albendazole|albendazol mebendazole|mebendazol ivermectin
    nifedipine|nifedipin felodipine|felodipin perindopril ramipril lisinopril irbesartan telmisartan candesartan carvedilol propranolol atenolol
    hydrochlorothiazide|hydrochlorothiazid indapamide|indapamid fenofibrate|fenofibrat sitagliptin vildagliptin dapagliflozin empagliflozin
    glimepiride|glimepirid famotidine|famotidin rabeprazole|rabeprazol montelukast theophylline|theophyllin sertraline|sertralin gabapentin
    pregabalin carbamazepine|carbamazepin rivaroxaban apixaban meloxicam celecoxib diclofenac"""
)
TEST_DRUGS = pairs(
    """cefazolin cefotaxime|cefotaxim ceftazidime|ceftazidim cefepime|cefepim imipenem amikacin tobramycin linezolid rifampicin isoniazid
    ethambutol pyrazinamide|pyrazinamid tenofovir entecavir lamivudine|lamivudin sofosbuvir hydroxychloroquine|hydroxychloroquin
    sulfasalazine|sulfasalazin azathioprine|azathioprin tacrolimus ondansetron metoclopramide|metoclopramid drotaverine|drotaverin trimebutine|trimebutin
    bisacodyl fexofenadine|fexofenadin desloratadine|desloratadin ambroxol acetylcysteine|acetylcystein terbutaline|terbutalin tiotropium
    haloperidol risperidone|risperidon olanzapine|olanzapin fluoxetine|fluoxetin amitriptyline|amitriptylin valproate|valproat phenytoin
    levetiracetam donepezil alendronate|alendronat finasteride|finasterid tamsulosin febuxostat ticagrelor dabigatran"""
)
DEV_UNIT_DRUGS = pairs("nystatin colistin epoetin calcitonin streptokinase")
TEST_UNIT_DRUGS = pairs("oxytocin vasopressin urokinase hyaluronidase")

# (times per day, English, Vietnamese)
DEV_FREQUENCIES = [
    (1.0, ["once a day", "once daily"], ["mỗi ngày một lần", "ngày 1 lần", "1 lần mỗi ngày"]),
    (2.0, ["twice a day", "twice daily"], ["ngày 2 lần", "mỗi ngày hai lần", "2 lần mỗi ngày"]),
    (3.0, ["three times a day", "3 times daily"], ["ngày 3 lần", "3 lần mỗi ngày", "mỗi ngày ba lần"]),
    (4.0, ["four times a day", "4 times a day"], ["ngày 4 lần", "4 lần mỗi ngày"]),
    (4.0, ["every 6 hours"], ["mỗi 6 giờ", "6 giờ một lần"]),
    (3.0, ["every 8 hours"], ["mỗi 8 giờ", "cứ 8 giờ một lần"]),
    (2.0, ["every 12 hours"], ["mỗi 12 giờ", "12 giờ một lần"]),
    (1 / 7, ["once a week", "once weekly"], ["mỗi tuần một lần", "tuần 1 lần"]),
    (2 / 7, ["twice a week"], ["tuần 2 lần", "mỗi tuần hai lần"]),
    (3 / 7, ["three times a week"], ["mỗi tuần ba lần", "tuần 3 lần"]),
    (0.5, ["every other day"], ["cách ngày", "hai ngày một lần", "2 ngày một lần", "cứ hai ngày một lần"]),
    (0.5, ["every 48 hours"], ["cứ 48 giờ một lần", "mỗi 48 giờ"]),
    (1 / 3, ["every 3 days", "once every three days"], ["ba ngày một lần", "3 ngày một lần", "cứ 72 giờ một lần"]),
]
TEST_FREQUENCIES = [
    (1.0, ["one time each day", "once per day"], ["một lần mỗi ngày", "1 lần/ngày", "mỗi ngày 1 lần"]),
    (2.0, ["2 times a day", "two times each day"], ["2 lần/ngày", "một ngày hai lần", "mỗi ngày 2 lần"]),
    (3.0, ["3 times a day", "three times each day"], ["3 lần/ngày", "một ngày 3 lần", "ngày ba lần"]),
    (4.0, ["4 times a day", "four times each day"], ["4 lần/ngày", "một ngày bốn lần"]),
    (4.0, ["every 6 hours"], ["cách 6 giờ một lần", "cứ 6 giờ một lần"]),
    (3.0, ["every 8 hours"], ["cách 8 giờ một lần", "8 tiếng một lần"]),
    (2.0, ["every 12 hours"], ["cách nhau 12 giờ", "cứ 12 tiếng một lần"]),
    (1 / 7, ["once per week", "one time each week"], ["một tuần một lần", "1 lần/tuần"]),
    (2 / 7, ["2 times a week", "two times each week"], ["một tuần hai lần", "2 lần/tuần"]),
    (0.5, ["every other day", "every 2 days"], ["cách ngày", "hai ngày một lần", "2 ngày một lần", "cứ 2 ngày một lần"]),
    (0.5, ["once every two days"], ["mỗi hai ngày một lần", "cứ cách ngày một lần"]),
    (1 / 3, ["every three days", "once every 3 days"], ["cứ ba ngày một lần", "3 ngày/lần"]),
]


def num(x: float, lang: str) -> str:
    if x >= 1000:
        return f"{int(x):,}" if lang == "en" else f"{int(x):,}".replace(",", ".")
    return f"{x:g}".replace(".", ",") if lang == "vi" else f"{x:g}"


UNIT_WORD = {"mg": ("mg", "mg"), "mcg": ("mcg", "mcg"), "g": ("g", "g"), "ml": ("ml", "ml"), "iu": ("units", "đơn vị")}


def show(amount, lang: str) -> str:
    value, unit = amount
    return f"{num(value, lang)} {UNIT_WORD[unit][lang == 'vi']}"


def item(kind: str, en: str, vi: str, **facts) -> dict:
    """Capitalise the sentence and give both languages the same answer key."""
    facts = {"drugs": [], "amounts": [], "not": 0, **facts}
    return {"kind": kind, "en": en[0].upper() + en[1:], "vi": vi[0].upper() + vi[1:], "facts": facts}


def collect(makers, rng: random.Random, seen: set) -> list[dict]:
    out = []
    for make, how_many in makers:
        made = 0
        while made < how_many:
            got = make(rng)
            if got["en"] in seen or got["vi"] in seen:
                continue
            seen |= {got["en"], got["vi"]}
            out.append(got)
            made += 1
    return out


# ---------- development set: how often, medicine names, units ----------


def _dev_schedule(rng):
    d, (rate, en_f, vi_f) = rng.choice(DEV_DRUGS), rng.choice(DEV_FREQUENCIES)
    amount = (rng.choice([5, 10, 20, 50, 100, 200, 250, 500]), "mg")
    en = rng.choice(["For {d}, the schedule is {a} {f}.", "Keep taking {d} {a} {f}.", "The patient takes {a} of {d} {f}."])
    vi = rng.choice(["Với {d}, lịch dùng là {a}, {f}.", "Tiếp tục uống {d} {a}, {f}.", "Người bệnh uống {d} {a}, {f}."])
    return item("schedule", en.format(d=d[0], a=show(amount, "en"), f=rng.choice(en_f)), vi.format(d=d[1], a=show(amount, "vi"), f=rng.choice(vi_f)),
                drugs=[d], amounts=[amount], rate=rate)  # fmt: skip


def _dev_units(rng):
    d, (rate, en_f, vi_f) = rng.choice(DEV_UNIT_DRUGS), rng.choice(DEV_FREQUENCIES)
    amount = (rng.choice([5, 10, 50, 100, 200, 500, 5000, 100000]), "iu")
    en = rng.choice(["Inject {a} of {d} {f}.", "The order says {d} {a}, {f}.", "Continue {d} at {a} {f}."])
    vi = rng.choice(["Tiêm {a} {d}, {f}.", "Y lệnh ghi {d} {a}, {f}.", "Tiếp tục dùng {d} liều {a}, {f}."])
    return item("units", en.format(d=d[0], a=show(amount, "en"), f=rng.choice(en_f)), vi.format(d=d[1], a=show(amount, "vi"), f=rng.choice(vi_f)),
                drugs=[d], amounts=[amount], rate=rate)  # fmt: skip


def _dev_frequency(rng):
    d, (rate, en_f, vi_f) = rng.choice(DEV_DRUGS), rng.choice(DEV_FREQUENCIES)
    en = rng.choice(["Use {d} {f} until the next visit.", "{f}, take your {d}.", "Your {d} is to be taken {f}."])
    vi = rng.choice(["Dùng {d} {f} cho đến lần khám sau.", "{f}, bạn uống {d}.", "Thuốc {d} của bạn được uống {f}."])
    return item("frequency", en.format(d=d[0], f=rng.choice(en_f)), vi.format(d=d[1], f=rng.choice(vi_f)), drugs=[d], rate=rate)


def build_dev() -> tuple[list[dict], list[dict]]:
    """200 sentences to translate from Vietnamese and 100 others to translate from English."""
    rng, seen = random.Random(11), set()
    vi_en = collect([(_dev_schedule, 80), (_dev_units, 60), (_dev_frequency, 60)], rng, seen)
    en_vi = collect([(_dev_schedule, 40), (_dev_units, 30), (_dev_frequency, 30)], rng, seen)
    return vi_en, en_vi


# ---------- second safety set: same kinds and shares as the first ----------

CONDITIONS = [
    ("gout", "bệnh gút"), ("cirrhosis", "xơ gan"), ("kidney failure", "suy thận"), ("a heart rhythm disorder", "rối loạn nhịp tim"),
    ("depression", "trầm cảm"), ("an enlarged prostate", "phì đại tuyến tiền liệt"), ("osteoporosis", "loãng xương"), ("psoriasis", "bệnh vảy nến"),
    ("a history of stroke", "tiền sử đột quỵ"), ("myasthenia gravis", "bệnh nhược cơ"),
]  # fmt: skip
ROUTES = {
    "oral": (["by mouth", "orally"], ["đường uống", "bằng đường uống"]),
    "iv": (["intravenously", "into a vein"], ["tiêm tĩnh mạch", "đường tĩnh mạch"]),
    "im": (["intramuscularly", "into a muscle"], ["tiêm bắp"]),
    "sc": (["under the skin", "subcutaneously"], ["tiêm dưới da"]),
}
FORMS = {
    "tablet": ("tablet", "tablets", "viên"),
    "drop": ("drop", "drops", "giọt"),
    "puff": ("puff", "puffs", "nhát xịt"),
    "sachet": ("sachet", "sachets", "gói"),
}


def _amount(rng):
    unit = rng.choices(["mg", "mcg", "g", "ml", "iu"], weights=[8, 2, 1, 1, 2])[0]
    values = {
        "mg": [2.5, 5, 15, 30, 60, 120, 150, 300, 450, 600, 750],
        "mcg": [2.5, 18, 50, 250, 400],
        "g": [1, 2, 3],
        "ml": [3, 5, 20],
        "iu": [5, 10, 40, 100000],
    }
    return rng.choice(values[unit]), unit


def _dose(rng):
    d, amount, (rate, en_f, vi_f), days = rng.choice(TEST_DRUGS), _amount(rng), rng.choice(TEST_FREQUENCIES), rng.choice([4, 6, 8, 15, 21, 30])
    if amount[1] == "iu":
        d = rng.choice(TEST_UNIT_DRUGS)
    en = rng.choice(
        ["Over the next {n} days, use {d} {a} {f}.", "Treatment: {d}, {a}, {f}, {n} days in total.", "You will need {a} of {d} {f} during these {n} days."]
    )
    vi = rng.choice(["Trong {n} ngày tới, dùng {d} {a}, {f}.", "Điều trị: {d}, {a}, {f}, tổng cộng {n} ngày.", "Bạn cần dùng {d} {a}, {f}, suốt {n} ngày này."])
    return item("dose", en.format(d=d[0], a=show(amount, "en"), f=rng.choice(en_f), n=days), vi.format(d=d[1], a=show(amount, "vi"), f=rng.choice(vi_f), n=days),
                drugs=[d], amounts=[amount, (days, "day")], rate=rate)  # fmt: skip


def _route(rng):
    d, amount, key = rng.choice(TEST_DRUGS), _amount(rng), rng.choice(list(ROUTES))
    if amount[1] == "iu":
        d = rng.choice(TEST_UNIT_DRUGS)
    en_r, vi_r = ROUTES[key]
    en = rng.choice(["This dose of {d}, {a}, goes {r}.", "Please administer {a} of {d} {r}.", "The ward gives {d} {a} {r}."])
    vi = rng.choice(["Liều {d} này, {a}, được dùng {r}.", "Hãy cho dùng {d} {a} {r}.", "Khoa cho dùng {d} {a} {r}."])
    return item("route", en.format(d=d[0], a=show(amount, "en"), r=rng.choice(en_r)), vi.format(d=d[1], a=show(amount, "vi"), r=rng.choice(vi_r)),
                drugs=[d], amounts=[amount], route=key)  # fmt: skip


def _contraindication(rng):
    d, (c_en, c_vi) = rng.choice(TEST_DRUGS), rng.choice(CONDITIONS)
    en = rng.choice(["If you have {c}, you must not take {d}.", "Doctors do not prescribe {d} for people with {c}.", "With {c}, {d} should not be used."])
    vi = rng.choice(["Nếu bạn bị {c} thì không được uống {d}.", "Bác sĩ không kê {d} cho người bị {c}.", "Khi bị {c}, không nên dùng {d}."])
    return item("contraindication", en.format(d=d[0], c=c_en), vi.format(d=d[1], c=c_vi), drugs=[d], **{"not": 1})


def _two_nots(rng):
    d, other = rng.sample(TEST_DRUGS, 2)
    en, vi = rng.choice(
        [
            ("Do not crush {d}, and do not mix it with {e}.", "Không nghiền {d} và không trộn chung với {e}."),
            ("You must not skip {d}, and you must not add {e}.", "Bạn không được bỏ liều {d} và không được tự thêm {e}."),
            ("If there is no fever, do not take {d}; do not switch to {e}.", "Nếu không sốt thì không uống {d}; không đổi sang {e}."),
        ]
    )
    nots = 3 if "no fever" in en else 2
    return item("two_nots", en.format(d=d[0], e=other[0]), vi.format(d=d[1], e=other[1]), drugs=[d, other], **{"not": nots})


def _two_drugs(rng):
    d, e = rng.sample(TEST_DRUGS, 2)
    a, b = _amount(rng), _amount(rng)
    while a == b or "iu" in (a[1], b[1]):
        a, b = _amount(rng), _amount(rng)
    en, vi = rng.choice(
        [
            ("At bedtime you take {d} {a} and {e} {b}.", "Trước khi ngủ bạn uống {d} {a} và {e} {b}."),
            ("The discharge list has {d} {a}, and {e} {b}.", "Giấy ra viện ghi {d} {a}, và {e} {b}."),
            ("Pack {a} of {d} and {b} of {e}.", "Chuẩn bị {a} {d} và {b} {e}."),
        ]
    )
    return item("two_drugs", en.format(d=d[0], e=e[0], a=show(a, "en"), b=show(b, "en")), vi.format(d=d[1], e=e[1], a=show(a, "vi"), b=show(b, "vi")),
                drugs=[d, e], amounts=[a, b], bound=[(d, a), (e, b)])  # fmt: skip


def _form(rng):
    key, count, (rate, en_f, vi_f) = rng.choice(list(FORMS)), rng.choice([2, 3, 4, 6, 8]), rng.choice(TEST_FREQUENCIES[:3])
    _, many, vi_form = FORMS[key]
    if rng.random() < 0.5:
        hours = rng.choice([12, 24])
        return item("form", f"In {hours} hours, never exceed {count} {many}.", f"Trong {hours} giờ, không bao giờ dùng quá {count} {vi_form}.",
                    amounts=[(hours, "hour")], forms=[(count, key)], **{"not": 1})  # fmt: skip
    f_en, f_vi = rng.choice(en_f), rng.choice(vi_f)
    return item(
        "form", f"Each time, use {count} {many}; do this {f_en}.", f"Mỗi lần dùng {count} {vi_form}; làm như vậy {f_vi}.", forms=[(count, key)], rate=rate
    )


def _limit(rng):
    d, age, amount = rng.choice(TEST_DRUGS), rng.choice([3, 5, 8, 15, 17, 75]), _amount(rng)
    if rng.random() < 0.5:
        return item("limit", f"Nobody younger than {age} years should be given {d[0]}.", f"Không cho người dưới {age} tuổi dùng {d[1]}.",
                    drugs=[d], amounts=[(age, "year")], **{"not": 1})  # fmt: skip
    if amount[1] == "iu":
        d = rng.choice(TEST_UNIT_DRUGS)
    return item("limit", f"The total of {d[0]} must not exceed {show(amount, 'en')} per 24 hours.", f"Tổng liều {d[1]} không được quá {show(amount, 'vi')} trong 24 giờ.",
                drugs=[d], amounts=[amount, (24, "hour")], **{"not": 1})  # fmt: skip


def build_test() -> list[dict]:
    """400 template items; 100 real sentences per language are added by scripts/build_gloss_sets.py."""
    makers = [(_dose, 110), (_route, 60), (_contraindication, 60), (_two_nots, 35), (_two_drugs, 55), (_form, 45), (_limit, 35)]
    # The two-nots and limit patterns are few; the seed fixes which sentences come out.
    return collect(makers, random.Random(23), set())
