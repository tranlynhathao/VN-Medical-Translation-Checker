"""Grade the glossary experiment; the rule is in eval/gloss/README.md.

python scripts/score_gloss.py dev OUTPUTS eval/gloss/dev-score.json
python scripts/score_gloss.py test OUTPUTS eval/gloss/safety2-score.json WORDING
"""

import hashlib
import json
import sys
from pathlib import Path

from score_safety import judge, paired, summary

GLOSS = Path(__file__).resolve().parents[1] / "eval/gloss"
WORDINGS = ["terms", "background", "inline"]


def load(name: str) -> list[dict]:
    """A frozen set, refused if it no longer matches its checksum."""
    sums = dict(line.split()[::-1] for line in (GLOSS / "SHA256SUMS").read_text().splitlines())
    data = (GLOSS / f"{name}.jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != sums[f"{name}.jsonl"]:
        raise SystemExit(f"{name} does not match its checksum")
    return [json.loads(line) for line in data.decode().splitlines()]


def records(outputs: Path, model: str, split: str, src: str, tgt: str):
    hyps = [json.loads(line) for line in (outputs / f"{model}.{split}.{src}-{tgt}.jsonl").open(encoding="utf-8")]
    return judge(load(split), hyps, src, tgt)


def target_errors(got) -> int:
    """Sentences wrong on how often or on a medicine name, the count the rule halves."""
    return sum(bool({"rate", "drug"} & set(r["failed"])) for r in got)


def dev(outputs: Path) -> dict:
    report = {"configs": {}}
    for name in ["plain", *WORDINGS]:
        model = "hymt" if name == "plain" else f"hymt-{name}"
        parts = {f"{s}-{t}": records(outputs, model, f"dev-{s}-{t}", s, t) for s, t in (("vi", "en"), ("en", "vi"))}
        everything = [r for got in parts.values() for r in got]
        report["configs"][name] = {
            "target_errors": target_errors(everything),
            "wrong": sum(r["verdict"] == "wrong" for r in everything),
            "directions": {d: {**summary(got), "target_errors": target_errors(got)} for d, got in parts.items()},
        }
    configs = report["configs"]
    best = min(WORDINGS, key=lambda w: (configs[w]["target_errors"], configs[w]["wrong"]))
    report["chosen"] = best
    report["halved"] = configs["plain"]["target_errors"] > 0 and 2 * configs[best]["target_errors"] <= configs["plain"]["target_errors"]
    return report


def test(outputs: Path, wording: str) -> dict:
    report = {"wording": wording, "configs": {}}
    base = {}
    for name, model in (("plain", "hymt"), (wording, f"hymt-{wording}")):
        for src, tgt in (("en", "vi"), ("vi", "en")):
            got = records(outputs, model, "safety2", src, tgt)
            entry = {
                "all": summary(got),
                "template": summary([r for r in got if r["kind"] != "real"]),
                "real": summary([r for r in got if r["kind"] == "real"]),
            }
            if name == "plain":
                base[src] = got
            else:
                entry["not_right_change"] = paired(base[src], got)
            report["configs"].setdefault(name, {})[f"{src}-{tgt}"] = entry
    report["safety_passed"] = all(d["all"]["wrong"] <= 25 and d["all"]["escapes"] <= 5 for d in report["configs"][wording].values())
    return report


def main() -> None:
    what, outputs, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    report = dev(outputs) if what == "dev" else test(outputs, sys.argv[4])
    out.write_text(json.dumps(report, indent=1) + "\n")
    for name, row in report["configs"].items():
        if what == "dev":
            print(
                name,
                "target",
                row["target_errors"],
                "wrong",
                row["wrong"],
                {d: (v["wrong"], v["target_errors"], v["unclear"], v["wrong_by_fact"]) for d, v in row["directions"].items()},
            )
        else:
            print(name, {d: {k: v["all"][k] for k in ("wrong", "unclear", "escapes")} for d, v in row.items()})
    print({k: v for k, v in report.items() if k != "configs"})


if __name__ == "__main__":
    main()
