"""The pairs the labeller is shown, from the source sentences and what each translator made of them.

    python scripts/label_pairs.py [--picked PICKED.json] SOURCES.jsonl OUT_FOLDER SIZE TRANSLATIONS.jsonl [...]

Writes OUT_FOLDER/pairs-NN.jsonl, at most SIZE pairs each, one Kaggle run per file. A pair is named
SYSTEM:SOURCE_ID, the name prepare_tagger_data.py looks for. Order follows a digest of the name, so
every part holds a mix of systems and directions and a run that stops early leaves no system out.
With --picked, only the sentences drawn by pick_label_sentences.py, and each file of translations
must hold every one of them.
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


def drawn(translated: list[dict], picked: dict) -> list[dict]:
    wanted = set(picked["train_half"] + picked["train_rest"] + picked["dev"])
    out = [r for r in translated if r["id"] in wanted]
    missing = wanted - {r["id"] for r in out if r["translation"].strip()}
    if missing:
        raise SystemExit(f"{len(missing)} drawn sentences have no translation")
    return out


def parts(rows: list, size: int) -> list[list]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


def main(argv: list[str]) -> None:
    picked = None
    if argv[0] == "--picked":
        picked, argv = json.loads(Path(argv[1]).read_text(encoding="utf-8")), argv[2:]
    sources, out, size, *translations = argv
    files = [load(path) for path in translations]
    if picked:
        files = [drawn(rows, picked) for rows in files]
    rows = pairs(load(sources), [r for rows_ in files for r in rows_])
    Path(out).mkdir(parents=True, exist_ok=True)
    for n, part in enumerate(parts(rows, int(size)), 1):
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in part)
        Path(out, f"pairs-{n:02}.jsonl").write_text(text, encoding="utf-8")
    print(len(rows), "pairs in", len(parts(rows, int(size))), "files")


if __name__ == "__main__":
    main(sys.argv[1:])
