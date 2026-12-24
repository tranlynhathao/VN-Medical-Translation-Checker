// Translate a split with the page's own model (int8 ONNX in a headless browser), so that the page is scored
// as visitors get it, tokenizer and quantisation included.
//   node scripts/translate_page.mjs OUTPUTS SPLIT.jsonl [SPLIT.jsonl …]
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { basename, join } from "node:path";
import { chromium } from "playwright";
import { serve } from "../web/test/server.mjs";

const [out, ...splits] = process.argv.slice(2);
const server = await serve();
const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.locator("#samples button").first().waitFor();
  for (const split of splits) {
    if (basename(split).startsWith("final")) throw new Error("the final sets are opened once, by the final scoring");
    const rows = readFileSync(split, "utf8").trim().split("\n").map((l) => JSON.parse(l));
    for (const [from, to] of [["en", "vi"], ["vi", "en"]]) {
      const file = join(out, `page.${basename(split, ".jsonl")}.${from}-${to}.jsonl`);
      if (existsSync(file)) continue;
      const started = Date.now();
      const texts = await page.evaluate(
        ({ from, sources }) =>
          new Promise((ok, fail) => {
            window.worker ??= new Worker("worker.js", { type: "module" });
            const got = [];
            const id = from + sources.length;
            window.worker.onmessage = ({ data }) => {
              if (data.id !== id) return;
              if (data.type === "sentence") got[data.index] = data.text;
              if (data.type === "done") ok(got);
              if (data.type === "error") fail(new Error(data.message));
            };
            window.worker.postMessage({ id, from, texts: sources });
          }),
        { from, sources: rows.map((r) => r[from]) },
      );
      writeFileSync(file, rows.map((r, i) => JSON.stringify({ line: r.line, block: r.block, hyp: texts[i] })).join("\n") + "\n");
      console.log(`${basename(file)}: ${texts.length} sentences in ${Math.round((Date.now() - started) / 1000)} s`);
    }
  }
} finally {
  await browser.close();
  server.close();
}
