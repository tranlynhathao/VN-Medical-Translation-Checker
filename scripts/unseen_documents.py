"""Which sentences of eval/real come from a document the error finder never learns from.

    python scripts/unseen_documents.py MEDLINEPLUS.xml OPENFDA_LABELS.json SOURCES.jsonl GUIDELINE.pdf.txt [...]

Writes eval/real/unseen-documents.json: line numbers and document names only. Reads the source
sentences, never a translation or a verdict.
"""

import json
import sys
from pathlib import Path

from build_error_sources import documents

ROOT = Path(__file__).resolve().parents[1]


def unseen(real: list[dict], lang: str, where: dict, learned: set) -> list[dict]:
    """A sentence counts as unseen only if none of the documents that hold it was learned from."""
    out = []
    for row in real:
        held = sorted(where.get(row[lang], ()))
        if not held:
            raise SystemExit(f"line {row['line']}: no document holds this sentence")
        if not learned & set(held):
            out.append({"line": row["line"], "documents": held})
    return out


def main(argv: list[str]) -> None:
    medline, openfda, sources, *guides = argv
    where = {}
    for _, _, document, sentence in documents(Path(medline), Path(openfda), sorted(guides)):
        where.setdefault(sentence, set()).add(document)
    learned = {r["document"] for r in map(json.loads, Path(sources).open(encoding="utf-8")) if r["part"] == "train"}
    out = {}
    for name, lang in (("en-vi", "en"), ("vi-en", "vi")):
        real = [json.loads(line) for line in (ROOT / f"eval/real/{name}.jsonl").open(encoding="utf-8")]
        out[name] = unseen(real, lang, where, learned)
        print(name, len(out[name]), "of", len(real))
    (ROOT / "eval/real/unseen-documents.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
