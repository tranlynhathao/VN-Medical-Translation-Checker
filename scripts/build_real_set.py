"""eval/real: 300 real sentences for each direction, to be judged by readers, then their checksums.

    python scripts/build_real_set.py MEDLINEPLUS_TOPICS.xml OPENFDA_LABELS.json GUIDELINE.pdf.txt [...]

No sentence of the two safety sets or the development set is taken. Sentences damaged on the way out of a
PDF or an HTML page are dropped by the patterns below and by eval/real/dropped.json, which lists the ones
found by reading the source sentences, before anything was translated. The set is frozen: the script
refuses to overwrite it.
"""

import hashlib
import json
import random
import re
import sys
from pathlib import Path

from build_safety import DOSE, guidelines, medlineplus, sentences

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval/real"
SECTIONS = ("dosage_and_administration", "indications_and_usage", "warnings", "contraindications")
# Route, disease or prohibition words; with a dose, these make a sentence one of the "weighty" half.
WEIGHTY = {
    "en": re.compile(r"\b(?:oral|orally|by mouth|intravenous|intramuscular|subcutaneous|inject\w*|inhal\w*|disease|infection|cancer|failure|impairment|syndrome|diabetes|asthma|hypertension|pneumonia|contraindicated|do not|should not|must not|never|avoid)\b", re.I),
    "vi": re.compile(r"đường uống|tiêm|truyền|xịt|bệnh|hội chứng|nhiễm|suy |ung thư|đái tháo đường|tăng huyết áp|chống chỉ định|không (?:dùng|được|nên|sử dụng)|tránh", re.I),
}  # fmt: skip
# Damage that shows without reading: lost letters ("v n", "m u"), runs of headings, contents lines, references,
# section numbers glued to the sentence.
BROKEN = re.compile(
    r"(?<![\w.])[bcdđkmnpqrstv] [a-zà-ỹ]|\.{4}|…\.|et al|(?:[A-ZÀ-Ỹ]{2,}[ ,]+){3}|^\d|^[a-z]|\d\.\d+\.|\b20[012]\d\b|http|©|\ufffd|[\uf000-\uf8ff]"
)


def labels(path: Path):
    for label in json.loads(path.read_text(encoding="utf-8"))["results"]:
        for section in SECTIONS:
            for part in label.get(section, []):
                yield from sentences(part)


def candidates(pool, lang: str, used: set, rng: random.Random) -> tuple[list[str], list[str]]:
    """Weighty and other sentences in a fixed random order."""
    clean = sorted({s for s in pool if s not in used and s.endswith((".", ";")) and not BROKEN.search(s)})
    weighty = [s for s in clean if DOSE[lang].search(s) or WEIGHTY[lang].search(s)]
    other = sorted(set(clean) - set(weighty))
    rng.shuffle(weighty)
    rng.shuffle(other)
    return weighty, other


def pools(argv: list[str]) -> dict:
    used = set()
    for name in ("safety/safety", "gloss/safety2", "gloss/dev-vi-en", "gloss/dev-en-vi"):
        for line in (ROOT / f"eval/{name}.jsonl").open(encoding="utf-8"):
            row = json.loads(line)
            used |= {row["en"], row["vi"]}
    rng = random.Random(7)
    medline = candidates(medlineplus(Path(argv[0])), "en", used, rng)
    label = candidates(labels(Path(argv[1])), "en", used, rng)
    vi = candidates(guidelines(argv[2:]), "vi", used, rng)
    # (language, source name, weighty how many, other how many)
    return {("en", "openFDA"): (label, 120, 30), ("en", "MedlinePlus"): (medline, 80, 70), ("vi", "Ministry of Health"): (vi, 200, 100)}


def main(argv: list[str]) -> None:
    if (OUT / "SHA256SUMS").exists():
        raise SystemExit(f"{OUT} is frozen")
    dropped = set(json.loads((OUT / "dropped.json").read_text())["sha256"])
    rows = {"en": [], "vi": []}
    for (lang, origin), ((weighty, other), *wanted) in pools(argv).items():
        for part, pool, how_many in zip(("weighty", "other"), (weighty, other), wanted, strict=True):
            kept = [s for s in pool if hashlib.sha256(s.encode()).hexdigest()[:16] not in dropped][:how_many]
            if len(kept) < how_many:
                raise SystemExit(f"only {len(kept)} usable {part} sentences from {origin}")
            rows[lang] += [{"kind": part, "source_of_text": origin, lang: s} for s in kept]
    sums = []
    for lang, name in (("en", "en-vi"), ("vi", "vi-en")):
        random.Random(7).shuffle(rows[lang])
        target = OUT / f"{name}.jsonl"
        target.write_text("".join(json.dumps({"line": k, "block": k, **r}, ensure_ascii=False) + "\n" for k, r in enumerate(rows[lang])), encoding="utf-8")
        sums.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}\n")
        print(name, len(rows[lang]))
    (OUT / "SHA256SUMS").write_text("".join(sums))


if __name__ == "__main__":
    main(sys.argv[1:])
