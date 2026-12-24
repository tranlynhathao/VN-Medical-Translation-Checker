// The checker over a JSON-lines file of {source, target, from}; one line of findings out per line in.
// The measurements call this so that they run the very code the page runs.
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { check, lexicon } from "../web/lib/check.js";

const map = lexicon(JSON.parse(readFileSync(new URL("../web/data/drugs.json", import.meta.url))).groups);
for await (const line of createInterface({ input: process.stdin, crlfDelay: Infinity })) {
  const { source, target, from } = JSON.parse(line);
  process.stdout.write(JSON.stringify(check(source, target, from, map).map((f) => ({ kind: f.kind, message: f.message }))) + "\n");
}
