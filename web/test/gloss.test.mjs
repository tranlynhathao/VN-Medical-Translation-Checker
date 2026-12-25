import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { check, lexicon } from "../lib/check.js";
import { gloss, prompt } from "../../scripts/gloss.mjs";

const { groups } = JSON.parse(readFileSync(new URL("../data/drugs.json", import.meta.url)));
const map = lexicon(groups);

test("how often, the medicine and units are written out in the other language", () => {
  assert.deepEqual(gloss("Tiêm heparin 10 đơn vị, hai ngày một lần.", "vi", groups, map), [
    ["đơn vị", "units"],
    ["hai ngày một lần", "every other day"],
  ]);
  assert.deepEqual(gloss("Uống amoxicilin mỗi 8 giờ.", "vi", groups, map), [
    ["amoxicilin", "amoxicillin"],
    ["mỗi 8 giờ", "every 8 hours"],
  ]);
  assert.deepEqual(gloss("Take warfarin twice a day.", "en", groups, map), [
    ["twice a day", "mỗi ngày 2 lần"],
  ]);
  assert.deepEqual(gloss("Khoa khám bệnh là đơn vị mới.", "vi", groups, map), []);
});

test("every several days is not read as every day", () => {
  for (const [vi, want] of [
    ["Uống cách ngày.", "every other day"],
    ["Uống cứ cách ngày một lần.", "every other day"],
    ["Uống hai ngày một lần.", "every other day"],
    ["Uống ba ngày một lần.", "once every 3 days"],
    ["Uống 2 ngày/lần.", "every other day"],
  ]) {
    assert.equal(gloss(vi, "vi", groups, map)[0][1], want, vi);
    assert.ok(check(vi, "Take it once a day.", "vi", map).some((f) => f.kind === "frequency"), vi);
  }
  assert.equal(gloss("Take it once every three days.", "en", groups, map)[0][1], "3 ngày một lần");
  assert.equal(check("Take it once every three days.", "Uống mỗi ngày một lần.", "en", map)[0]?.kind, "frequency");
});

test("a sentence with nothing to gloss gets the plain request", () => {
  assert.equal(prompt("Xin chào.", "vi", [], "terms"), "Translate the following text into English. Note that you should only output the translated result without any additional explanation:\n\nXin chào.");
  assert.match(prompt("a", "en", [["b", "c"]], "terms"), /^Reference the following translations:\nb translates to c\n/);
});

test("an interval in hours keeps the number that was written", () => {
  for (const hours of [5, 8, 36, 48, 72]) {
    assert.equal(gloss(`Uống cứ ${hours} giờ một lần.`, "vi", groups, map)[0][1], `every ${hours} hours`);
    assert.equal(gloss(`Take it every ${hours} hours.`, "en", groups, map)[0][1], `mỗi ${hours} giờ một lần`);
  }
});

test("no rate is glossed when the sentence has two rates or two medicines", () => {
  const rates = (s, from) => gloss(s, from, groups, map).filter(([, means]) => /a day|lần|every|once|twice/.test(means));
  assert.deepEqual(rates("Isoniazid 300 mg hàng ngày hoặc Clarithromycin 500 mg hai lần/ngày.", "vi"), []);
  assert.deepEqual(rates("Uống 1 viên hàng ngày, sau đó 2 lần/ngày.", "vi"), []);
  assert.deepEqual(rates("Take aspirin and warfarin twice a day.", "en"), []);
  assert.equal(rates("Take warfarin twice a day.", "en").length, 1);
});

test("an entry that says the same on both sides is left out", () => {
  assert.deepEqual(gloss("CISPLATIN must be diluted.", "en", groups, map), []);
});

test("routes, release form and puffs are written out", () => {
  const means = (s, from) => gloss(s, from, groups, map).map(([, m]) => m);
  assert.deepEqual(means("Give it subcutaneously.", "en"), ["dưới da"]);
  assert.deepEqual(means("Do not give by rapid intravenous injection.", "en"), ["tĩnh mạch"]);
  assert.deepEqual(means("Swallow the extended-release capsule.", "en"), ["giải phóng kéo dài"]);
  assert.deepEqual(means("Xịt 2 nhát, tiêm dưới da.", "vi"), ["puffs", "subcutaneous"]);
  assert.deepEqual(means("Huyết khối tĩnh mạch sâu.", "vi"), []);
});
