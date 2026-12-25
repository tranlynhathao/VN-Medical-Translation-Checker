"""Translate the source sentences with one system. PAYLOAD: system, rows (id, lang, text), pins."""

import json
import statistics
import time
import unicodedata
from pathlib import Path

from common import Server, model

LANG = {"en": "English", "vi": "Vietnamese"}
ASK = "Translate the following text into {}. Note that you should only output the translated result without any additional explanation:\n\n{}"
STOP_AFTER = 11.3 * 3600


def opus(pins: dict):
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    loaded = {}

    def translate(text: str, lang: str) -> str:
        if lang not in loaded:
            pin = pins["opus-en-vi" if lang == "en" else "opus-vi-en"]
            tok = AutoTokenizer.from_pretrained(pin["repo"], revision=pin["revision"])
            loaded[lang] = tok, AutoModelForSeq2SeqLM.from_pretrained(pin["repo"], revision=pin["revision"]).eval()
        tok, net = loaded[lang]
        enc = tok([(">>vie<< " if lang == "en" else "") + text], return_tensors="pt", truncation=True, max_length=512)
        with torch.inference_mode():
            out = net.generate(**enc, num_beams=1, do_sample=False, max_new_tokens=400)
        return tok.batch_decode(out, skip_special_tokens=True)[0]

    return translate


def llama(system: str, pins: dict):
    extra = ["-c", "4096", "--parallel", "1"]
    if system == "hyiq3":
        extra += ["--override-kv", "tokenizer.ggml.eos_token_id=int:120020"]
    server = Server(pins, model(pins[system]), extra)
    more = {"chat_template_kwargs": {"enable_thinking": False}} if system == "qwen4b" else {}

    def translate(text: str, lang: str) -> str:
        return server.ask(ASK.format(LANG["vi" if lang == "en" else "en"], text), 600, **more)

    return translate


def main(payload: dict, out: Path) -> None:
    system, rows = payload["system"], payload["rows"]
    translate = opus(payload["pins"]) if system == "opus" else llama(system, payload["pins"])
    begun, seconds = time.time(), []
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            if time.time() - begun > STOP_AFTER:
                break
            started = time.time()
            text = unicodedata.normalize("NFC", " ".join(translate(row["text"], row["lang"]).split()))
            seconds.append(time.time() - started)
            fh.write(json.dumps({"id": row["id"], "system": system, "translation": text}, ensure_ascii=False) + "\n")
            fh.flush()
            if len(seconds) % 50 == 0:
                print(f"{len(seconds)} of {len(rows)}", flush=True)
    print(
        json.dumps(
            {
                "system": system,
                "done": len(seconds),
                "of": len(rows),
                "median_seconds": round(statistics.median(seconds), 2),
                "total_seconds": round(time.time() - begun),
            }
        )
    )
