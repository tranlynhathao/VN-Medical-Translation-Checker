// What is drawn between the two halves, and how an edited sentence goes back into the pasted text.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { amounts, circles, distinct, rejoin } from "../lib/amounts.js";
import { check, lexicon } from "../lib/check.js";

const map = lexicon(JSON.parse(readFileSync(new URL("../data/drugs.json", import.meta.url))).groups);
const read = (source, target, lang = "en") => distinct(check(source, target, lang, map)).map((f) => amounts(f, source, target, lang));

test("a dose ten times too large is drawn as ten times the area", () => {
  const [dose] = read("Take 5 mg of warfarin once a day.", "Uống 50 mg warfarin ngày 1 lần.");
  assert.deepEqual([dose.what, dose.a, dose.b, dose.times], ["dose", 5, 50, 10]);
  const [a, b] = circles(dose.a, dose.b);
  assert.ok(Math.abs((b / a) ** 2 - 10) < 1e-9);
});

test("each language keeps its own decimal sign", () => {
  const [dose] = read("Take 2.5 mg daily.", "Uống 25 mg mỗi ngày.");
  assert.equal(dose.times, 10);
  assert.equal(read("Uống 1.000 mg mỗi ngày.", "Take 100 mg daily.", "vi")[0].times, 10);
});

test("doses with different units are not drawn against each other", () => {
  assert.ok(read("Take 5 mg at night.", "Uống 50 ml vào buổi tối.").every((d) => d.what !== "dose"));
});

test("a difference too large to draw to scale is only written", () => {
  assert.equal(circles(1, 1000), null);
});

test("times a day become that many pills, and the number is not drawn twice", () => {
  const drawn = read("Take aspirin twice a day.", "Uống aspirin ngày 3 lần.");
  assert.deepEqual(drawn.map((d) => [d.what, d.a, d.b]), [["times", 2, 3]]);
});

test("a lost not is drawn as such", () => {
  assert.equal(read("Do not take aspirin.", "Uống aspirin.")[0].what, "not");
});

test("an edited sentence goes back with the line breaks around it", () => {
  assert.equal(rejoin("Một. Hai.\n\nBa.\n", ["Một.", "Hai.", "Ba."], ["Một.", "Hai mươi.", "Ba."]), "Một. Hai mươi.\n\nBa.\n");
});
