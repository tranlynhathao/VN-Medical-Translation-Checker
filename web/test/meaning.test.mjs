import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { check, lexicon } from "../lib/check.js";
import { diseaseIndex } from "../lib/meaning.js";

const { groups } = JSON.parse(readFileSync(new URL("../data/drugs.json", import.meta.url)));
const map = lexicon(groups);
const diseases = diseaseIndex([
  { en: ["schizophrenia"], vi: ["tâm thần phân liệt"] },
  { en: ["bipolar disorder", "bipolar mania"], vi: ["rối loạn lưỡng cực", "hưng cảm lưỡng cực"] },
]);
const kinds = (s, t, from = "en") => check(s, t, from, map, diseases).map((f) => f.kind);

// kind, English, a wrong Vietnamese rendering, a right one
const CASES = [
  ["frequency", "Take isoniazid daily and clarithromycin twice a day.", "Uống isoniazid 2 lần/ngày và clarithromycin 2 lần/ngày.", "Uống isoniazid hàng ngày và clarithromycin 2 lần/ngày."],
  ["frequency", "Take aspirin twice a day and warfarin three times a day.", "Uống aspirin 3 lần/ngày và warfarin 2 lần/ngày.", "Uống aspirin 2 lần/ngày và warfarin 3 lần/ngày."],
  ["route", "Inject 30 mg subcutaneously.", "Tiêm bắp 30 mg.", "Tiêm dưới da 30 mg."],
  ["route", "Give 15 mg under the skin.", "Cho 15 mg qua da.", "Tiêm 15 mg dưới da."],
  ["route", "Take 5 mg.", "Tiêm tĩnh mạch 5 mg.", "Uống 5 mg."],
  ["form", "Do not crush the extended-release tablet.", "Không nghiền viên tiêm tĩnh mạch.", "Không nghiền viên phóng thích kéo dài."],
  ["form", "Swallow the enteric-coated tablet.", "Nuốt viên nén.", "Nuốt viên bao tan trong ruột."],
  ["script", "Patients receiving dialysis.", "Bệnh nhân đang接受 thẩm phân.", "Bệnh nhân đang được thẩm phân."],
  ["opposite", "Used for hypercalcemia.", "Dùng cho hạ calci máu.", "Dùng cho tăng calci máu."],
  ["opposite", "The total daily dose is 10 mg.", "Liều tối đa mỗi ngày là 10 mg.", "Tổng liều mỗi ngày là 10 mg."],
  ["opposite", "For moderately ill patients.", "Cho bệnh nhân bị nhẹ.", "Cho bệnh nhân mức độ vừa."],
  ["opposite", "For acute pain.", "Cho đau mạn tính.", "Cho đau cấp tính."],
  ["opposite", "Put drops in the left eye.", "Nhỏ vào mắt phải.", "Nhỏ vào mắt trái."],
  ["opposite", "Reduce the dose.", "Tăng liều.", "Giảm liều."],
  ["per-time", "Creatinine clearance below 30 ml/min.", "Độ thanh thải creatinin dưới 30 ml/giờ.", "Độ thanh thải creatinin dưới 30 ml/phút."],
  ["disease", "Approved for bipolar mania.", "Được duyệt cho tâm thần phân liệt.", "Được duyệt cho hưng cảm lưỡng cực."],
];

for (const [kind, source, wrong, right] of CASES)
  test(`${kind}: ${source} / ${wrong}`, () => {
    assert.ok(kinds(source, wrong).includes(kind), `got ${kinds(source, wrong)}`);
    assert.ok(!kinds(source, right).includes(kind), `the right one got ${kinds(source, right)}`);
  });

test("the same holds from Vietnamese", () => {
  assert.ok(kinds("Tiêm dưới da 5 mg.", "Inject 5 mg intramuscularly.", "vi").includes("route"));
  assert.ok(!kinds("Uống 1 viên.", "Take 1 tablet by mouth.", "vi").includes("route"));
  assert.ok(kinds("Hạ kali máu.", "Hyperkalaemia.", "vi").includes("opposite"));
  assert.ok(kinds("Lọc dưới 30 ml/phút.", "Clearance below 30 ml/hour.", "vi").includes("per-time"));
});
