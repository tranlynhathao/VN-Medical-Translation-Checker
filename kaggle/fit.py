"""Train the error finder's arms and seeds in one session, `per_card` runs on each graphics card at a time.

PAYLOAD: train, check (rows from prepare_tagger_data.py), picked, runs, per_card, steps, epochs, pins.
Each run keeps its history, best weights, tokenizer and per-pair checking scores in runs/ARM-SEED;
seed 0 also keeps the 8-bit ONNX file, its own scores and thresholds. times.json is written as
the runs end.
"""

import hashlib
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ARMS = {"real-half": ("real", True), "real-full": ("real", False), "planted-full": ("planted", False)}
# What the trainer was tested with; torch is the image's own.
PACKAGES = ["transformers==5.27.1", "tokenizers==0.23.3", "onnx==1.19.1", "onnxruntime==1.23.2"]


def arguments(run: str, data: Path, out: Path, payload: dict) -> list[str]:
    arm, seed = run.rsplit(":", 1)
    kind, halved = ARMS[arm]
    args = [str(data), str(out / f"{arm}-{seed}"), "--arm", kind, "--seed", seed, "--epochs", str(payload["epochs"])]
    args += ["--half", str(data / "picked.json")] if halved else []
    args += ["--steps", str(payload["steps"])] if payload["steps"] else []
    return args


def cards() -> list[str]:
    try:
        asked = subprocess.run(["nvidia-smi", "--query-gpu=index", "--format=csv,noheader"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return []
    return asked.stdout.split()


def watch(peak: dict, stop: threading.Event) -> None:
    """The most memory each card has held, in MiB."""
    while not stop.wait(5):
        asked = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
        for line in asked.stdout.splitlines():
            card, used = (part.strip() for part in line.split(","))
            peak[card] = max(peak.get(card, 0), int(used))


def main(payload: dict, out: Path) -> None:
    out = out.resolve().parent  # the loader names a file; this job leaves a folder of runs beside it
    here = Path(__file__).resolve().parent
    found = cards()
    if payload["install"]:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *PACKAGES], check=True)
    # Without USE_HUB_KERNELS=NO an image that has the `kernels` package swaps in unpinned CUDA code from the
    # Hub, and the model can then not be moved to the CPU for export.
    env = os.environ | {"PYTHONPATH": str(here / "src"), "TOKENIZERS_PARALLELISM": "false", "USE_HUB_KERNELS": "NO"}
    data, runs = out / "data", out / "runs"
    data.mkdir(parents=True, exist_ok=True)
    runs.mkdir(exist_ok=True)
    digests = {}
    for name in ("train", "check"):
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in payload[name])
        (data / f"{name}.jsonl").write_text(text, encoding="utf-8")
        digests[name] = hashlib.sha256(text.encode()).hexdigest()
    (data / "picked.json").write_text(json.dumps(payload["picked"]), encoding="utf-8")
    # Once, so that the runs beside each other do not fetch the same files.
    pin = payload["pins"]["tagger"]
    fetch = f"from huggingface_hub import snapshot_download; snapshot_download({pin['repo']!r}, revision={pin['revision']!r})"
    subprocess.run([sys.executable, "-c", fetch], check=True, env=env)

    waiting = queue.Queue()
    for run in payload["runs"]:
        waiting.put(run)
    done, peak, stop, begun = {}, {}, threading.Event(), time.time()

    def work(card):
        while True:
            try:
                run = waiting.get_nowait()
            except queue.Empty:
                return
            name, started = run.replace(":", "-"), time.time()
            with (runs / f"{name}.log").open("w") as log:
                code = subprocess.run(
                    [sys.executable, str(here / "scripts/train_tagger.py"), *arguments(run, data, runs, payload)],
                    env=env if card is None else env | {"CUDA_VISIBLE_DEVICES": card},
                    stdout=log,
                    stderr=subprocess.STDOUT,
                ).returncode
            (runs / name / "model.full.onnx").unlink(missing_ok=True)  # four times the 8-bit file, which is what ships
            done[run] = {"card": card, "seconds": round(time.time() - started), "exit": code}
            print(run, json.dumps(done[run]), flush=True)
            if code:
                print((runs / f"{name}.log").read_text()[-4000:], flush=True)
            told = {"cards": found, "runs": done, "peak_mib": peak, "seconds": round(time.time() - begun), "data_sha256": digests}
            (out / "times.json").write_text(json.dumps(told, indent=1) + "\n")

    if found:
        threading.Thread(target=watch, args=(peak, stop), daemon=True).start()
    # Each run is its own process with its own seed, so sharing a card changes the time and not the result.
    workers = [threading.Thread(target=work, args=(card,)) for card in (found or [None]) for _ in range(payload["per_card"])]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    stop.set()
    failed = sorted(run for run in payload["runs"] if done.get(run, {}).get("exit") != 0)
    print(json.dumps({"seconds": round(time.time() - begun), "peak_mib": peak, "failed": failed}))
    if failed:
        raise SystemExit(f"{len(failed)} runs failed")
