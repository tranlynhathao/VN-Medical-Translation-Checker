"""Write one Kaggle kernel folder: a single private script that holds its code and data.

    python scripts/make_kaggle.py translate FOLDER OWNER/NAME --system hyq4 --rows SOURCES.jsonl [--limit 50]
    python scripts/make_kaggle.py label FOLDER OWNER/NAME --system label27 --rows PAIRS.jsonl [--limit 10] [--gpu]

NAME is a plain code; nothing in it says what the job is about.
"""

import argparse
import base64
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "translate": ("kaggle/common.py", "kaggle/translate.py"),
    "label": ("kaggle/common.py", "src/medmt/errors.py", "kaggle/label.py"),
}
LOADER = """import base64, gzip, json, sys
from pathlib import Path

PACKED = "{packed}"
job = json.loads(gzip.decompress(base64.b64decode(PACKED)))
here = Path("pkg")
here.mkdir(exist_ok=True)
for name, source in job["modules"].items():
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
    modules = {Path(p).name: (ROOT / p).read_text(encoding="utf-8") for p in MODULES[job]}
    packed = base64.b64encode(gzip.compress(json.dumps({"modules": modules, "payload": payload}, ensure_ascii=False).encode(), mtime=0)).decode()
    return LOADER.format(packed=packed, job=job)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("job", choices=sorted(MODULES))
    ap.add_argument("folder", type=Path)
    ap.add_argument("kernel")
    ap.add_argument("--system", required=True)
    ap.add_argument("--rows", required=True, type=Path)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--gpu", action="store_true")
    args = ap.parse_args()
    rows = [json.loads(line) for line in args.rows.open(encoding="utf-8")]
    keys = ("id", "lang", "text") if args.job == "translate" else ("id", "lang", "text", "translation")
    payload = {
        "system": args.system,
        "gpu": args.gpu,
        "rows": [{k: r[k] for k in keys} for r in pick(rows, args.limit)],
        "pins": json.loads((ROOT / "scripts/errfind_pins.json").read_text()),
    }
    args.folder.mkdir(parents=True, exist_ok=True)
    (args.folder / "main.py").write_text(script(args.job, payload), encoding="utf-8")
    name = args.kernel.split("/")[1]
    meta = {"id": args.kernel, "title": name, "code_file": "main.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": args.gpu, "enable_internet": True}  # fmt: skip
    (args.folder / "kernel-metadata.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(args.folder, len(payload["rows"]), "rows", (args.folder / "main.py").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
