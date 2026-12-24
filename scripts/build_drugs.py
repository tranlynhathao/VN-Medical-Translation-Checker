"""web/data/drugs.json from a Wikidata export (items with an ATC code, CC0).

Query and command are in eval/README.md.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORD = re.compile(r"[a-z]{5,30}")
# Substances that are ordinary words in a medical text, not a named medicine a reader must see again.
ORDINARY = set(
    "water oxygen nitrogen alcohol ethanol glucose dextrose fructose lactose sucrose sugar honey iron calcium sodium potassium zinc copper magnesium "
    "carbon iodine sulfur silver urea cholesterol protein amino acids vitamin vitamins salts saline starch charcoal ozone helium water talc "
    "fluoride phosphate chloride citrate lactate acetate bicarbonate sulfate nitrate oxide peroxide gelatin collagen albumin lipids vaccine vaccines antacid antacids allergen allergens antigen antigens toxin toxoid serum plasma blood "
    "enzyme enzymes hormone hormones probiotics electrolytes antiseptic disinfectant emollient".split()
)
DRUGLIKE = ("in", "ine", "ol", "ide", "ate", "an", "one", "cillin", "mycin")


def main(export: Path) -> None:
    dictionary = Path("/usr/share/dict/words")
    common = {w.lower() for w in dictionary.read_text().split()} if dictionary.exists() else set()
    groups = []
    for row in json.loads(export.read_text())["results"]["bindings"]:
        labels = [row[k]["value"].lower() for k in ("en", "vi") if k in row]
        aliases = [a.lower() for a in row["alt"]["value"].split("|")]
        names = [n for n in labels if WORD.fullmatch(n) and n not in ORDINARY]
        if not names:
            continue  # a multi-word or ordinary label: its parts are not reliable names
        names += [a for a in aliases if WORD.fullmatch(a) and a not in ORDINARY and (a not in common or a.endswith(DRUGLIKE))]
        groups.append(list(dict.fromkeys(names)))
    groups.sort()
    out = {
        "source": "Wikidata items with an ATC code (property P267), English and Vietnamese labels and aliases, CC0 1.0, fetched 2026-12-24",
        "groups": groups,
    }
    (ROOT / "web/data/drugs.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(len(groups), "medicines,", sum(map(len, groups)), "names")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
