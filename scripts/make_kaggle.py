"""Write one Kaggle kernel folder: a single private script that holds its code and data.

    python scripts/make_kaggle.py translate FOLDER OWNER/NAME --system hyq4 --rows SOURCES.jsonl [--limit 50]
    python scripts/make_kaggle.py label FOLDER OWNER/NAME --system label27 --rows PAIRS.jsonl [--limit 10] [--gpu]
    python scripts/make_kaggle.py fit FOLDER OWNER/NAME --data DIR --picked PICKED.json [--runs real-full:0 ...] [--per-card 2] [--steps 200] [--epochs 4]

NAME is a plain code; nothing in it says what the job is about.
"""

import argparse
import base64
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "translate": ("kaggle/common.py", "kaggle/translate.py"),
    "label": ("kaggle/common.py", "src/medmt/errors.py", "kaggle/label.py"),
}
# Training keeps the repository's layout, which the trainer reads its pins from.
TRAINER = ("src/medmt/__init__.py", "src/medmt/errors.py", "src/medmt/inject.py", "src/medmt/tagger.py", "scripts/train_tagger.py", "scripts/errfind_pins.json")
ALL_RUNS = [f"{arm}:{seed}" for arm in ("real-half", "real-full") for seed in (0, 1, 2)]
LOADER = """import base64, gzip, json, sys
from pathlib import Path

PACKED = "{packed}"
job = json.loads(gzip.decompress(base64.b64decode(PACKED)))
here = Path("pkg")
here.mkdir(exist_ok=True)
for name, source in job["modules"].items():
    (here / name).parent.mkdir(parents=True, exist_ok=True)
    (here / name).write_text(source, encoding="utf-8")
sys.path.insert(0, str(here.resolve()))
from {job} import main  # noqa: E402

main(job["payload"], Path("out.jsonl"))
"""


def pick(rows: list[dict], limit: int) -> list[dict]:
    """The first `limit` rows, half of them in each direction."""
    if not limit:
        return rows
    return [r for lang in ("en", "vi") for r in [x for x in rows if x["lang"] == lang][: limit // 2]]


def script(job: str, payload: dict) -> str:
    files = {Path(p).name: p for p in MODULES[job]} if job in MODULES else {p: p for p in TRAINER} | {"fit.py": "kaggle/fit.py"}
    modules = {name: (ROOT / p).read_text(encoding="utf-8") for name, p in files.items()}
    packed = base64.b64encode(gzip.compress(json.dumps({"modules": modules, "payload": payload}, ensure_ascii=False).encode(), mtime=0)).decode()
    return LOADER.format(packed=packed, job=job)


def fit_payload(data: Path, picked: Path) -> dict:
    """The rows to learn from, only if check_data.py passed these very files."""
    ready = json.loads((data / "ready.json").read_text(encoding="utf-8"))
    files = {name: data / name for name in ("train.jsonl", "check.jsonl", "labels.jsonl", "left_out.json")} | {"picked.json": picked}
    digests = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()}
    if ready["problems"]:
        raise SystemExit("not packed, the data failed its checks: " + "; ".join(ready["problems"]))
    if digests != ready["sha256"]:
        raise SystemExit("not packed: the files are not the ones check_data.py passed")
    out = {name: [json.loads(line) for line in files[f"{name}.jsonl"].open(encoding="utf-8")] for name in ("train", "check", "labels")}
    out |= {name: json.loads(files[f"{name}.json"].read_text(encoding="utf-8")) for name in ("picked", "left_out")}
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    return out | {"version": {"code": commit, "sha256": digests}}


def write(folder: Path, kernel: str, job: str, payload: dict, gpu: bool) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "main.py").write_text(script(job, payload), encoding="utf-8")
    name = kernel.split("/")[1]
    meta = {"id": kernel, "title": name, "code_file": "main.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": gpu, "enable_internet": True}  # fmt: skip
    (folder / "kernel-metadata.json").write_text(json.dumps(meta, indent=1) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("job", choices=sorted([*MODULES, "fit"]))
    ap.add_argument("folder", type=Path)
    ap.add_argument("kernel")
    ap.add_argument("--system")
    ap.add_argument("--rows", type=Path)
    ap.add_argument("--data", type=Path, help="fit: train.jsonl and check.jsonl from prepare_tagger_data.py")
    ap.add_argument("--picked", type=Path)
    ap.add_argument("--runs", nargs="+", default=ALL_RUNS)
    ap.add_argument("--per-card", type=int, default=1, help="fit: runs that share one graphics card")
    ap.add_argument("--steps", type=int)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--no-install", action="store_true", help="fit: a trial on this machine, with the packages it has")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--gpu", action="store_true")
    args = ap.parse_args()
    if args.job == "fit":
        payload = fit_payload(args.data, args.picked)
        payload |= {"runs": args.runs, "per_card": args.per_card, "steps": args.steps, "epochs": args.epochs,
                    "install": not args.no_install, "pins": json.loads((ROOT / "scripts/errfind_pins.json").read_text())}  # fmt: skip
        write(args.folder, args.kernel, args.job, payload, True)
        print(args.folder, len(payload["train"]), "training rows", len(payload["check"]), "checking rows", (args.folder / "main.py").stat().st_size, "bytes")
        return
    if not args.system or not args.rows:
        ap.error(f"{args.job} needs --system and --rows")
    rows = [json.loads(line) for line in args.rows.open(encoding="utf-8")]
    keys = ("id", "lang", "text") if args.job == "translate" else ("id", "lang", "text", "translation")
    payload = {
        "system": args.system,
        "gpu": args.gpu,
        "rows": [{k: r[k] for k in keys} for r in pick(rows, args.limit)],
        "pins": json.loads((ROOT / "scripts/errfind_pins.json").read_text()),
    }
    write(args.folder, args.kernel, args.job, payload, args.gpu)
    print(args.folder, len(payload["rows"]), "rows", (args.folder / "main.py").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
