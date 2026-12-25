"""Translate a split with one baseline model, greedy decoding, both directions.

Greedy decoding is what the page can run, so the measurement uses it too.
"""

import argparse
import json
import subprocess
import time
import urllib.request
from pathlib import Path

LANG = {"en": "English", "vi": "Vietnamese"}


def read(path: Path):
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def seq2seq(model_dir: Path, prefix: str, strip: str, sources: list[str], batch: int, threads: int) -> list[str]:
    import torch
    from transformers import AutoModelForSeq2SeqLM

    from medmt.tokenizer import load_tokenizer

    torch.set_num_threads(threads)
    tok = load_tokenizer(model_dir)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_dir).eval()
    order = sorted(range(len(sources)), key=lambda i: len(sources[i]))
    out = [""] * len(sources)
    with torch.inference_mode():
        for start in range(0, len(order), batch):
            ids = order[start : start + batch]
            enc = tok([prefix + sources[i] for i in ids], return_tensors="pt", padding=True, truncation=True, max_length=512)
            gen = model.generate(**enc, num_beams=1, do_sample=False, max_new_tokens=min(512, 2 * enc["input_ids"].shape[1] + 20))
            for i, text in zip(ids, tok.batch_decode(gen, skip_special_tokens=True), strict=True):
                out[i] = text.removeprefix(strip).strip()
    return out


class LlamaServer:
    def __init__(self, gguf: Path, port: int, log: Path, eos: int | None = None):
        self.url = f"http://127.0.0.1:{port}"
        self.proc = subprocess.Popen(
            ["llama-server", "-m", str(gguf), "--port", str(port), "--host", "127.0.0.1", "-c", "4096", "--parallel", "1", "--jinja"]
            + ([] if eos is None else ["--override-kv", f"tokenizer.ggml.eos_token_id=int:{eos}"]),
            stdout=log.open("w"),
            stderr=subprocess.STDOUT,
        )
        for _ in range(180):
            try:
                urllib.request.urlopen(self.url + "/health", timeout=2)
                return
            except OSError:
                if self.proc.poll() is not None:
                    break
                time.sleep(1)
        self.close()
        raise SystemExit(f"llama-server did not start, see {log}")

    def translate(self, text: str, target: str, prompt: str = "") -> str:
        prompt = (
            prompt
            or f"Translate the following text into {LANG[target]}. Note that you should only output the translated result without any additional explanation:\n\n{text}"
        )
        body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0, "top_k": 1, "max_tokens": 1024}
        req = urllib.request.Request(self.url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)["choices"][0]["message"]["content"].strip()

    def close(self):
        self.proc.terminate()
        self.proc.wait()


def glossed(sources: list[str], source_lang: str, wording: str) -> list[str]:
    """The page's own prompt for each sentence, built by web/lib/gloss.js."""
    lines = "".join(json.dumps({"source": s, "from": source_lang}, ensure_ascii=False) + "\n" for s in sources)
    script = Path(__file__).with_name("make_prompts.mjs")
    done = subprocess.run(["node", str(script), wording], input=lines, capture_output=True, text=True, check=True)
    return [json.loads(line)["prompt"] for line in done.stdout.split("\n") if line]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=["opus", "envit5", "hymt"])
    ap.add_argument("models", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("splits", nargs="+", type=Path)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--model-dir", type=Path, help="a fine-tuned envit5 folder, for example a run's best/")
    ap.add_argument("--gguf", type=Path, help="another Hy-MT3 file, with model hymt")
    ap.add_argument("--name", help="file name prefix for --model-dir or --gguf, so it does not overwrite the baseline")
    ap.add_argument("--eos", type=int, help="hymt: end token to use in place of the one written in the file")
    ap.add_argument("--seconds", type=float, default=0, help="hymt: stop after this long with exit status 3; run again to go on")
    ap.add_argument("--gloss", choices=["terms", "background", "inline"], help="hymt: send the page's glossary prompt in this wording")
    ap.add_argument("--directions", nargs="+", choices=["en-vi", "vi-en"], default=["en-vi", "vi-en"])
    args = ap.parse_args()
    if args.gloss and args.model != "hymt":
        ap.error("--gloss goes with model hymt")
    if (
        bool(args.model_dir or args.gguf) != bool(args.name and not args.gloss)
        or (args.model_dir and args.model != "envit5")
        or (args.gguf and args.model != "hymt")
    ):
        ap.error("--name goes with --model-dir (model envit5) or --gguf (model hymt)")
    name = args.name or (f"{args.model}-{args.gloss}" if args.gloss else args.model)
    args.out.mkdir(parents=True, exist_ok=True)
    server = None
    if args.model == "hymt":
        server = LlamaServer(args.gguf or args.models / "hy-mt3/Hy-MT3-1.8B-Q4_K_M.gguf", 8793, args.out / "llama-server.log", args.eos)
    begun = time.time()
    try:
        for split in args.splits:
            if split.name.startswith("final"):
                raise SystemExit("the final sets stay closed until the fine-tuned model exists; see the selection rule")
            rows = read(split)
            for src, tgt in (tuple(d.split("-")) for d in args.directions):
                target_file = args.out / f"{name}.{split.stem}.{src}-{tgt}.jsonl"
                if target_file.exists():
                    continue
                sources = [r[src] for r in rows]
                started = time.time()
                if server:
                    # One line at a time into a part file, so an interrupted run goes on where it stopped.
                    part = target_file.with_suffix(".part")
                    done = read(part) if part.exists() else []
                    prompts = glossed(sources, src, args.gloss) if args.gloss else [""] * len(sources)
                    with part.open("a", encoding="utf-8") as fh:
                        for r, prompt in zip(rows[len(done) :], prompts[len(done) :], strict=True):
                            if args.seconds and time.time() - begun > args.seconds:
                                raise SystemExit(3)
                            fh.write(
                                json.dumps({"line": r["line"], "block": r["block"], "hyp": server.translate(r[src], tgt, prompt)}, ensure_ascii=False) + "\n"
                            )
                            fh.flush()
                    part.rename(target_file)
                    print(f"{target_file.name}: {len(rows)} sentences", flush=True)
                    continue
                elif args.model == "envit5":
                    hyps = seq2seq(args.model_dir or args.models / "envit5-translation", f"{src}: ", f"{tgt}:", sources, args.batch, args.threads)
                else:
                    prefix = ">>vie<< " if tgt == "vi" else ""
                    hyps = seq2seq(args.models / f"opus-mt-{src}-{tgt}", prefix, "", sources, args.batch, args.threads)
                seconds = time.time() - started
                with target_file.open("w", encoding="utf-8") as fh:
                    for r, hyp in zip(rows, hyps, strict=True):
                        fh.write(json.dumps({"line": r["line"], "block": r["block"], "hyp": hyp}, ensure_ascii=False) + "\n")
                print(f"{target_file.name}: {len(hyps)} sentences in {seconds:.0f} s", flush=True)
    finally:
        if server:
            server.close()


if __name__ == "__main__":
    main()
