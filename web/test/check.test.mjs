import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { check, lexicon } from "../lib/check.js";

const map = lexicon(JSON.parse(readFileSync(new URL("../data/drugs.json", import.meta.url))).groups);
const kinds = (en, vi) => [...new Set(check(en, vi, "en", map).map((f) => f.kind))].sort();
const back = (vi, en) => [...new Set(check(vi, en, "vi", map).map((f) => f.kind))].sort();

const SAME = [
  ["Take 2 capsules and 1 sachet at night.", "Uống 2 viên nang và 1 gói vào buổi tối."],
  ["Metformin 500 mg and aspirin 81 mg.", "500 mg metformin và 81 mg aspirin."],
  ["Do not drink and do not drive.", "Không uống rượu và không lái xe."],
  ["Neither fever nor cough was reported.", "Không ghi nhận sốt hay ho, cũng không đau."],
  ["Take one 500 mg tablet every 6 hours.", "Uống 1 viên 500 mg mỗi 6 giờ."],
  ["Amoxicillin 500 mg three times a day for 7 days.", "Amoxicilin 500 mg, ngày uống 3 lần trong 7 ngày."],
  ["Ceftriaxone 1 g once daily.", "Ceftriaxon 1000 mg mỗi ngày."],
  ["The mean size was 3.15 cm in 1,250 patients (6.7%).", "Kích thước trung bình 3,15 cm ở 1.250 bệnh nhân (6,7%)."],
  ["Do not use in children under 12 years old.", "Không dùng cho trẻ dưới 12 tuổi."],
  ["Doses of 5, 10 and 20 mg were compared.", "So sánh các liều 5 mg, 10 mg và 20 mg."],
  ["Twice daily, or every 12 hours.", "Ngày 2 lần, hoặc mỗi 12 giờ."],
  ["The findings were abnormal.", "Kết quả không bình thường."],
  ["Acetaminophen is safe.", "Paracetamol an toàn."],
  ["Two patients died in June 2016.", "2 bệnh nhân tử vong vào tháng 6/2016."],
  ["Have you taken aspirin?", "Bạn đã uống aspirin chưa?"],
  ["Is it painful?", "Có đau không?"],
];

for (const [en, vi] of SAME) {
  test(`quiet: ${en}`, () => {
    assert.deepEqual(kinds(en, vi), []);
    assert.deepEqual(back(vi, en), []);
  });
}

const DIFFERENT = [
  ["unit", "Do not take more than 4 tablets a day.", "Đừng uống quá 4 bảng mỗi ngày."],
  ["unit", "Use 2 puffs when needed.", "Dùng 2 lần khi cần."],
  ["drug", "Take metformin 500 mg and aspirin 81 mg.", "Uống metformin 81 mg và aspirin 500 mg."],
  ["drug", "Give 5 mg of warfarin and 40 mg of omeprazole.", "Cho 40 mg warfarin và 5 mg omeprazole."],
  ["negation", "Do not drink alcohol and do not drive.", "Không uống rượu và được lái xe."],
  ["number", "Take 5 mg at night.", "Uống 50 mg vào buổi tối."],
  ["unit", "Levothyroxine 50 mcg every morning.", "Levothyroxine 50 mg mỗi sáng."],
  ["unit", "Give 5 ml of syrup.", "Cho uống 5 giọt siro."],
  ["unit", "Continue for 3 weeks.", "Tiếp tục trong 3 ngày."],
  ["frequency", "Take it twice a day.", "Uống ngày 3 lần."],
  ["frequency", "Take it every 8 hours.", "Uống mỗi 6 giờ."],
  ["frequency", "Methotrexate once a week.", "Methotrexate ngày 1 lần."],
  ["negation", "Do not drink alcohol.", "Bạn được uống rượu."],
  ["negation", "You may drive after this medicine.", "Không được lái xe sau khi dùng thuốc này."],
  ["drug", "Take metformin with food.", "Uống metoprolol cùng bữa ăn."],
  ["drug", "Stop warfarin before surgery.", "Ngừng thuốc trước khi mổ."],
];

for (const [kind, en, vi] of DIFFERENT) {
  test(`${kind}: ${en} / ${vi}`, () => {
    assert.ok(kinds(en, vi).includes(kind), `got ${kinds(en, vi)}`);
    assert.ok(back(vi, en).includes(kind), `vi→en got ${back(vi, en)}`);
  });
}

test("spans point at the words named", () => {
  const [f] = check("Take 5 mg.", "Uống 50 mg.", "en", map);
  assert.equal("Take 5 mg.".slice(...f.source[0]), "5 mg");
  assert.equal("Uống 50 mg.".slice(...f.target[0]), "50 mg");
});
