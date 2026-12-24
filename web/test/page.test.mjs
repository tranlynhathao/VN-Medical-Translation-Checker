// The page in a headless browser. The model is replaced by a stand-in, so nothing is downloaded;
// with MEDMT_REAL=1 the stored sample translations are also compared with the real model.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { chromium } from "playwright";
import { serve } from "./server.mjs";

const { samples } = JSON.parse(readFileSync(new URL("../data/samples.json", import.meta.url)));
const STUB = `onmessage = ({ data }) => {
  data.texts.forEach((t, i) => postMessage({ type: "sentence", id: data.id, index: i, text: t.includes("5 mg") ? "Uống 50 mg." : "Bản dịch thử." }));
  postMessage({ type: "done", id: data.id });
};`;
let server, browser, url;

before(async () => {
  server = await serve();
  url = `http://127.0.0.1:${server.address().port}/`;
  browser = await chromium.launch();
});
after(async () => {
  await browser.close();
  server.close();
});

async function open(width = 1440, stub = true) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  const page = await context.newPage();
  const problems = [];
  const outside = [];
  page.on("console", (m) => m.type() === "error" && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(e.message));
  context.on("request", (r) => !r.url().startsWith(url) && outside.push(r.url()));
  if (stub) await context.route("**/worker.js", (route) => route.fulfill({ contentType: "text/javascript", body: STUB }));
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
  const { context, page, problems, outside } = await open(1440, false);
  for (const sample of samples) {
    await page.getByRole("button", { name: sample.label }).click();
    await page.locator("#rows li .side").first().waitFor();
    assert.ok(await page.locator("#verdict").textContent(), sample.label);
    if (!sample.own) {
      const shown = await page.locator("#rows > li > .side:nth-child(2)").allTextContents();
      assert.deepEqual(shown, sample.translation, sample.label);
    }
  }
  assert.deepEqual(outside, []);
  assert.deepEqual(problems, []);
  await context.close();
});

test("the sample with planted mistakes is marked on every line", async () => {
  const { context, page } = await open();
  const planted = samples.find((s) => s.own);
  await page.getByRole("button", { name: planted.label }).click();
  const counts = await page.locator("#rows > li").evaluateAll((rows) => rows.map((r) => Number(r.dataset.findings)));
  assert.equal(counts.length, 3);
  assert.ok(counts.every((n) => n > 0), String(counts));
  await context.close();
});

test("typed text goes to the model and comes back checked", async () => {
  const { context, page } = await open();
  await page.fill("#source", "Take 5 mg at night.");
  await page.click("#go");
  await page.locator("#rows .findings").waitFor();
  assert.match(await page.locator("#verdict").textContent(), /chỗ lệch/);
  assert.equal(await page.locator("#rows mark").count(), 2);
  await context.close();
});

test("a sample edited by one word is translated, not taken from store", async () => {
  const { context, page } = await open();
  await page.getByRole("button", { name: samples[0].label }).click();
  await page.fill("#source", samples[0].source.replace("fever", "cough"));
  await page.click("#go");
  await page.getByText("Bản dịch thử.").first().waitFor();
  await context.close();
});

test("nothing scrolls sideways at 390 px", async () => {
  const { context, page } = await open(390);
  await page.getByRole("button", { name: samples.at(-1).label }).click();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
  assert.equal(await page.evaluate(() => [...document.querySelectorAll(".table-wrap")].every((e) => e.scrollWidth <= e.clientWidth)), true);
  await context.close();
});

test("stored sample translations are what the model writes", { skip: !process.env.MEDMT_REAL, timeout: 900_000 }, async () => {
  const { context, page, problems } = await open(1440, false);
  for (const sample of samples.filter((s) => !s.own)) {
    await page.check(`input[name=from][value=${sample.from}]`);
    await page.fill("#source", sample.source + "\n."); // not the stored text, so the model runs
    await page.click("#go");
    await page.getByText(/^Xong\./).waitFor({ timeout: 600_000 });
    const shown = await page.locator("#rows > li > .side:nth-child(2)").allTextContents();
    assert.deepEqual(shown.slice(0, sample.translation.length), sample.translation, sample.label);
  }
  assert.deepEqual(problems, []);
  await context.close();
});
