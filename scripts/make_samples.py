"""Fill web/data/samples.json: the translations shown with the samples, made ahead of time by Hy-MT3 1.8B.

    python scripts/make_samples.py MODEL.gguf

The last sample has mistakes planted on purpose and is left as it is.
"""

import json
import sys
import tempfile
from pathlib import Path

from translate import LlamaServer

FILE = Path(__file__).resolve().parents[1] / "web/data/samples.json"


def main() -> None:
    data = json.loads(FILE.read_text(encoding="utf-8"))
    gguf = Path(sys.argv[1])
    server = LlamaServer(gguf, 8793, Path(tempfile.gettempdir()) / "llama-server.log")
    try:
        for sample in data["samples"][:-1]:
            target = "vi" if sample["from"] == "en" else "en"
            sample["own"] = "\n".join(server.translate(line, target) for line in sample["source"].split("\n"))
            for key in ("sha256", "model", "translation"):
                sample.pop(key, None)
            print(sample["label"], sample["own"], sep="\n")
    finally:
        server.close()
    data["note"] = (
        f"Composed in one pass for this page; not checked by a second person or anyone medical. own: machine translation by {gguf.name}, except the last sample, whose mistakes are planted."
    )
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
