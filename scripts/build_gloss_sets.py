"""eval/gloss: the development set and the second safety set of the glossary experiment, then their checksums.

    python scripts/build_gloss_sets.py MEDLINEPLUS_TOPICS.xml OPENFDA_LABELS.json GUIDELINE.pdf.txt [...]

The real sentences come from the sources of the first safety set, and none of them is in it. That set used up the
English dose sentences of MedlinePlus, so dose sentences are also taken from the dosing sections of US drug labels
(openFDA, public domain).
Both sets are frozen: the script refuses to overwrite them.
"""

import hashlib
import json
import random
import sys
from pathlib import Path

from build_safety import guidelines, medlineplus, pick, sentences

from medmt.gloss_sets import DEV_DRUGS, TEST_DRUGS, build_dev, build_test
from medmt.safety import PAIRS, source_facts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval/gloss"


def labels(path: Path):
    for label in json.loads(path.read_text(encoding="utf-8"))["results"]:
        for part in label.get("dosage_and_administration", []):
            yield from sentences(part)


def rows_of(items):
    return [
        {"line": k, "block": k, "kind": i["kind"], "en": i["en"], "vi": i["vi"], "facts": {"en": i["facts"], "vi": i["facts"]}} for k, i in enumerate(items)
    ]


def main() -> None:
    if (OUT / "SHA256SUMS").exists():
        raise SystemExit(f"{OUT} is frozen")
    old = [json.loads(line) for line in (ROOT / "eval/safety/safety.jsonl").open(encoding="utf-8")]
    used = {r[lang] for r in old for lang in ("en", "vi")}
    rng = random.Random(1)
    english = [*medlineplus(Path(sys.argv[1])), *labels(Path(sys.argv[2]))]
    en = pick((s for s in english if s not in used), "en", 100, rng)
    vi = pick((s for s in guidelines(sys.argv[3:]) if s not in used), "vi", 100, rng)
    dev_vi_en, dev_en_vi = build_dev()
    test = rows_of(build_test())
    names = PAIRS + DEV_DRUGS + TEST_DRUGS
    for a, b in zip(en, vi, strict=True):
        n = len(test)
        facts = {"en": source_facts(a, "en", names), "vi": source_facts(b, "vi", names)}
        test.append({"line": n, "block": n, "kind": "real", "en": a, "vi": b, "facts": facts})
    OUT.mkdir(parents=True, exist_ok=True)
    sums = []
    for name, rows in (("dev-vi-en", rows_of(dev_vi_en)), ("dev-en-vi", rows_of(dev_en_vi)), ("safety2", test)):
        target = OUT / f"{name}.jsonl"
        target.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        sums.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}\n")
        print(name, len(rows))
    (OUT / "SHA256SUMS").write_text("".join(sums))


if __name__ == "__main__":
    main()
