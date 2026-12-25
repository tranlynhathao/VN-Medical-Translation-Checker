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

test("a mistake mended inside the capsule closes it and lands in the pasted text", async () => {
  const { context, page, problems } = await open();
  await page.fill("#source", "Take 5 mg at night.\nRest well.");
  await page.fill("#own", "Uống 50 mg vào buổi tối.\nNghỉ ngơi nhiều.");
  await page.click("#go");
  const [first, second] = [page.locator("#rows > li").first(), page.locator("#rows > li").last()];
  assert.equal(await first.locator(".drawing").innerText().then((t) => t.includes("gấp 10 lần")), true);
  const apart = () => first.evaluate((li) => li.children[1].getBoundingClientRect().left - li.children[0].getBoundingClientRect().right);
  assert.ok((await apart()) > 100, "a mismatch keeps the halves apart");
  assert.equal(await second.getAttribute("data-findings"), "0");
  await first.locator(".side").last().fill("Uống 5 mg vào buổi tối.");
  assert.equal(await first.getAttribute("data-findings"), "0");
  await page.waitForTimeout(600);
  assert.ok((await apart()) < 1, "the halves meet");
  assert.equal(await page.inputValue("#own"), "Uống 5 mg vào buổi tối.\nNghỉ ngơi nhiều.");
  assert.match(await page.locator("#verdict").textContent(), /chưa có nghĩa là bản dịch đúng/);
  assert.deepEqual(problems, []);
  await context.close();
});

test("typing keeps the caret and Enter does not split a sentence", async () => {
  const { context, page } = await open();
  await page.fill("#source", "Take 5 mg at night.");
  await page.fill("#own", "Uống 50 mg");
  await page.click("#go");
  const half = page.locator("#rows .side").last();
  await half.click();
  await page.keyboard.press("End");
  await page.keyboard.type(" vào");
  await page.keyboard.press("Enter");
  await page.keyboard.type(" tối");
  assert.equal(await half.textContent(), "Uống 50 mg vào tối");
  await context.close();
});

test("the capsules above the warning count the measured mistakes", async () => {
  const { context, page } = await open();
  assert.deepEqual([await page.locator("#caught i").count(), await page.locator("#caught .seen").count()], [96, 19]);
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
