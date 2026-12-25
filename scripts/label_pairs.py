"""The pairs the labeller is shown, from the source sentences and what each translator made of them.

    python scripts/label_pairs.py SOURCES.jsonl OUT_FOLDER SIZE TRANSLATIONS.jsonl [...]

Writes OUT_FOLDER/pairs-NN.jsonl, at most SIZE pairs each, one Kaggle run per file. A pair is named
SYSTEM:SOURCE_ID, the name prepare_tagger_data.py looks for. Order follows a digest of the name, so
every part holds a mix of systems and directions and a run that stops early leaves no system out.
"""

import hashlib
import json
import sys
from pathlib import Path


def load(path) -> list[dict]:
    return [json.loads(line) for line in Path(path).open(encoding="utf-8")]


def pairs(sources: list[dict], translated: list[dict]) -> list[dict]:
    known = {r["id"]: r for r in sources}
    out = {}
    for row in translated:
        name, source = f"{row['system']}:{row['id']}", known[row["id"]]
        if name in out:
            raise SystemExit(f"{name} is translated twice")
        if row["translation"].strip():
            out[name] = {"id": name, "lang": source["lang"], "text": source["text"], "translation": row["translation"]}
    return sorted(out.values(), key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest())


def parts(rows: list, size: int) -> list[list]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


def main(argv: list[str]) -> None:
    sources, out, size, *translations = argv
    rows = pairs(load(sources), [r for path in translations for r in load(path)])
    Path(out).mkdir(parents=True, exist_ok=True)
    for n, part in enumerate(parts(rows, int(size)), 1):
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in part)
        Path(out, f"pairs-{n:02}.jsonl").write_text(text, encoding="utf-8")
    print(len(rows), "pairs in", len(parts(rows, int(size))), "files")


if __name__ == "__main__":
    main(sys.argv[1:])
