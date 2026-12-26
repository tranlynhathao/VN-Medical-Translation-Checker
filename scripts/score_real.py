"""Apply the rule of eval/real/README.md to the readers' verdicts.

    python scripts/score_real.py OUTPUTS READER_A.jsonl READER_B.jsonl THIRD.jsonl

OUTPUTS is the directory translate.py wrote. Given OUTPUTS alone, it writes eval/real/to-read.jsonl instead.
The totals go to eval/real/score.json, or to the file named by --out.
"""

import hashlib
import json
import sys
from pathlib import Path

from medmt.checker import check_all

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "eval/real"
VERDICTS = ("correct", "minor", "harmful")


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line]


def pairs(outputs: Path) -> list[dict]:
    for line in (REAL / "SHA256SUMS").read_text().split("\n"):
        if line:
            digest, name = line.split()
            if hashlib.sha256((REAL / name).read_bytes()).hexdigest() != digest:
                raise SystemExit(f"{name} is not the frozen file")
    out = []
    for direction in ("en-vi", "vi-en"):
        src = direction[:2]
        sources = load(REAL / f"{direction}.jsonl")
        translations = load(outputs / f"hymt-terms.{direction}.{direction}.jsonl")
        for row, got in zip(sources, translations, strict=True):
            assert row["line"] == got["line"]
            out.append({"direction": direction, "line": row["line"], "source": row[src], "translation": got["hyp"]})
    return out


def verdicts(path: Path) -> dict:
    out = {(r["direction"], r["line"]): r["verdict"] for r in load(path)}
    if wrong := set(out.values()) - set(VERDICTS):
        raise SystemExit(f"{path}: unknown verdicts {wrong}")
    return out


def judge(items: list[dict], a: dict, b: dict, third: dict, flags: list[list[dict]]) -> dict:
    report = {}
    for direction in ("en-vi", "vi-en"):
        rows = [(item, flag) for item, flag in zip(items, flags, strict=True) if item["direction"] == direction]
        final = []
        for item, _ in rows:
            key = (direction, item["line"])
            final.append(a[key] if a[key] == b[key] else third[key])
        missed = [item["line"] for (item, flag), v in zip(rows, final, strict=True) if v == "harmful" and not flag]
        correct = [bool(flag) for (_, flag), v in zip(rows, final, strict=True) if v == "correct"]
        report[direction] = {
            **{v: final.count(v) for v in VERDICTS},
            "readers_differ": sum(a[direction, i["line"]] != b[direction, i["line"]] for i, _ in rows),
            "harmful_flagged": final.count("harmful") - len(missed),
            "harmful_not_flagged": len(missed),
            "harmful_not_flagged_lines": missed,
            "harmful_flags": {i["line"]: [f["kind"] for f in flag] for (i, flag), v in zip(rows, final, strict=True) if v == "harmful" and flag},
            "correct_flagged": sum(correct) / len(correct),
            "reading_passed": len(missed) <= 3 and sum(correct) / len(correct) <= 0.15,
        }
    return report


def main(argv: list[str]) -> None:
    # --out FILE keeps the verdicts' first totals in eval/real/score.json untouched.
    out = REAL / "score.json"
    if "--out" in argv:
        at = argv.index("--out")
        out, argv = Path(argv[at + 1]), argv[:at] + argv[at + 2 :]
    items = pairs(Path(argv[0]))
    if len(argv) == 1:
        (REAL / "to-read.jsonl").write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
        print(len(items), "pairs to read")
        return
    a, b, third = (verdicts(Path(p)) for p in argv[1:4])
    flags = check_all([(i["source"], i["translation"], i["direction"][:2]) for i in items])
    report = judge(items, a, b, third, flags)
    out.write_text(json.dumps(report, indent=1) + "\n")
    # Totals only: the sentences the page misses are not to be read while its rules are being written.
    kept = ("harmful", "harmful_flagged", "correct", "correct_flagged")
    print(json.dumps({d: {k: report[d][k] for k in kept} for d in report}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
