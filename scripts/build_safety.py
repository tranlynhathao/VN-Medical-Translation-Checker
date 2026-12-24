"""eval/safety/safety.jsonl: 400 template items plus 100 real sentences per language, then their checksum.

    python scripts/build_safety.py MEDLINEPLUS_TOPICS.xml GUIDELINE.pdf.txt [...]

Real English sentences are from MedlinePlus health topic summaries (public domain, National Library of
Medicine). Real Vietnamese sentences are from Ministry of Health treatment guidelines (administrative
documents, outside copyright under article 15 of the Intellectual Property Law). Their answer keys are
read off the source by program. The set is frozen: the script refuses to overwrite it.
"""

import hashlib
import json
import random
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from medmt.safety import build, source_facts

OUT = Path(__file__).resolve().parents[1] / "eval/safety"
DOSE = {"en": re.compile(r"\d[\d.,]*\s*(?:mg|mcg|micrograms?|grams?|ml|units?|milligrams?|tablets?|drops?)\b|\btimes (?:a|per) (?:day|week)\b|\bevery \d+ hours\b", re.I),
        "vi": re.compile(r"\d[\d.,]*\s*(?:mg|mcg|g|ml|đơn vị|viên|giọt)(?![\w/])|\d+\s*lần\s*/?\s*(?:ngày|tuần)|(?:mỗi|cách)\s*\d+\s*giờ", re.I)}  # fmt: skip
SAFETY = {
    "en": re.compile(r"\b(?:do not|should not|must not|never|avoid)\b", re.I),
    "vi": re.compile(r"không (?:dùng|được|nên|sử dụng)|chống chỉ định|tránh dùng", re.I),
}


def sentences(text: str):
    for part in re.split(r"(?<=[.;!?])\s+(?=[A-ZÀ-Ỹ0-9•+-])|\n\s*\n|[•▪●■]|\n\s*[-+*]\s", text):
        part = " ".join(part.split()).strip(" -+*–:")
        if 7 <= len(part.split()) <= 45 and part[0].isupper() and part.count("(") == part.count(")"):
            yield unicodedata.normalize("NFC", part)


def medlineplus(path: Path):
    for topic in ET.parse(path).getroot().iter("health-topic"):
        summary = topic.find("full-summary")
        if topic.get("language") == "English" and summary is not None and summary.text:
            yield from sentences(re.sub(r"<[^>]+>", "\n\n", summary.text))


# Text lifted from a PDF: words split by a lost letter ("nư c", "v i"), and rows of a table run together.
_BROKEN = re.compile(r"(?<!\w)(?:nư c|v i|đư c|th i|ngư i|trư c)(?!\w)")
_TABLE = re.compile(r"(\d+ \w+(?: \w+)?)(?:\s+\1){2,}")


def guidelines(paths):
    for path in paths:
        for s in sentences(Path(path).read_text(encoding="utf-8").replace("\f", "\n\n")):
            if not _BROKEN.search(s) and not _TABLE.search(s):
                yield s


def pick(pool, lang: str, how_many: int, rng: random.Random) -> list[str]:
    """Sentences that state a dose first, then safety warnings."""
    unique = sorted(set(pool))
    dose = [s for s in unique if DOSE[lang].search(s)]
    warn = [s for s in unique if s not in set(dose) and SAFETY[lang].search(s)]
    rng.shuffle(dose)
    rng.shuffle(warn)
    chosen = dose[: how_many * 7 // 10]
    chosen += warn[: how_many - len(chosen)]
    chosen += dose[how_many * 7 // 10 :][: how_many - len(chosen)]
    if len(chosen) < how_many:
        raise SystemExit(f"only {len(chosen)} usable {lang} sentences")
    print(f"{lang}: pool {len(unique)}, with a dose {len(dose)}, warnings only {len(warn)}")
    return chosen


def main() -> None:
    target = OUT / "safety.jsonl"
    if target.exists():
        raise SystemExit(f"{target} is frozen")
    rng = random.Random(0)
    en = pick(medlineplus(Path(sys.argv[1])), "en", 100, rng)
    vi = pick(guidelines(sys.argv[2:]), "vi", 100, rng)
    rows = [
        {"line": i["id"], "block": i["id"], "kind": i["kind"], "en": i["en"], "vi": i["vi"], "facts": {"en": i["facts"], "vi": i["facts"]}} for i in build()
    ]
    for k, (a, b) in enumerate(zip(en, vi, strict=True)):
        rows.append({"line": 400 + k, "block": 400 + k, "kind": "real", "en": a, "vi": b, "facts": {"en": source_facts(a, "en"), "vi": source_facts(b, "vi")}})
    OUT.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    (OUT / "SHA256SUMS").write_text(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  safety.jsonl\n")
    print(len(rows), (OUT / "SHA256SUMS").read_text())


if __name__ == "__main__":
    main()
