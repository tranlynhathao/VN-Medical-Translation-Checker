import assert from "node:assert/strict";
import { test } from "node:test";
import { language, lexicon, unchecked } from "../lib/check.js";

const map = lexicon([["aspirin"], ["paracetamol"]]);

test("the language of a side is read from its letters, and a short one is left alone", () => {
  assert.equal(language("Uống thuốc sau khi ăn."), "vi");
  assert.equal(language("Take the medicine after meals."), "en");
  assert.equal(language("Ask Dr. Nguyễn Văn Hùng before you take it."), "en");
  assert.equal(language("Nghỉ ngơi."), null);
});

test("what the rules cannot read is named, and what they can is not", () => {
  assert.equal(unchecked("Aspirin", "Aspirin", "en", map), "quá ngắn");
  assert.match(unchecked("It is a nice day.", "Trời hôm nay rất đẹp.", "en", map), /^không có số/);
  assert.match(unchecked("Rest well at home.", "Rest well at home.", "en", map), /cùng là tiếng Anh/);
  assert.match(unchecked("Nghỉ ngơi ở nhà nhé.", "Nghỉ ngơi ở nhà nhé.", "vi", map), /cùng là tiếng Việt/);
  assert.equal(unchecked("Take aspirin after meals.", "Uống aspirin sau khi ăn.", "en", map), null);
  assert.equal(unchecked("Take 5 mg at night.", "Uống 5 mg vào buổi tối.", "en", map), null);
});
