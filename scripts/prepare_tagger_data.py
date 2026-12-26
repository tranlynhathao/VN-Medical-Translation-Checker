"""Join sources, translations and labels into the training and checking rows.

    python scripts/prepare_tagger_data.py SOURCES.jsonl OUT LABELS.jsonl TRANSLATIONS.jsonl [...]

A labeller's row has id "SYSTEM:SOURCE_ID". A pair whose answer could not be read, or whose quotes
were all missing from the text, is left out and named, with the reason, in left_out.json. "rules" says whether the page's checker flags the pair.
"""

import json
import sys
from collections import Counter
from pathlib import Path

from medmt.checker import check_all


def load(path: str) -> list[dict]:
    return [json.loads(line) for line in Path(path).open(encoding="utf-8")]


def join(sources: list[dict], translations: list[dict], labels: list[dict]) -> tuple[list[dict], Counter, dict]:
    source = {r["id"]: r for r in sources}
    label = {r["id"]: r for r in labels}
    rows, left_out, unusable = [], Counter(), {}
    for t in translations:
        name = f"{t['system']}:{t['id']}"
        got, src = label.get(name), source[t["id"]]
        if got is None:
            left_out["not labelled"] += 1
        elif got["level"] is None or (got["missing"] and not got["spans"]):
            left_out["answer not usable"] += 1
            unusable[name] = "level not readable" if got["level"] is None else "no quoted span found in the text"
        else:
            rows.append({"id": name, "lang": src["lang"], "part": src["part"], "source": src["text"], "translation": t["translation"],
                         "level": got["level"], "spans": got["spans"], "origin": "real"})  # fmt: skip
    return rows, left_out, unusable


def main(argv: list[str]) -> None:
    sources, out, labels, *translations = argv
    rows, left_out, unusable = join(load(sources), [r for p in translations for r in load(p)], load(labels))
    for row, found in zip(rows, check_all([(r["source"], r["translation"], r["lang"]) for r in rows]), strict=True):
        row["rules"] = bool(found)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for part in ("train", "check"):
        chosen = [r for r in rows if r["part"] == part]
        (out / f"{part}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in chosen), encoding="utf-8")
        print(part, len(chosen), dict(Counter(f"{r['lang']}:{r['level']}" for r in chosen)))
    (out / "left_out.json").write_text(json.dumps(unusable, indent=1) + "\n", encoding="utf-8")
    print("left out", dict(left_out), unusable)


if __name__ == "__main__":
    main(sys.argv[1:])
