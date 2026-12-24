// Run an exported ONNX model in headless Chromium with the page's library and single-threaded WASM,
// as a visitor of a static host gets it.
//
//   node scripts/bench_browser.mjs speed     MODEL_DIR SENTENCES.json RESULT.json
//   node scripts/bench_browser.mjs tokenizer MODEL_DIR EXPECTED.json  RESULT.json
//   node scripts/bench_browser.mjs translate MODEL_DIR SPLIT.jsonl OUT_PREFIX [--seconds 600]
//
// `translate` appends to OUT_PREFIX.{en-vi,vi-en}.jsonl and stops after the time budget, so that the
// shared lock can be released between calls; it exits 3 while sentences remain.
import { execFileSync } from "node:child_process";
import { appendFileSync, createReadStream, existsSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import { join, normalize } from "node:path";
import { chromium } from "playwright";

const [task, modelDir, input, output] = process.argv.slice(2);
const budget = Number(process.argv[process.argv.indexOf("--seconds") + 1]) || 600;
const LIB = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2";

const server = createServer((req, res) => {
  const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (path === "/") return res.writeHead(200, { "content-type": "text/html" }).end("<!doctype html><title>bench</title>");
  const file = join(modelDir, normalize(path.replace(/^\/m\//, "/")));
  try {
    const { size } = statSync(file);
    res.writeHead(200, { "content-length": size, "content-type": file.endsWith(".json") ? "application/json" : "application/octet-stream" });
    createReadStream(file).pipe(res);
  } catch {
    res.writeHead(404).end();
  }
});
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));

// Resident memory of every process of this browser, sampled while it works.
let peak = 0;
const sample = () => {
  const total = execFileSync("ps", ["-axo", "rss=,command="], { maxBuffer: 1 << 26 })
    .toString()
    .split("\n")
    .filter((l) => l.includes(process.env.PLAYWRIGHT_BROWSERS_PATH))
    .reduce((sum, l) => sum + Number(l.trim().split(/\s+/)[0]), 0);
  peak = Math.max(peak, total / 1024);
};
const browser = await chromium.launch();
const timer = setInterval(sample, 500);
let code = 0;
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(0);
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  const started = Date.now();
  await page.evaluate(
    async ([lib, weights]) => {
      const t = await import(lib);
      t.env.allowRemoteModels = false;
      t.env.allowLocalModels = true;
      t.env.localModelPath = "/";
      window.tokenizer = await t.AutoTokenizer.from_pretrained("m");
      if (weights) window.model = await t.AutoModelForSeq2SeqLM.from_pretrained("m", { dtype: "q8", device: "wasm" });
      // The same settings as the Python baseline: greedy, at most twice the source length plus 20.
      window.translate = async (from, text) => {
        const enc = window.tokenizer(`${from}: ${text}`, { truncation: true, max_length: 512 });
        const start = performance.now();
        const out = await window.model.generate({ ...enc, num_beams: 1, do_sample: false, max_new_tokens: Math.min(512, 2 * enc.input_ids.dims[1] + 20) });
        const [decoded] = window.tokenizer.batch_decode(out, { skip_special_tokens: true });
        const to = from === "en" ? "vi" : "en";
        // This tokenizer file does not mark its special tokens as special, so they are removed here.
        const text_out = decoded.replace(/<pad>|<\/s>|<unk>/g, "").trim();
        return { hyp: text_out.replace(new RegExp(`^${to}:`), "").trim(), seconds: (performance.now() - start) / 1000, in: enc.input_ids.dims[1], out: out.dims[1] };
      };
    },
    [LIB, task !== "tokenizer"],
  );
  const loadSeconds = (Date.now() - started) / 1000;

  if (task === "tokenizer") {
    const cases = JSON.parse(readFileSync(input, "utf8"));
    const got = await page.evaluate((texts) => texts.map((t) => Array.from(window.tokenizer(t).input_ids.data, Number)), cases.map((c) => c.text));
    const wrong = cases.filter((c, i) => JSON.stringify(c.ids) !== JSON.stringify(got[i]));
    writeFileSync(output, JSON.stringify({ sentences: cases.length, different: wrong.length, examples: wrong.slice(0, 5).map((c) => c.text) }, null, 1) + "\n");
  } else if (task === "speed") {
    const sentences = JSON.parse(readFileSync(input, "utf8"));
    const result = { load_seconds: loadSeconds, threads: 1, directions: {} };
    for (const [from, texts] of Object.entries(sentences)) {
      const times = [];
      for (const text of texts) times.push((await page.evaluate(([f, t]) => window.translate(f, t), [from, text])).seconds);
      times.sort((a, b) => a - b);
      result.directions[from] = { sentences: times.length, median_seconds: times[Math.floor(times.length / 2)], max_seconds: times.at(-1) };
    }
    sample();
    result.peak_memory_mb = Math.round(peak);
    writeFileSync(output, JSON.stringify(result, null, 1) + "\n");
  } else {
    const rows = readFileSync(input, "utf8").trim().split("\n").map((l) => JSON.parse(l));
    const deadline = Date.now() + budget * 1000;
    for (const [from, to] of [["en", "vi"], ["vi", "en"]]) {
      const file = `${output}.${from}-${to}.jsonl`;
      const done = existsSync(file) ? readFileSync(file, "utf8").trim().split("\n").filter(Boolean).length : 0;
      let i = done;
      for (; i < rows.length && Date.now() < deadline; i++) {
        const { hyp } = await page.evaluate(([f, t]) => window.translate(f, t), [from, rows[i][from]]);
        appendFileSync(file, JSON.stringify({ line: rows[i].line, block: rows[i].block, hyp }) + "\n");
      }
      console.log(`${file}: ${i}/${rows.length}`);
      if (i < rows.length) code = 3;
    }
    sample();
    console.log(`peak memory ${Math.round(peak)} MB`);
  }
} finally {
  clearInterval(timer);
  await browser.close();
  server.close();
}
process.exitCode = code;
