// Four gaps in the rules, each found with a sentence written for it, both ways round.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { check, lexicon } from "../lib/check.js";
import { diseaseIndex } from "../lib/meaning.js";

const data = (name) => JSON.parse(readFileSync(new URL(`../data/${name}.json`, import.meta.url)));
const map = lexicon(data("drugs").groups);
const diseases = diseaseIndex(data("diseases").diseases);
const found = (en, vi, from = "en") => check(...(from === "en" ? [en, vi] : [vi, en]), from, map, diseases);
const kinds = (...args) => found(...args).map((f) => f.kind);

/** [English, Vietnamese] pairs checked in both directions. */
const both = (name, kind, caught, quiet) =>
  test(name, () => {
    for (const from of ["en", "vi"]) {
      for (const [en, vi] of caught) assert.ok(kinds(en, vi, from).includes(kind), `${from}: missed ${en} | ${vi}`);
      for (const [en, vi] of quiet) assert.ok(!kinds(en, vi, from).includes(kind), `${from}: false alarm ${en} | ${vi} | ${found(en, vi, from).map((f) => f.message)}`);
    }
  });

both("high blood pressure is not low blood pressure", "opposite",
  [
    ["The patient has high blood pressure.", "Bệnh nhân bị hạ huyết áp."],
    ["The patient has hypertension.", "Bệnh nhân bị huyết áp thấp."],
    ["The patient has low blood pressure.", "Bệnh nhân bị tăng huyết áp."],
    ["Watch for hypotension.", "Theo dõi huyết áp cao."],
    ["He has high blood pressure.", "Ông ấy bị tụt huyết áp."],
  ],
  [
    ["The patient has high blood pressure.", "Bệnh nhân bị tăng huyết áp."],
    ["She has hypertension.", "Cô ấy bị cao huyết áp."],
    ["She has low blood pressure.", "Cô ấy bị tụt huyết áp."],
    ["This medicine treats high blood pressure.", "Đây là thuốc hạ huyết áp."],
    ["This medicine lowers blood pressure in people with high blood pressure.", "Thuốc này làm giảm huyết áp ở người huyết áp cao."],
    ["Use it to reduce blood pressure.", "Dùng để giảm huyết áp."],
    ["It helps lower your blood pressure.", "Nó giúp hạ huyết áp của bạn."],
    ["Lower your high blood pressure with exercise.", "Hạ huyết áp bằng cách tập thể dục."],
    ["Do not stop your antihypertensive medicine.", "Không ngừng thuốc hạ huyết áp."],
  ]);

test("a ban lost on the way is seen", () => {
  // From English: "avoid" and "refrain from".
  assert.ok(kinds("Avoid alcohol while taking metronidazole.", "Hãy uống rượu khi dùng metronidazole.").includes("negation"));
  assert.ok(kinds("Refrain from smoking.", "Hãy hút thuốc.").includes("negation"));
  // From Vietnamese: "tránh", "kiêng" and "cấm".
  for (const [en, vi] of [["Drink alcohol while taking metronidazole.", "Tránh uống rượu khi dùng metronidazole."], ["Drink alcohol.", "Kiêng rượu."], ["Smoke here.", "Cấm hút thuốc ở đây."]])
    assert.ok(kinds(en, vi, "vi").includes("negation"), vi);
});

both("a ban kept in other words is not reported", "negation",
  [],
  [
    ["Avoid alcohol while taking metronidazole.", "Tránh uống rượu khi dùng metronidazole."],
    ["Avoid alcohol while taking metronidazole.", "Không nên uống rượu khi dùng metronidazole."],
    ["Avoid alcohol while taking metronidazole.", "Không dùng rượu khi đang uống metronidazole."],
    ["Avoid grapefruit juice.", "Kiêng nước ép bưởi."],
    ["Refrain from driving.", "Không lái xe."],
    ["Treatment includes avoidance of the causes.", "Điều trị bao gồm việc tránh các nguyên nhân."],
    ["Restrict the sodium in your diet.", "Hạn chế chế độ ăn kiêng natri."],
    ["Protect from light.", "Bảo quản tránh ánh sáng."],
    ["Take with food to prevent nausea.", "Uống cùng thức ăn để tránh buồn nôn."],
    ["You may use a contraceptive pill.", "Bạn có thể dùng thuốc tránh thai."],
    ["Limit salt in your meals.", "Hạn chế muối trong bữa ăn."],
  ]);

test("limiting is not forbidding: a ban turned into less is reported", () => {
  assert.ok(kinds("Avoid alcohol.", "Hạn chế uống rượu.").includes("negation"));
});

test("the route the translation states is named", () => {
  for (const from of ["en", "vi"]) {
    const [route] = found("Inject 10 units under the skin.", "Tiêm 10 đơn vị vào tĩnh mạch.", from).filter((f) => f.kind === "route");
    assert.match(route.message, /vào tĩnh mạch/);
    assert.match(route.message, /under the skin/);
    assert.doesNotMatch(route.message, /không có/);
  }
  assert.deepEqual(kinds("Give it into a vein.", "Tiêm vào tĩnh mạch."), []);
  assert.deepEqual(kinds("Inject 10 units under the skin.", "Tiêm 10 đơn vị dưới da."), []);
});

test("a number that is part of how often is counted once", () => {
  for (const from of ["en", "vi"]) assert.deepEqual(kinds("Take metformin twice a day.", "Uống metoprolol ngày 3 lần.", from).sort(), ["drug", "frequency"]);
  for (const from of ["en", "vi"]) assert.deepEqual(kinds("Take 500 mg 2 times a day.", "Uống 500 mg ngày 3 lần.", from), ["frequency"]);
  // A number outside it is still a number of its own.
  assert.deepEqual(kinds("Take 5 mg twice a day.", "Uống 50 mg ngày 3 lần.").sort(), ["frequency", "number"]);
  assert.deepEqual(kinds("Take 500 mg 2 times a day.", "Uống 500 mg ngày 2 lần."), []);
});
