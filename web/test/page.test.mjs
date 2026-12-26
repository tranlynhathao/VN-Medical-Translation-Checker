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
  assert.match(await page.locator("#verdict").textContent(), /Không thấy lỗi.*chưa kiểm được nghĩa cả câu/);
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
  assert.equal(await page.locator("#status").textContent(), "Chưa kiểm được: hãy dán bản dịch cần kiểm.");
  assert.deepEqual(outside, []);
  await context.close();
});

test("nothing scrolls sideways at 390 px", async () => {
  const { context, page } = await open(390);
  await page.getByRole("button", { name: samples.at(-1).label }).click();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
  await page.click("#open-about");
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

test("the page says it cannot check where it cannot, and never calls a translation right", async () => {
  const { context, page, problems } = await open();
  const verdict = async (source, own) => {
    await page.fill("#source", source);
    await page.fill("#own", own);
    await page.click("#go");
    return (await page.locator("#result").isVisible()) ? page.textContent("#verdict") : page.textContent("#status");
  };
  assert.match(await verdict("", ""), /^Chưa kiểm được/);
  assert.match(await verdict("Aspirin", "Aspirin"), /^Chưa kiểm được: quá ngắn/);
  assert.match(await verdict("The weather is nice today.", "Con mèo đang ngủ trên ghế."), /^Chưa kiểm được: không có số/);
  assert.match(await verdict("Uống một viên sau khi ăn no.", "Uống một viên sau khi ăn no."), /^Chưa kiểm được: hai bên cùng là tiếng Việt/);
  const long = await verdict(`Take 5 mg at night ${"and rest at home with your family ".repeat(40)}.`, `Uống 5 mg vào buổi tối ${"rồi nghỉ ở nhà cùng gia đình của bạn ".repeat(40)}.`);
  assert.match(long, /chưa kiểm được nghĩa cả câu/);
  for (const text of [long, await page.locator("body").innerText()]) assert.doesNotMatch(text, /bản dịch đúng/);
  assert.match(await verdict("a ".repeat(2500), "b ".repeat(2500)), /4000 ký tự/);
  assert.deepEqual(problems, []);
  await context.close();
});

for (const [width, height] of [[1440, 900], [2560, 1355], [390, 844]])
  test(`the page stands on one screen at ${width} by ${height}`, async () => {
    const context = await browser.newContext({ viewport: { width, height } });
    const page = await context.newPage();
    await page.goto(url);
    await page.locator("#rows > li").first().waitFor();
    await page.waitForTimeout(900);
    const box = await page.evaluate(() => ({
      wide: document.documentElement.scrollWidth, tall: document.documentElement.scrollHeight,
      result: document.getElementById("result").clientHeight, foot: document.querySelector("footer").getBoundingClientRect().bottom,
    }));
    assert.ok(box.wide <= width && box.tall <= height && box.foot <= height + 1, JSON.stringify(box));
    assert.ok(box.result >= 200, `room for the result: ${box.result}`);
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/page-${width}.png` });
    await context.close();
  });

// An order of eight sentences: six with something wrong, two that match.
const ORDER = [
  "Take 5 mg of warfarin once a day.\nDo not take aspirin.\nTake metformin twice a day.\nAvoid alcohol while taking metronidazole.\nThe patient has high blood pressure.\nInject 10 units under the skin at bedtime.\nTake paracetamol 500 mg every 6 hours.\nCome back if you have chest pain.",
  "Uống 50 mg warfarin ngày 1 lần.\nUống aspirin.\nUống metoprolol ngày 3 lần.\nHãy uống rượu khi dùng metronidazole.\nBệnh nhân bị hạ huyết áp.\nTiêm 10 đơn vị vào tĩnh mạch trước khi ngủ.\nUống paracetamol 500 mg mỗi 6 giờ.\nQuay lại nếu bạn bị đau ngực.",
];

test("three mistakes and an order of eight sentences show whole at 1440 by 900, reasons and all", async () => {
  const { context, page } = await open();
  const measure = () =>
    page.evaluate(() => {
      const result = document.getElementById("result");
      const tall = (e) => e.getBoundingClientRect().height;
      return {
        hidden: result.scrollHeight - result.clientHeight,
        same: [...document.querySelectorAll('#rows > li[data-findings="0"]')].map(tall),
        differ: [...document.querySelectorAll('#rows > li:not([data-findings="0"])')].map(tall),
        reasonsCut: [...document.querySelectorAll(".gap")].filter((g) => g.scrollHeight > g.clientHeight + 1).length,
        drawings: Math.max(...[...document.querySelectorAll(".drawing")].map(tall)),
        head: tall(document.querySelector("header")),
        foot: tall(document.querySelector("footer")),
      };
    });
  const check = async (rows) => {
    await page.waitForTimeout(900);
    const got = await measure();
    const said = JSON.stringify(got);
    assert.equal(got.same.length + got.differ.length, rows, said);
    assert.ok(got.hidden <= 0 && got.reasonsCut === 0, said);
    assert.ok(got.same.every((h) => h <= 48) && got.differ.every((h) => h <= 84), said);
    assert.ok(got.drawings <= 28 && got.head <= 56 && got.foot <= 36, said);
  };
  await page.locator("#rows > li").first().waitFor();
  await check(3);
  await page.fill("#source", ORDER[0]);
  await page.fill("#own", ORDER[1]);
  await page.click("#go");
  await check(8);
  await context.close();
});

test("nothing says the sentences were compared when none could be read", async () => {
  const { context, page } = await open();
  await page.fill("#source", "Chào bạn, hôm nay trời đẹp.");
  await page.fill("#own", "Trời hôm nay đẹp lắm.");
  await page.click("#go");
  assert.match(await page.textContent("#verdict"), /^Chưa kiểm được/);
  assert.doesNotMatch(await page.textContent("#status"), /Đã đối chiếu/);
  await context.close();
});

test("the keyboard reaches the samples, the check, and the dialog, and leaves it again", async () => {
  const { context, page } = await open();
  await page.locator("#source").focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Tab");
  assert.equal(await page.evaluate(() => document.activeElement.id), "go");
  await page.locator("#open-about").focus();
  await page.keyboard.press("Enter");
  assert.equal(await page.locator("#about").isVisible(), true);
  await page.keyboard.press("Escape");
  assert.equal(await page.locator("#about").isVisible(), false);
  await context.close();
});
