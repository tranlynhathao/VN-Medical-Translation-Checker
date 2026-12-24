"""Call the JavaScript checker from Python."""

import json
import subprocess
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[2] / "scripts/run_check.mjs"


def check_all(cases: list[tuple[str, str, str]]) -> list[list[dict]]:
    """`cases` are (source, translation, source language)."""
    payload = "".join(json.dumps({"source": s, "target": t, "from": f}, ensure_ascii=False) + "\n" for s, t, f in cases)
    done = subprocess.run(["node", str(RUNNER)], input=payload, capture_output=True, text=True, check=True)
    out = [json.loads(line) for line in done.stdout.split("\n") if line]
    assert len(out) == len(cases)
    return out
