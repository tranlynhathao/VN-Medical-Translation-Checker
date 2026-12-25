"""Shared by the scripts that run on a free machine: pinned downloads and a llama.cpp server.

A job file is one script: make_kaggle.py puts this module, the job and its data into it.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
import urllib.request
from pathlib import Path

SCRATCH = Path("/kaggle/tmp") if Path("/kaggle").is_dir() else Path(os.environ.get("TMPDIR", "/tmp")) / "job"


def fetch(url: str, target: Path, bytes_: int, sha256: str) -> Path:
    """Download one file of a known size and digest; look for room first."""
    target.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(target.parent).free
    print(f"{target.name}: {bytes_ / 1e9:.2f} GB, {free / 1e9:.1f} GB free", flush=True)
    if free < bytes_ + 2e9:
        raise SystemExit(f"not enough room for {target.name}")
    subprocess.run(["curl", "-sfL", "--retry", "5", "-o", str(target), url], check=True)
    digest = hashlib.sha256()
    with target.open("rb") as fh:
        while chunk := fh.read(1 << 22):
            digest.update(chunk)
    if target.stat().st_size != bytes_ or digest.hexdigest() != sha256:
        target.unlink()
        raise SystemExit(f"{target.name} is not the pinned file")
    return target


def model(pin: dict) -> Path:
    """All files of a pinned GGUF; the first one is what llama.cpp is given."""
    paths = [
        fetch(f"https://huggingface.co/{pin['repo']}/resolve/{pin['revision']}/{name}", SCRATCH / "models" / Path(name).name, f["bytes"], f["sha256"])
        for name, f in sorted(pin["files"].items())
    ]
    return paths[0]


class Server:
    def __init__(self, pins: dict, gguf: Path, extra: list[str], gpu: bool = False):
        assets = pins["llama.cpp"]["files"]
        names = [n for n in assets if ("cuda" in n) == gpu]
        root = SCRATCH / "llama"
        for name in names:
            got = fetch(assets[name]["url"], SCRATCH / name, assets[name]["bytes"], assets[name]["sha256"])
            with tarfile.open(got) as tar:
                tar.extractall(root, filter="data")
        binary = next(root.rglob("llama-server"))
        folders = sorted({str(p.parent) for p in root.rglob("*.so*")})
        self.log = SCRATCH / "llama-server.log"
        self.proc = subprocess.Popen(
            [str(binary), "-m", str(gguf), "--port", "8793", "--host", "127.0.0.1", "--jinja", *extra],
            env=os.environ | {"LD_LIBRARY_PATH": ":".join(folders)},
            stdout=self.log.open("w"),
            stderr=subprocess.STDOUT,
        )
        for _ in range(1800):
            try:
                urllib.request.urlopen("http://127.0.0.1:8793/health", timeout=2)
                return
            except OSError:
                if self.proc.poll() is not None:
                    break
                time.sleep(2)
        print(self.log.read_text()[-4000:])
        raise SystemExit("llama-server did not start")

    def ask(self, content: str, max_tokens: int, **more) -> str:
        body = {"messages": [{"role": "user", "content": content}], "temperature": 0, "top_k": 1, "seed": 0, "max_tokens": max_tokens, **more}
        request = urllib.request.Request("http://127.0.0.1:8793/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=3600) as answer:
            return json.load(answer)["choices"][0]["message"]["content"] or ""

    def close(self):
        self.proc.terminate()
        self.proc.wait()
