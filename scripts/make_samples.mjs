// Fill web/data/samples.json with what the page's own model writes for each sample, run in the browser.
//   node scripts/make_samples.mjs
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { chromium } from "playwright";
import { MODELS } from "../web/lib/models.js";
import { serve } from "../web/test/server.mjs";

const file = new URL("../web/data/samples.json", import.meta.url);
const data = JSON.parse(readFileSync(file));
const server = await serve();
const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  page.on("console", (m) => m.type() === "error" && console.error(m.text()));
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.locator("#samples button").first().waitFor();
  for (const sample of data.samples.filter((s) => !s.own)) {
    delete sample.translation;
    await page.check(`input[name=from][value=${sample.from}]`);
    // The trailing line keeps the text different from any stored sample, so the model runs.
    await page.fill("#source", sample.source + "\n.");
    await page.click("#go");
    await page.getByText(/^(Xong\.|Không dịch được)/).waitFor({ timeout: 900_000 });
    const status = await page.locator("#status").textContent();
    if (!status.startsWith("Xong")) throw new Error(status);
    const lines = await page.locator("#rows > li > .side:nth-child(2)").allTextContents();
    sample.translation = lines.slice(0, sample.source.split("\n").length);
    sample.sha256 = createHash("sha256").update(sample.source).digest("hex");
    sample.model = `${MODELS[sample.from].id}@${MODELS[sample.from].revision}`;
    console.log(sample.label, sample.translation);
  }
  writeFileSync(file, JSON.stringify(data, null, 1) + "\n");
} finally {
  await browser.close();
  server.close();
}
