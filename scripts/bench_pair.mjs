// Time the same 20-word sentences with the plain prompt and with the page's glossary prompt, turn about,
// in one browser session. The protocol is in eval/gloss/README.md.
//
//   node scripts/bench_pair.mjs PACKAGES MODEL.gguf gpu|cpu SPEED.json RESULT.json PROFILE PORT
//
// PROFILE and PORT stay the same from run to run, so the browser copies the model once.
// Exit status 3, with nothing written or printed about times, if processes outside this run used more
// than 1.5 CPU cores on average while the sentences were timed.
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { loadavg } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright";
import { lexicon } from "../web/lib/check.js";
import { gloss, prompt } from "../web/lib/gloss.js";
import { serve } from "../web/test/server.mjs";
import { outsideSeconds, parse } from "./outside_cpu.mjs";

const [packages, model, device, speedFile, output, profile, port] = process.argv.slice(2);
const { groups } = JSON.parse(readFileSync(new URL("../web/data/drugs.json", import.meta.url)));
const map = lexicon(groups);
const machine = () => ({ load_1min: Math.round(loadavg()[0] * 100) / 100, swap: execFileSync("sysctl", ["-n", "vm.swapusage"]).toString().trim() });

if (!profile || !port) throw new Error("give the browser profile folder and the port");
mkdirSync(profile, { recursive: true });
const blank = join(profile, "bench.html");
writeFileSync(blank, "<!doctype html><title>bench</title>");
const server = await serve(Number(port), {
  "/bench.html": blank,
  "/model.gguf": model,
  "/wllama/index.js": join(packages, "wllama/package/esm/index.js"),
  "/wllama/wllama.wasm": join(packages, "wllama/package/esm/wasm/wllama.wasm"),
  "/wllama/compat.wasm": join(packages, "wllama-compat/package/wasm/wllama.wasm"),
});

const sample = () => parse(execFileSync("ps", ["-A", "-o", "pid=,ppid=,time="]).toString());
let watch;
const browser = await chromium.launchPersistentContext(profile, { channel: "chromium", args: device === "gpu" ? ["--enable-unsafe-webgpu", "--enable-gpu", "--use-angle=metal"] : [] });
let status = 0;
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(0);
  await page.goto(`http://127.0.0.1:${server.address().port}/bench.html`);
  // Which glossary code was timed.
  const glossary_sha256 = createHash("sha256").update(readFileSync(new URL("../web/lib/gloss.js", import.meta.url))).digest("hex");
  const result = { device, file_bytes: statSync(model).size, wllama: "4.1.0", glossary_sha256, machine: { start: machine() } };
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
  await page.waitForTimeout(60_000);
  const time = (content) =>
    page.evaluate(async (c) => {
      const start = performance.now();
      await window.engine.createChatCompletion({ messages: [{ role: "user", content: c }], temperature: 0, top_k: 1, seed: 0, max_tokens: 1024, cache_prompt: false });
      return (performance.now() - start) / 1000;
    }, content);

  const sentences = Object.entries(JSON.parse(readFileSync(speedFile, "utf8"))).flatMap(([from, texts]) => texts.map((text) => ({ from, text })));
  const times = {};
  let before = sample();
  let outside = 0;
  const count = () => {
    const after = sample();
    outside += outsideSeconds(before, after, process.pid);
    before = after;
  };
  const timing = Date.now();
  watch = setInterval(count, 5000);
  for (const [i, { from, text }] of sentences.entries()) {
    if (i === sentences.length >> 1) result.machine.middle = machine();
    const entries = gloss(text, from, groups, map);
    for (const config of i % 2 ? ["glossary", "plain"] : ["plain", "glossary"])
      ((times[from] ??= { plain: [], glossary: [], with_entries: 0 })[config]).push(await time(prompt(text, from, config === "plain" ? [] : entries, "terms")));
    times[from].with_entries += entries.length > 0;
  }
  clearInterval(watch);
  count();
  result.machine.end = machine();
  result.outside_cpu_percent = Math.round((100 * outside) / ((Date.now() - timing) / 1000));
  console.log(`CPU used outside this run: ${result.outside_cpu_percent}% of one core`);
  if (result.outside_cpu_percent > 150) status = 3;
  else {
    const median = (xs) => {
      const s = [...xs].sort((a, b) => a - b);
      return (s[(s.length - 1) >> 1] + s[s.length >> 1]) / 2;
    };
    result.speed = Object.fromEntries(
      Object.entries(times).map(([from, t]) => [from, { sentences: t.plain.length, with_entries: t.with_entries, ...Object.fromEntries(["plain", "glossary"].map((c) => [c, { median_seconds: median(t[c]), max_seconds: Math.max(...t[c]) }])) }]),
    );
    writeFileSync(output, JSON.stringify(result, null, 1) + "\n");
    console.log(JSON.stringify(result));
  }
} finally {
  clearInterval(watch);
  await browser.close();
  server.close();
}
process.exit(status);
