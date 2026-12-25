"""Have one large open model mark the errors of translated sentences.

PAYLOAD: system (label27 or label35), gpu, rows (id, lang, text, translation), pins.
"""

import json
import statistics
import time
from pathlib import Path

from common import Server, model
from errors import SCHEMA, question, read_answer

STOP_AFTER = 11.3 * 3600


def main(payload: dict, out: Path) -> None:
    pins, rows = payload["pins"], payload["rows"]
    # A labeller newer than the common llama.cpp build has its own.
    pins = pins | {"llama.cpp": pins.get(f"llama.cpp:{payload['system']}", pins["llama.cpp"])}
    # llama.cpp fits the layers to the graphics memory there is and keeps the rest in RAM.
    server = Server(pins, model(pins[payload["system"]]), ["-c", "4096", "--parallel", "1"], gpu=payload["gpu"])
    cpu = Path("/proc/cpuinfo")
    named = [line for line in cpu.read_text().splitlines() if line.startswith("model name")] if cpu.exists() else []
    print(json.dumps({"cpu": named[0].split(":", 1)[1].strip() if named else None, "threads": len(named), "gpu": payload["gpu"]}), flush=True)
    begun, seconds, unreadable = time.time(), [], 0
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            if time.time() - begun > STOP_AFTER:
                break
            started = time.time()
            answer = server.ask(
                question(row["text"], row["translation"], row["lang"]),
                700,
                chat_template_kwargs={"enable_thinking": False},
                response_format={"type": "json_schema", "json_schema": {"name": "errors", "strict": True, "schema": SCHEMA}},
            )
            seconds.append(time.time() - started)
            kept = read_answer(answer, row["text"], row["translation"])
            unreadable += kept["level"] is None
            fh.write(json.dumps({"id": row["id"], "system": payload["system"], "answer": answer, **kept}, ensure_ascii=False) + "\n")
            fh.flush()
            print(f"{len(seconds)} of {len(rows)}: {seconds[-1]:.0f} s", flush=True)
    server.close()
    print(
        json.dumps(
            {
                "system": payload["system"],
                "done": len(seconds),
                "of": len(rows),
                "unreadable": unreadable,
                "median_seconds": round(statistics.median(seconds), 1),
                "total_seconds": round(time.time() - begun),
            }
        )
    )
