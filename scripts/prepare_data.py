"""Build the clean splits and eval/data.json. Nothing from the final sets is printed."""

import argparse
import json
import random
from pathlib import Path

import pyarrow.parquet as pq

from medmt.data import BLOCK, HeldOut, clean, split_report

ROOT = Path(__file__).resolve().parents[1]


def read_medev(folder: Path, stem_en: str, stem_vi: str):
    en = (folder / stem_en).read_text(encoding="utf-8").split("\n")
    vi = (folder / stem_vi).read_text(encoding="utf-8").split("\n")
    if en[-1] == "" and vi[-1] == "":
        en, vi = en[:-1], vi[:-1]
    if len(en) != len(vi):
        raise SystemExit(f"{stem_en} has {len(en)} lines, {stem_vi} has {len(vi)}")
    return list(zip(en, vi, strict=True))


def read_multimed(folder: Path, prefix: str):
    """Rows of one MultiMed-ST split as (english, vietnamese, document link)."""
    rows = []
    for path in sorted(folder.glob(prefix + "*.parquet")):
        for r in pq.read_table(path).to_pylist():
            if path.name.startswith("english__"):
                rows.append((r["text"], r["Vietnamese"], r["link"]))
            else:
                rows.append((r["English"], r["text"], None))
    return rows


def write(path: Path, pairs, indices):
    with path.open("w", encoding="utf-8") as out:
        for i in indices:
            en, vi = pairs[i]
            out.write(json.dumps({"line": i, "block": i // BLOCK, "en": en, "vi": vi}, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path, help="folder holding medev/ and multimed/")
    ap.add_argument("--blocks", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    medev = args.data / "medev"
    train = read_medev(medev, "train.en.txt", "train.vi.txt")
    dev = read_medev(medev, "val.en.new.txt", "val.vi.new.txt")
    test = read_medev(medev, "test.en.new.txt", "test.vi.new.txt")
    keep_train, keep_dev, counts = clean(train, dev, test)

    out = args.data / "clean"
    out.mkdir(exist_ok=True)
    write(out / "train.jsonl", train, keep_train)
    write(out / "dev.jsonl", dev, keep_dev)
    write(out / "final-medev.jsonl", test, range(len(test)))

    kept = set(keep_dev)
    whole = [b for b in range(len(dev) // BLOCK) if all(i in kept for i in range(b * BLOCK, (b + 1) * BLOCK))]
    chosen = sorted(random.Random(args.seed).sample(whole, args.blocks))
    sample = [i for b in chosen for i in range(b * BLOCK, (b + 1) * BLOCK)]
    write(out / "dev-sample.jsonl", dev, sample)
    write(out / "dev-stop.jsonl", dev, [i for i in keep_dev if i // BLOCK not in set(chosen)][:1000])

    report = {"medev": {"train": split_report(train), "dev": split_report(dev), "test": split_report(test)}}
    report["medev_cleaning"] = counts
    report["dev_sample"] = {"blocks": len(chosen), "lines_per_block": BLOCK, "pairs": len(sample), "seed": args.seed}

    multimed = {}
    for name, prefix in [(f"{lang}_{s}", f"{lang}__{s}") for lang in ("english", "vietnamese") for s in ("train", "eval", "corrected.test")]:
        rows = read_multimed(args.data / "multimed", prefix)
        multimed[name] = split_report([(en, vi) for en, vi, _ in rows]) | {"documents": len({d for *_, d in rows if d})}
    links = {s: {d for *_, d in read_multimed(args.data / "multimed", f"english__{s}")} for s in ("train", "eval", "corrected.test")}
    multimed["english_documents_shared"] = {
        "test_with_train": len(links["corrected.test"] & links["train"]),
        "test_with_eval": len(links["corrected.test"] & links["eval"]),
        "test_documents": len(links["corrected.test"]),
    }
    # The MultiMed test set must not repeat anything the model learns from.
    learned = HeldOut([train[i] for i in keep_train])
    final_rows = read_multimed(args.data / "multimed", "english__corrected.test") + read_multimed(args.data / "multimed", "vietnamese__corrected.test")
    fresh = [(en, vi, d) for en, vi, d in final_rows if not learned.repeats(en) and not learned.repeats(vi)]
    with (out / "final-multimed.jsonl").open("w", encoding="utf-8") as fh:
        for n, (en, vi, d) in enumerate(fresh):
            fh.write(json.dumps({"line": n, "block": d or f"vi-{n // BLOCK}", "en": en, "vi": vi}, ensure_ascii=False) + "\n")
    multimed["test_rows_sharing_text_with_medev_train"] = len(final_rows) - len(fresh)
    multimed["test_rows_kept"] = len(fresh)
    report["multimed"] = multimed
    revisions = args.data / "revisions.json"  # written when the files were downloaded
    if revisions.exists():
        report["revisions"] = json.loads(revisions.read_text())
    (ROOT / "eval/data.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
