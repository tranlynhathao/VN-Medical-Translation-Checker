// Run a GGUF file in headless Chromium with a released build of wllama, on a bare page.
//
//   node scripts/bench_wllama.mjs PACKAGES MODEL.gguf gpu|cpu SPEED.json SPLIT.jsonl SERVER_PREFIX RESULT.json
//
// PACKAGES holds the unpacked npm packages: wllama/package (@wllama/wllama 4.1.0) and
// wllama-compat/package (@wllama/wllama-compat 4.1.0). Loads the file, times SPEED.json's 20-word
// sentences, then translates 100 sentences in a row (the first 50 of SPLIT, both directions) and
// compares them with what llama-server wrote for the same file (SERVER_PREFIX.{en-vi,vi-en}.jsonl).
// With GLOSS set to a wording of web/lib/gloss.js, the page's glossary prompt is sent in place of the plain one.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { lexicon } from "../web/lib/check.js";
import { gloss, prompt } from "../web/lib/gloss.js";
import { serve } from "../web/test/server.mjs";

const [packages, model, device, speedFile, split, serverPrefix, output] = process.argv.slice(2);
const profile = mkdtempSync(join(tmpdir(), "bench-profile-"));
const blank = join(profile, "bench.html");
writeFileSync(blank, "<!doctype html><title>bench</title>");
const server = await serve(0, {
  "/bench.html": blank,
  "/model.gguf": model,
  "/wllama/index.js": join(packages, "wllama/package/esm/index.js"),
  "/wllama/wllama.wasm": join(packages, "wllama/package/esm/wasm/wllama.wasm"),
  "/wllama/compat.wasm": join(packages, "wllama-compat/package/wasm/wllama.wasm"),
});

// Resident memory of every process of this browser, sampled while it works.
let peak = 0;
const sample = () => {
  const rss = execFileSync("ps", ["-axo", "rss=,command="], { maxBuffer: 1 << 26 }).toString().split("\n");
  peak = Math.max(peak, rss.filter((l) => l.includes(process.env.PLAYWRIGHT_BROWSERS_PATH)).reduce((s, l) => s + Number(l.trim().split(/\s+/)[0]), 0) / 1024);
};
// A profile on disk: a throw-away one keeps files in memory and has no room for a model file.
const browser = await chromium.launchPersistentContext(profile, { channel: "chromium", args: device === "gpu" ? ["--enable-unsafe-webgpu", "--enable-gpu", "--use-angle=metal"] : [] });
const timer = setInterval(sample, 500);
const result = { device, file_bytes: statSync(model).size, wllama: "4.1.0" };
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(0);
  page.on("pageerror", (e) => console.error(String(e)));
  await page.goto(`http://127.0.0.1:${server.address().port}/bench.html`);
  const started = Date.now();
  result.webgpu_adapter = await page.evaluate(async (cpu) => {
    const { Wllama } = await import("/wllama/index.js");
    const at = (p) => new URL(p, location.href).href;
    window.engine = new Wllama({ default: at("/wllama/wllama.wasm") }, { logger: { debug() {}, log() {}, warn() {}, error: (...a) => console.error(...a) }, suppressNativeLog: true });
    window.engine.setCompat({ wasm: at("/wllama/compat.wasm") });
    await window.engine.loadModelFromUrl(at("/model.gguf"), { n_ctx: 4096, jinja: true, ...(cpu ? { n_gpu_layers: 0 } : {}) });
    return !!(await navigator.gpu?.requestAdapter().catch(() => null));
  }, device === "cpu");
  result.load_seconds = (Date.now() - started) / 1000;
  // The prompt and settings of scripts/translate.py.
  const { groups } = JSON.parse(readFileSync(new URL("../web/data/drugs.json", import.meta.url)));
  const map = lexicon(groups);
  const ask = (text, from) => prompt(text, from, process.env.GLOSS ? gloss(text, from, groups, map) : [], process.env.GLOSS);
  const run = (text, from) =>
    page.evaluate(async (content) => {
      const start = performance.now();
      const reply = await window.engine.createChatCompletion({
        messages: [{ role: "user", content }],
        temperature: 0,
        top_k: 1,
        seed: 0,
        max_tokens: 1024,
      });
      return { hyp: reply.choices[0].message.content.trim(), seconds: (performance.now() - start) / 1000 };
    }, ask(text, from));

  result.speed = {};
  for (const [from, texts] of Object.entries(JSON.parse(readFileSync(speedFile, "utf8")))) {
    const times = [];
    for (const text of texts) times.push((await run(text, from)).seconds);
    times.sort((a, b) => a - b);
    result.speed[from] = { sentences: times.length, median_seconds: (times[9] + times[10]) / 2, max_seconds: times.at(-1) };
  }

  const rows = readFileSync(split, "utf8").trim().split("\n").slice(0, 50).map((l) => JSON.parse(l));
  result.in_a_row = { asked: 0, errors: 0, same_as_server: 0 };
  for (const [from, to] of [["en", "vi"], ["vi", "en"]]) {
    const want = readFileSync(`${serverPrefix}.${from}-${to}.jsonl`, "utf8").trim().split("\n").map((l) => JSON.parse(l).hyp);
    for (let i = 0; i < rows.length; i++) {
      result.in_a_row.asked++;
      try {
        if ((await run(rows[i][from], from)).hyp === want[i].trim()) result.in_a_row.same_as_server++;
      } catch (e) {
        result.in_a_row.errors++;
        console.error(String(e).slice(0, 200));
      }
    }
  }
  sample();
  result.peak_memory_mb = Math.round(peak);
  writeFileSync(output, JSON.stringify(result, null, 1) + "\n");
  console.log(JSON.stringify(result));
} finally {
  clearInterval(timer);
  await browser.close();
  server.close();
  console.log(`browser profile left in ${profile}`);
}
