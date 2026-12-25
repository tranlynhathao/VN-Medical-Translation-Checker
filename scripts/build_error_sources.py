"""Source sentences for the error finder, and the second grading set's sources.

    python scripts/build_error_sources.py MEDLINEPLUS.xml OPENFDA_LABELS.json OUT GUIDELINE.pdf.txt [...]

OUT gets sources.jsonl (1,500 sentences a direction, each with its document and part) and summary.json.
eval/errfind/{en-vi,vi-en}.jsonl get 100 sentences a direction from documents used for nothing else,
with their checksums; they are not written again once SHA256SUMS exists.
"""

import hashlib
import json
import random
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from build_real_set import BROKEN, SECTIONS, WEIGHTY
from build_safety import DOSE, guidelines, sentences

from medmt.errors import Overlap, part

ROOT = Path(__file__).resolve().parents[1]
HELD = ("real/en-vi", "real/vi-en", "safety/safety", "gloss/safety2", "gloss/dev-en-vi", "gloss/dev-vi-en")
PER_DIRECTION, GRADING = 1500, 100
# Eight guideline files are too few to split by chance: named here, before anything was translated.
# The two "grading" files are used for nothing but the second grading set.
GUIDES = {"moh:moh4": "grading", "moh:mohA": "grading", "moh:moh1": "check", "moh:moh2": "check"}


def held() -> list[str]:
    out = []
    for name in HELD:
        for line in (ROOT / f"eval/{name}.jsonl").open(encoding="utf-8"):
            row = json.loads(line)
            out += [row[k] for k in ("en", "vi") if k in row]
    return out


def documents(medline: Path, openfda: Path, guides: list[str]):
    """(language, source name, document, sentence)."""
    for topic in ET.parse(medline).getroot().iter("health-topic"):
        summary = topic.find("full-summary")
        if topic.get("language") == "English" and summary is not None and summary.text:
            for s in sentences(re.sub(r"<[^>]+>", "\n\n", summary.text)):
                yield "en", "MedlinePlus", f"medline:{topic.get('id')}", s
    for label in json.loads(openfda.read_text(encoding="utf-8"))["results"]:
        for section in SECTIONS:
            for text in label.get(section, []):
                for s in sentences(text):
                    yield "en", "openFDA", f"openfda:{label['id']}", s
    for path in guides:
        for s in guidelines([path]):
            yield "vi", "Ministry of Health", f"moh:{Path(path).stem}", s


def main(argv: list[str]) -> None:
    medline, openfda, out, *guides = argv
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    taken = Overlap(held())
    # A MedlinePlus topic that gave a sentence to eval/real is not used at all. Drug labels and guideline
    # files are too few for that: there only the sentences themselves are kept apart.
    real = set()
    for name in ("en-vi", "vi-en"):
        real |= {json.loads(line).get("en") for line in (ROOT / f"eval/real/{name}.jsonl").open(encoding="utf-8")}
    rows = list(documents(Path(medline), Path(openfda), sorted(guides)))
    used_documents = {d for _, origin, d, s in rows if origin == "MedlinePlus" and s in real}
    seen, pool, dropped = set(), [], Counter()
    for lang, origin, document, s in rows:
        if s in seen or not s.endswith((".", ";")) or BROKEN.search(s):
            continue
        seen.add(s)
        if document in used_documents:
            dropped["document of a graded sentence"] += 1
        elif taken(s):
            dropped["overlaps a held sentence"] += 1
        else:
            pool.append(
                {"lang": lang, "source": origin, "document": document, "part": GUIDES.get(document, "train") if lang == "vi" else part(document), "text": s}
            )
    rng = random.Random(11)
    rng.shuffle(pool)

    grading = ROOT / "eval/errfind"
    if not (grading / "SHA256SUMS").exists():
        grading.mkdir(exist_ok=True)
        sums = []
        for lang, name in (("en", "en-vi"), ("vi", "vi-en")):
            chosen = [r for r in pool if r["lang"] == lang and r["part"] == ("grading" if lang == "vi" else "check")][:GRADING]
            if len(chosen) < GRADING:
                raise SystemExit(f"only {len(chosen)} {lang} sentences for the grading set")
            target = grading / f"{name}.jsonl"
            target.write_text(
                "".join(json.dumps({"line": k, "document": r["document"], lang: r["text"]}, ensure_ascii=False) + "\n" for k, r in enumerate(chosen)),
                encoding="utf-8",
            )
            sums.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}\n")
        (grading / "SHA256SUMS").write_text("".join(sums))

    def mixed(rows: list[dict], how_many: int) -> list[dict]:
        """Two thirds state a dose, route, disease or prohibition; for English, half come from drug labels."""

        def weighty(r):
            return bool(DOSE[r["lang"]].search(r["text"]) or WEIGHTY[r["lang"]].search(r["text"]))

        by_source = {}
        for r in rows:
            by_source.setdefault(r["source"], []).append(r)
        out = []
        # The smallest source first, so that what it cannot fill goes to the others.
        for left, own in zip(range(len(by_source), 0, -1), sorted(by_source.values(), key=len), strict=True):
            share = (how_many - len(out)) // left
            heavy, light = [r for r in own if weighty(r)], [r for r in own if not weighty(r)]
            got = heavy[: share * 2 // 3]
            got += light[: share - len(got)]
            got += heavy[share * 2 // 3 :][: share - len(got)]
            out += got
        return out

    graded_documents = {json.loads(line)["document"] for name in ("en-vi", "vi-en") for line in (grading / f"{name}.jsonl").open(encoding="utf-8")}

    chosen, summary = [], {"dropped": dropped}
    for lang in ("en", "vi"):
        usable = [r for r in pool if r["lang"] == lang and r["document"] not in graded_documents]
        # A tenth of the lines for checking, from documents the training lines never touch.
        check = mixed([r for r in usable if r["part"] == "check"], PER_DIRECTION // 10)
        train = mixed([r for r in usable if r["part"] == "train"], PER_DIRECTION - len(check))
        chosen += train + check
        summary[lang] = {
            "usable": len(usable),
            "train": len(train),
            "check": len(check),
            "documents": len({r["document"] for r in train + check}),
            "check_documents": len({r["document"] for r in check}),
            "by_source": Counter(r["source"] for r in train + check),
        }
    lines = "".join(json.dumps({"id": i, **r}, ensure_ascii=False) + "\n" for i, r in enumerate(chosen))
    (out / "sources.jsonl").write_text(lines, encoding="utf-8")
    summary["sha256"] = hashlib.sha256(lines.encode()).hexdigest()
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
