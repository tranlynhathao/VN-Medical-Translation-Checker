// What a source sentence says about how often, which medicine, which route, release form, puffs and "units",
// written out in the other language and put before the sentence in the translation prompt. It uses only
// what the page has: the checker's patterns and the medicine list.

import { frequencies, medicines, occurrences, spelling } from "../web/lib/check.js";
import { RELEASE, routes } from "../web/lib/meaning.js";

const ROUTE = { sc: ["subcutaneous", "dưới da"], im: ["intramuscular", "tiêm bắp"], iv: ["intravenous", "tĩnh mạch"], oral: ["oral", "đường uống"] };
const FORM = { extended: ["extended-release", "giải phóng kéo dài"], enteric: ["enteric-coated", "bao tan trong ruột"] };

/** "4/day" read from "mỗi 6 giờ" is written back as "every 6 hours", not as "4 times a day". */
function phrase(rate, matched, to) {
  const [n, period] = [Number(rate.split("/")[0]), rate.split("/")[1]];
  const en = to === "en";
  if (/giờ|tiếng|hour|(?<![\p{L}])hrs?(?![\p{L}])|\d\s*h(?![\p{L}])/iu.test(matched)) {
    // From the words themselves: the rounded rate would turn 72 hours into 73.
    const hours = Number(matched.match(/\d+/)?.[0] ?? Math.round(24 / n));
    return en ? `every ${hours} hours` : `mỗi ${hours} giờ một lần`;
  }
  const unit = en ? period : { day: "ngày", week: "tuần", month: "tháng" }[period];
  if (n < 1) {
    const every = Math.round(1 / n);
    if (every === 2 && period === "day") return en ? "every other day" : "cách ngày (hai ngày một lần)";
    return en ? `once every ${every} ${unit}s` : `${every} ${unit} một lần`;
  }
  if (!en) return `mỗi ${unit} ${n} lần`;
  return `${n === 1 ? "once" : n === 2 ? "twice" : `${n} times`} a ${unit}`;
}

/** [words in the source, what they are in the other language], in the order they appear. `groups` is the medicine list. */
export function gloss(source, from, groups, map) {
  const to = from === "en" ? "vi" : "en";
  const text = source.normalize("NFC");
  const meds = medicines(text, map);
  // With two rates or two medicines a gloss does not say which goes with which, and the model
  // has been seen to give one rate to all of them. Then no rate is glossed.
  const oneRate = new Set(occurrences(text, from).map((f) => f.rate)).size < 2 && new Set(meds.map((m) => m.id)).size < 2;
  const found = (oneRate ? frequencies(text, from) : []).map((f) => ({ start: f.start, term: text.slice(f.start, f.end), means: phrase(f.rate, text.slice(f.start, f.end), to) }));
  const side = to === "en" ? 0 : 1;
  for (const r of routes(text, from)) found.push({ start: r.start, term: text.slice(r.start, r.end), means: ROUTE[r.route][side] });
  for (const [name, words] of RELEASE)
    for (const m of text.matchAll(new RegExp(`(?<![\\p{L}])(?:${words[from]})(?![\\p{L}])`, "giu"))) found.push({ start: m.index, term: m[0], means: FORM[name][side] });
  const puffs = from === "vi" ? /(?<=\d\s*)(?:nhát(?:\s+xịt)?|(?:lần|liều)\s+xịt)/giu : /(?<![\p{L}])puffs?(?![\p{L}])/giu;
  for (const m of text.matchAll(puffs)) found.push({ start: m.index, term: m[0], means: to === "en" ? "puffs" : "nhát xịt" });
  for (const m of meds) {
    const written = text.slice(m.start, m.end);
    const label = groups[m.id]?.[0];
    // Only the medicine's own name: an alias may be a brand, or an ordinary word.
    if (label && spelling(label) === spelling(written)) found.push({ start: m.start, term: written, means: to === "en" ? label : written });
  }
  const units = from === "vi" ? /(?<=\d\s*)đơn vị/giu : /(?<=\d\s*)units?(?![\p{L}/])/giu;
  for (const m of text.matchAll(units)) found.push({ start: m.index, term: m[0], means: to === "en" ? "units" : "đơn vị" });
  const seen = new Set();
  return found
    .sort((a, b) => a.start - b.start)
    // An entry that says the same on both sides tells the model nothing, and has broken a sentence.
    .filter((f) => f.term.toLowerCase() !== f.means.toLowerCase())
    .filter((f) => !seen.has(f.term.toLowerCase()) && seen.add(f.term.toLowerCase()))
    .map((f) => [f.term, f.means]);
}

const LANGUAGE = { en: "English", vi: "Vietnamese" };

/** The prompt for one sentence. Without entries every wording is the model publisher's plain request. */
export function prompt(source, from, entries, wording) {
  const into = LANGUAGE[from === "en" ? "vi" : "en"];
  const plain = `Translate the following text into ${into}. Note that you should only output the translated result without any additional explanation`;
  if (!entries.length) return `${plain}:\n\n${source}`;
  if (wording === "terms")
    // The publisher's terminology template.
    return `Reference the following translations:\n${entries.map(([a, b]) => `${a} translates to ${b}`).join("\n")}\n\nTranslate the following text into ${into}. Note that you must ONLY output the translated result without any additional explanation:\n\n${source}`;
  if (wording === "background")
    return `[Background Information]\nThis is a medical instruction. In it, ${entries.map(([a, b]) => `"${a}" means "${b}"`).join("; ")}.\n\nPlease translate the following text into ${into}, taking the provided background information into consideration. Only output the translation.\n\n[Source Text]\n${source}`;
  if (wording === "inline") return `${plain}. Use these translations: ${entries.map(([a, b]) => `${a} = ${b}`).join("; ")}:\n\n${source}`;
  throw new Error(`unknown wording: ${wording}`);
}
