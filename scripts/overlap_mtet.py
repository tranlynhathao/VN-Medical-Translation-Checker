"""How much of the held-out text is already in MTet, one of the two corpora envit5 was trained on.

    python scripts/overlap_mtet.py DATA_CLEAN eval/mtet-overlap.json

MTet is read row by row over the network from a Hub copy (the official training files answer 403);
nothing is stored. Only counts are printed. Line numbers are written for the development sample alone.
A held-out sentence counts as seen when it appears in MTet, or half of its 8-word runs do.
"""

import json
import sys
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import HfApi, HfFileSystem

from medmt.data import COVER, runs, sentence

REPO, REVISION = "phongmt184172/mtet", "refs/convert/parquet"
SETS = ["dev-sample", "dev", "final-medev", "final-multimed"]


def main() -> None:
    clean, out = Path(sys.argv[1]), Path(sys.argv[2])
    texts = []  # (set, line, side, sentence, runs)
    for name in SETS:
        folder = clean.parent / "final" if name.startswith("final") else clean
        for line in (folder / f"{name}.jsonl").open(encoding="utf-8"):
            row = json.loads(line)
            for side in ("en", "vi"):
                texts.append((name, row["line"], side, sentence(row[side]), runs(row[side])))
    by_sentence, by_run = {}, {}
    for i, (*_, s, r) in enumerate(texts):
        if s:
            by_sentence.setdefault(s, []).append(i)
        for run in r:
            by_run.setdefault(run, []).append(i)

    exact, found = set(), [set() for _ in texts]
    commit = HfApi().dataset_info(REPO, revision=REVISION).sha
    fs = HfFileSystem()
    files = sorted(fs.glob(f"datasets/{REPO}/default/train/*.parquet", revision=commit))
    rows = 0
    for n, path in enumerate(files):
        with fs.open(path, "rb", revision=commit, block_size=1 << 23) as fh:
            for batch in pq.ParquetFile(fh).iter_batches(batch_size=20_000, columns=["translation"]):
                for pair in batch.column(0).to_pylist():
                    rows += 1
                    for text in (pair["source"], pair["target"]):
                        exact.update(by_sentence.get(sentence(text), ()))
                        for run in runs(text):
                            for i in by_run.get(run, ()):
                                found[i].add(run)
        print(f"file {n + 1}/{len(files)}: {rows:,} rows", flush=True)

    seen = {i for i, (*_, r) in enumerate(texts) if i in exact or (r and len(found[i]) / len(r) >= COVER)}
    report = {"source": REPO, "revision": commit, "rows_read": rows, "rule": "sentence in MTet, or at least half of its 8-word runs", "sets": {}}
    for name in SETS:
        mine = [(i, t) for i, t in enumerate(texts) if t[0] == name]
        pairs = {t[1] for _, t in mine}
        hit = {t[1] for i, t in mine if i in seen}
        report["sets"][name] = {
            "pairs": len(pairs),
            "pairs_seen": len(hit),
            "share": round(len(hit) / len(pairs), 4),
            "english_side_seen": len({t[1] for i, t in mine if i in seen and t[2] == "en"}),
            "vietnamese_side_seen": len({t[1] for i, t in mine if i in seen and t[2] == "vi"}),
        }
        if name == "dev-sample":
            report["sets"][name]["lines_seen"] = sorted(hit)
        if name.startswith("final"):
            # Line numbers only, kept beside the final sets: the final sample is drawn outside them.
            (clean.parent / "final" / f"{name}.seen-in-mtet.json").write_text(json.dumps(sorted(hit)))
    out.write_text(json.dumps(report, indent=1) + "\n")
    for name, got in report["sets"].items():
        print(name, {k: v for k, v in got.items() if k != "lines_seen"})


if __name__ == "__main__":
    main()
