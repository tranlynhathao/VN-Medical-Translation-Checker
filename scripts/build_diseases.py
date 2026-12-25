"""web/data/diseases.json from a Wikidata export (items with a disease classification code, CC0).

Query and command are in eval/README.md.
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Catalogue wording and abbreviations: "Acne, unspecified", "pulpitis NOS (disorder)", "BPAD".
NOISE = re.compile(r"\(|\)|\bNOS\b|unspecified|^[A-Z0-9-]{1,6}$|,")


def names(label: str, aliases: str) -> list[str]:
    found = [unicodedata.normalize("NFC", n).strip() for n in [label, *aliases.split("|")]]
    return list(dict.fromkeys(n.lower() for n in found if len(n) >= 4 and not NOISE.search(n)))


def main(export: Path) -> None:
    entries = []
    for row in json.loads(export.read_text())["results"]["bindings"]:
        entry = {lang: names(row[lang]["value"], row[f"{lang}Alt"]["value"]) for lang in ("en", "vi")}
        if entry["en"] and entry["vi"]:
            entries.append(entry)
    entries.sort(key=lambda e: e["en"])
    out = {
        "source": "Wikidata items with a disease classification code (ICD-10, ICD-10-CM, ICD-9) or typed as a disease, English and Vietnamese labels and aliases, CC0 1.0, fetched 2026-12-25",
        "diseases": entries,
    }
    (ROOT / "web/data/diseases.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(len(entries), "diseases")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
