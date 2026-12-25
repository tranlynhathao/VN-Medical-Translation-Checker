"""The label gate: build the pairs a labeller is shown, or score what it said.

python scripts/label_gate.py pairs TRIAL.jsonl PAIRS.jsonl
python scripts/label_gate.py score READER_A.jsonl READER_B.jsonl LABELS.jsonl
"""

import json
import sys
from pathlib import Path

from medmt.errors import gate


def load(path: str) -> list[dict]:
    return [json.loads(line) for line in Path(path).open(encoding="utf-8")]


def key(row: dict) -> str:
    return f"{row['direction']}:{row['line']}"


def main(argv: list[str]) -> None:
    if argv[0] == "pairs":
        rows = [{"id": key(r), "lang": r["direction"][:2], "text": r["source"], "translation": r["translation"]} for r in load(argv[1])]
        Path(argv[2]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(len(rows), "pairs")
        return
    first, second = ({key(r): r["verdict"] for r in load(p)} for p in argv[1:3])
    labels = load(argv[3])
    result = gate(first, second, {r["id"]: r["level"] for r in labels})
    result |= {"labelled": len(labels), "quoted": sum(r["quoted"] for r in labels), "quotes_not_found": sum(r["missing"] for r in labels)}
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
