// The page in a headless browser.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { chromium } from "playwright";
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

test("without a translation the page says so", async () => {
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

test("the page only checks: no translate button, and it may load nothing from elsewhere", async () => {
  const { context, page, outside } = await open();
  assert.equal(await page.getByRole("button", { name: /Dịch/ }).count(), 0);
  assert.match(await page.locator("header").innerText(), /một phần năm lỗi nguy hiểm/);
  const policy = await page.locator('meta[http-equiv="Content-Security-Policy"]').getAttribute("content");
  assert.doesNotMatch(policy, /https?:|unsafe|blob:/);
  assert.deepEqual(outside, []);
  await context.close();
});
