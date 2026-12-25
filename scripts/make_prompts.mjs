// The prompt the page would send for each sentence: {source, from} per line in, {prompt, entries} per line out.
//   node scripts/make_prompts.mjs WORDING
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { lexicon } from "../web/lib/check.js";
import { gloss, prompt } from "../web/lib/gloss.js";

const { groups } = JSON.parse(readFileSync(new URL("../web/data/drugs.json", import.meta.url)));
const map = lexicon(groups);
for await (const line of createInterface({ input: process.stdin, crlfDelay: Infinity })) {
  const { source, from } = JSON.parse(line);
  const entries = gloss(source, from, groups, map);
  process.stdout.write(JSON.stringify({ prompt: prompt(source, from, entries, process.argv[2]), entries }) + "\n");
}
