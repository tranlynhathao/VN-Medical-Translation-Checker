// The page in a headless browser.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { chromium } from "playwright";
import { MODEL } from "../lib/translator.js";
import { serve } from "./server.mjs";

const { samples } = JSON.parse(readFileSync(new URL("../data/samples.json", import.meta.url)));
let server, browser, url;

before(async () => {
  server = await serve();
  url = `http://127.0.0.1:${server.address().port}/`;
  browser = await chromium.launch();
});
// Without a browser the run must fail at once, not hang on a server left open.
after(async () => {
  await browser?.close();
  server?.close();
});

async function open(width = 1440) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  const page = await context.newPage();
  const problems = [];
  const outside = [];
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(e.message));
  context.on("request", (r) => !r.url().startsWith(url) && outside.push(r.url()));
  await page.goto(url);
  await page.locator("#samples button").first().waitFor();
  return { context, page, problems, outside };
}

test("the page opens on an example that is already checked", async () => {
  const { context, page } = await open();
  await page.locator("#rows > li").first().waitFor();
  assert.notEqual(await page.inputValue("#source"), "");
  await context.close();
});

test("every sample shows a result without any request leaving the site", async () => {
  const { context, page, problems, outside } = await open();
  for (const sample of samples) {
    await page.getByRole("button", { name: sample.label }).click();
    await page.locator("#rows li .side").first().waitFor();
    assert.ok(await page.locator("#verdict").textContent(), sample.label);
    const shown = await page.locator("#rows > li > .side:nth-child(2)").allTextContents();
    assert.deepEqual(shown, sample.own.split("\n"), sample.label);
  }
  assert.deepEqual(outside, []);
  assert.deepEqual(problems, []);
  await context.close();
});

test("the sample with planted mistakes is marked on every line", async () => {
  const { context, page } = await open();
  await page.getByRole("button", { name: samples.at(-1).label }).click();
  const counts = await page.locator("#rows > li").evaluateAll((rows) => rows.map((r) => Number(r.dataset.findings)));
  assert.equal(counts.length, 3);
  assert.ok(counts.every((n) => n > 0), String(counts));
  await context.close();
});

test("a pasted translation is checked against its source", async () => {
  const { context, page } = await open();
  await page.fill("#source", "Take 5 mg at night.");
  await page.fill("#own", "Uống 50 mg vào buổi tối.");
  await page.click("#go");
  assert.match(await page.locator("#verdict").textContent(), /chỗ lệch/);
  assert.equal(await page.locator("#rows mark").count(), 2);
  await context.close();
});

test("without a translation the page says so and translates nothing", async () => {
  const { context, page, outside } = await open();
  await page.fill("#own", "");
  await page.fill("#source", "Rest well.");
  await page.click("#go");
  assert.equal(await page.locator("#status").textContent(), "Hãy dán bản dịch cần kiểm.");
  assert.deepEqual(outside, []);
  await context.close();
});

test("nothing scrolls sideways at 390 px", async () => {
  const { context, page } = await open(390);
  await page.getByRole("button", { name: samples.at(-1).label }).click();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
  assert.equal(await page.evaluate(() => [...document.querySelectorAll(".table-wrap")].every((e) => e.scrollWidth <= e.clientWidth)), true);
  await context.close();
});

// A stand-in for wllama: the page's own steps are under test here, not the engine. The stand-in's
// "model" and "engine" are a few bytes, and the page is told to expect their digests.
const digest = (text) => createHash("sha256").update(text).digest("hex");
const stub = (file, wait) => `export class Wllama {
  constructor(paths) {
    window.paths = paths;
    this.modelManager = { getModelOrDownload: async (source, { signal, progressCallback }) => {
      window.asked = source.url;
      progressCallback({ loaded: 1, total: 2 });
      await new Promise((ok, no) => { const t = setTimeout(ok, ${wait}); signal.addEventListener("abort", () => { clearTimeout(t); no(signal.reason); }); });
      const blob = new Blob([${JSON.stringify(file)}]);
      return { size: blob.size, open: async () => [blob], remove: async () => (window.removed = true) };
    } };
  }
  setCompat() {}
  getWorkerResources() { return { compat: false }; }
  async loadModel() {}
  async createChatCompletion({ messages }) {
    (window.prompts ??= []).push(messages[0].content);
    return { choices: [{ message: { content: "Uống 50 mg vào buổi tối." } }] };
  }
}`;

async function translator({ file = "model", engine = "engine", wait = 0 } = {}) {
  const view = await open();
  await view.context.route("**/vendor/wllama/index.js", (route) => route.fulfill({ contentType: "text/javascript", body: stub(file, wait) }));
  await view.context.route("https://cdn.jsdelivr.net/**", (route) => route.fulfill({ contentType: "application/wasm", headers: { "access-control-allow-origin": "*" }, body: engine }));
  await view.page.evaluate(
    async (expected) => {
      const { MODEL, ENGINE } = await import("./lib/translator.js");
      Object.assign(MODEL, expected.model);
      ENGINE.wasm.sha256 = expected.engine;
      document.body.dataset.translate = "on";
    },
    { model: { bytes: 5, sha256: digest("model") }, engine: digest("engine") },
  );
  await view.page.fill("#source", "Take 5 mg at night.");
  await view.page.click("#translate");
  return view;
}

test("nothing is downloaded until asked, and the size is shown first", async () => {
  const { context, page, outside } = await translator();
  assert.match(await page.locator("#download").textContent(), /1,35 GB/);
  assert.deepEqual(outside, []);
  await page.click("#fetch");
  await page.locator("#rows mark").first().waitFor();
  assert.equal(await page.inputValue("#own"), "Uống 50 mg vào buổi tối.");
  assert.equal(await page.evaluate(() => window.asked), MODEL.url);
  assert.match(await page.evaluate(() => window.paths.default), /^blob:/);
  assert.match((await page.evaluate(() => window.prompts))[0], /Take 5 mg at night\./);
  await context.close();
});

for (const [name, file] of [["another size", "model, longer"], ["the same size but other bytes", "Model"]])
  test(`a model file of ${name} is deleted and not used`, async () => {
    const { context, page } = await translator({ file });
    await page.click("#fetch");
    await page.waitForFunction(() => window.removed);
    await page.waitForFunction(() => document.querySelector("#status").textContent.startsWith("Không tải được"));
    assert.equal(await page.evaluate(() => window.prompts), undefined);
    await context.close();
  });

test("an engine file that is not the expected one is not run", async () => {
  const { context, page } = await translator({ engine: "other" });
  await page.click("#fetch");
  await page.waitForFunction(() => document.querySelector("#status").textContent.startsWith("Không tải được"));
  assert.equal(await page.evaluate(() => window.asked), undefined);
  await context.close();
});

test("the download can be stopped", async () => {
  const { context, page } = await translator({ wait: 60_000 });
  await page.click("#fetch");
  await page.click("#stop");
  await page.waitForFunction(() => document.querySelector("#status").textContent.startsWith("Đã dừng tải"));
  assert.equal(await page.locator("#fetch").isEnabled(), true);
  await context.close();
});

test("as published the page offers no translation and fetches nothing", async () => {
  const { context, page, outside } = await open();
  assert.equal(await page.locator("#translate").isVisible(), false);
  assert.equal(await page.locator("#download").isVisible(), false);
  assert.match(await page.locator("header").innerText(), /Trang chưa tự dịch/);
  assert.doesNotMatch(await page.locator("header").innerText(), /Máy dịch vẫn sai/);
  assert.deepEqual(outside, []);
  await context.close();
});
