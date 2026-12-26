// Compare a text with its translation and report differences that can hurt a patient:
// numbers, units, how often, "not", and medicine names. One file for the page and for the measurements.
// It reads words and digits, not meaning: a clean result is not a proof of a correct translation.

import { compareMeaning, holdsMeaning } from "./meaning.js";

export const KINDS = ["number", "unit", "frequency", "negation", "drug", "route", "form", "script", "opposite", "per-time", "disease"];

const L = "\\p{L}\\p{M}";
const word = (body) => new RegExp(`(?<![${L}\\d])(?:${body})(?![${L}])`, "giu");

// ---------- numbers ----------

const EN_WORDS = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, twelve: 12, thirteen: 13,
  fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60,
  seventy: 70, eighty: 80, ninety: 90, hundred: 100, once: 1, twice: 2, thrice: 3, single: 1, double: 2, half: 0.5, first: 1, second: 2, third: 3,
  jan: 1, feb: 2, mar: 3, apr: 4, jun: 6, jul: 7, aug: 8, sep: 9, sept: 9, oct: 10, nov: 11, dec: 12, january: 1, february: 2, march: 3, april: 4, may: 5, june: 6, july: 7, august: 8, september: 9, october: 10, november: 11, december: 12,
};
const VI_WORDS = {
  một: 1, hai: 2, ba: 3, bốn: 4, tư: 4, năm: 5, sáu: 6, bảy: 7, tám: 8, chín: 9, mười: 10, "hai mươi": 20, "ba mươi": 30, "bốn mươi": 40,
  "năm mươi": 50, "một trăm": 100, nửa: 0.5, đôi: 2, đầu: 1, nhất: 1, nhì: 2,
};
const ROMAN = { II: 2, III: 3, IV: 4, V: 5, VI: 6, VII: 7, VIII: 8, IX: 9, X: 10 };
const SCALE = { thousand: 1e3, million: 1e6, billion: 1e9, nghìn: 1e3, ngàn: 1e3, triệu: 1e6, tỷ: 1e9, tỉ: 1e9 };

export function value(raw, lang) {
  const thousands = lang === "en" ? "," : ".";
  const parts = raw.split(/[.,]/);
  if (parts.length === 1) return Number(raw);
  const seps = raw.match(/[.,]/g);
  const grouped = parts[0] !== "0" && parts.slice(1).every((p) => p.length === 3) && seps.every((s) => s === thousands);
  if (grouped) return Number(parts.join(""));
  if (parts.length === 2) return Number(parts.join("."));
  if (seps.at(-1) !== thousands && seps.slice(0, -1).every((s) => s === thousands)) return Number(parts.slice(0, -1).join("") + "." + parts.at(-1));
  return raw; // a date or a version: compared as written
}

function numbers(text, lang) {
  const out = [];
  // "triệu chứng" is a symptom, not a million.
  const scale = new RegExp(`^\\s*(${Object.keys(SCALE).join("|")})(?![${L}])(?!\\s*chứng)`, "iu");
  for (const m of text.matchAll(/\d+(?:[.,]\d+)*/g)) {
    let v = value(m[0], lang);
    let end = m.index + m[0].length;
    const s = text.slice(end).match(scale);
    if (s && typeof v === "number") {
      v = Math.round(v * SCALE[s[1].toLowerCase()] * 1e6) / 1e6;
      end += s[0].length;
    }
    out.push({ value: v, start: m.index, end });
  }
  return out;
}

// Numbers written as words. They can satisfy a digit on the other side but are never demanded.
function softNumbers(text, lang) {
  const table = lang === "en" ? EN_WORDS : VI_WORDS;
  const keys = Object.keys(table).sort((a, b) => b.length - a.length);
  const out = [...text.matchAll(word(keys.join("|")))].map((m) => table[m[0].toLowerCase()]);
  for (const m of text.matchAll(/(?<![\p{L}\d])(VIII|VII|VI|IV|IX|III|II|V|X)(?![\p{L}\d])/gu)) out.push(ROMAN[m[1]]);
  return out;
}

// ---------- units ----------

// [family, canonical, factor to the family base, spellings]
const UNITS = [
  ["conc", "mg/kg", 1, "mg\\s*/\\s*kg"],
  ["conc", "mcg/kg", 0.001, "(?:mcg|µg|μg)\\s*/\\s*kg"],
  ["conc", "mg/dl", 1, "mg\\s*/\\s*dl"],
  ["conc", "g/dl", 1, "g\\s*/\\s*dl"],
  ["conc", "g/l", 1, "g\\s*/\\s*l"],
  ["conc", "mg/ml", 1, "mg\\s*/\\s*ml"],
  ["conc", "mmol/l", 1, "mmol\\s*/\\s*l"],
  ["conc", "µmol/l", 1, "(?:µmol|μmol|umol|mcmol)\\s*/\\s*l"],
  ["conc", "u/l", 1, "(?:iu|ui|u)\\s*/\\s*l"],
  ["mass", "kg", 1e6, "kg|kilograms?"],
  ["mass", "mg", 1, "mg|milligrams?|miligam"],
  ["mass", "mcg", 1e-3, "mcg|µg|μg|micrograms?|microgam"],
  ["mass", "ng", 1e-6, "ng(?=[\\s.,;)/]|$)|nanograms?"],
  ["mass", "g", 1e3, "g(?![/\\p{L}])|grams?|gam"],
  ["volume", "ml", 1, "ml|millilit(?:er|re)s?|mililít"],
  ["volume", "dl", 100, "dl"],
  ["volume", "µl", 1e-3, "µl|μl"],
  ["volume", "l", 1000, "l(?![/\\p{L}])|lit(?:er|re)s?|lít"],
  ["iu", "iu", 1, "iu|ui|units?|đơn vị"],
  ["percent", "%", 1, "%|percent|phần trăm"],
  ["pressure", "mmhg", 1, "mm\\s*hg"],
  ["length", "mm", 1, "mm"],
  ["length", "cm", 10, "cm"],
  ["length", "µm", 1e-3, "µm|μm"],
  ["temp", "°c", 1, "°\\s*c|℃"],
  ["time", "second", 1, "seconds?|secs?|giây"],
  ["time", "minute", 1, "minutes?|mins?|phút"],
  ["time", "hour", 1, "hours?|hrs?|h(?![\\p{L}])|giờ|tiếng"],
  ["time", "day", 1, "days?|ngày"],
  ["time", "week", 1, "weeks?|wks?|tuần"],
  ["time", "month", 1, "months?|tháng"],
  ["time", "year", 1, "years?|yrs?|năm|tuổi"],
  ["form", "pill", 1, "tablets?|capsules?|pills?|caplets?|viên|nang"],
  ["form", "drop", 1, "drops?|giọt"],
  ["form", "puff", 1, "puffs?|nhát|hơi|(?:lần|liều)\\s*xịt|xịt"],
  ["form", "sachet", 1, "sachets?|packets?|gói"],
  ["form", "ampoule", 1, "ampoules?|ampules?|vials?|ống|lọ"],
];
const UNIT_RE = UNITS.map(([, , , re]) => new RegExp(`^(?:\\s|-|‐)*(?:${re})(?![\\p{L}])`, "iu"));
const DOSE = new Set(["mass", "volume", "conc", "iu", "percent", "pressure", "length", "temp"]);
const LINK = /^\s*(?:-|–|‐|~|±|x|×|to|and|or|và|đến|tới|hoặc)\s*$/iu;
const COMMA = /^\s*,\s*$/u;

function quantities(text, lang) {
  const nums = numbers(text, lang);
  const out = nums.map((n) => {
    const rest = text.slice(n.end, n.end + 24);
    for (let k = 0; k < UNITS.length; k++) {
      const m = rest.match(UNIT_RE[k]);
      if (m) return { ...n, family: UNITS[k][0], unit: UNITS[k][1], factor: UNITS[k][2], end: n.end + m[0].length, numberEnd: n.end };
    }
    return { ...n, numberEnd: n.end };
  });
  // "5, 10 and 20 mg": the unit belongs to the whole list.
  for (let i = out.length - 2; i >= 0; i--) {
    const [a, b] = [out[i], out[i + 1]];
    const between = text.slice(a.end, b.start);
    // A comma joins only inside a list that ends in "and"/"or"; "OR 0.46, 95% CI" is not a list.
    const listed = LINK.test(between) || (COMMA.test(between) && b.inherited);
    if (!a.unit && b.unit && listed) Object.assign(a, { family: b.family, unit: b.unit, factor: b.factor, inherited: true });
  }
  return out;
}

// Only these convert: 1 g is 1000 mg, but 3 weeks are never written as 3 days.
const CONVERTS = new Set(["mass", "volume", "length"]);
const base = (q) => (typeof q.value === "number" && CONVERTS.has(q.family) ? Math.round(q.value * q.factor * 1e9) / 1e9 : null);
const span = (q) => [q.start, q.end];
const show = (text, q) => text.slice(q.start, q.end).trim();

// `told` are the spans of a finding about how often: {source, target}. Their numbers are part of it.
function compareQuantities(src, tgt, srcSoft, tgtSoft, source, target, told) {
  const findings = [];
  // 1 g and 1000 mg say the same: match those first, then the rest by the written number.
  const usedS = new Set();
  const usedT = new Set();
  const pair = (test) => {
    src.forEach((a, i) => {
      if (usedS.has(i)) return;
      const j = tgt.findIndex((b, k) => !usedT.has(k) && test(a, b));
      if (j >= 0) {
        usedS.add(i);
        usedT.add(j);
      }
    });
  };
  pair((a, b) => a.value === b.value && a.unit === b.unit);
  pair((a, b) => a.family && a.family === b.family && base(a) !== null && base(a) === base(b));
  const unitTrouble = (a, b) => {
    if (a.unit === b.unit) return false;
    if (a.unit && b.unit) return true;
    // A dose that lost its unit, or "4 tablets" that became 4 of something else.
    const { family } = a.unit ? a : b;
    return family === "form" || DOSE.has(family);
  };
  src.forEach((a, i) => {
    if (usedS.has(i)) return;
    const j = tgt.findIndex((b, k) => !usedT.has(k) && a.value === b.value);
    if (j < 0) return;
    usedS.add(i);
    usedT.add(j);
    const b = tgt[j];
    if (unitTrouble(a, b))
      findings.push({ kind: "unit", message: `Đơn vị lệch: “${show(source, a)}” và “${show(target, b)}”`, source: [span(a)], target: [span(b)] });
  });
  const leftovers = (list, used, soft) => {
    const pool = [...soft];
    return list.filter((q, i) => {
      if (used.has(i)) return false;
      const k = pool.indexOf(q.value);
      if (k < 0) return true;
      pool.splice(k, 1);
      return false;
    });
  };
  const untold = (list, spans) => list.filter((q) => !spans.some(([a, b]) => q.start >= a && q.start < b));
  const lost = untold(leftovers(src, usedS, tgtSoft), told.source);
  const extra = untold(leftovers(tgt, usedT, srcSoft), told.target);
  if (lost.length || extra.length) {
    const list = (text, qs) => (qs.length ? qs.map((q) => `“${show(text, q)}”`).join(", ") : "không có");
    findings.push({
      kind: "number",
      message: `Số không khớp: bản gốc ${list(source, lost)}, bản dịch ${list(target, extra)}`,
      source: lost.map(span),
      target: extra.map(span),
    });
  }
  return findings;
}

// ---------- how often ----------

const COUNT = "\\d+|one|two|three|four|five|six|một|hai|ba|bốn|năm|sáu";
const count = (s) => (/^\d/.test(s) ? Number(s) : (EN_WORDS[s.toLowerCase()] ?? VI_WORDS[s.toLowerCase()]));
const PERIOD = { day: "day", daily: "day", week: "week", weekly: "week", month: "month", monthly: "month", ngày: "day", tuần: "week", tháng: "month" };
const per = (n, period) => `${Math.round(n * 100) / 100}/${period}`;

const FREQUENCY = {
  en: [
    [`(?:once\\s+)?every\\s+(${COUNT})\\s*(days?|weeks?|months?)`, (m) => per(1 / count(m[1]), PERIOD[m[2].toLowerCase().replace(/s$/, "")])],
    [`(?:(once|twice|thrice)|(${COUNT})\\s*times)\\s*(?:(?:a|per|each|every)\\s*|/\\s*)?(day|daily|week|weekly|month|monthly)`, (m) => per(m[1] ? EN_WORDS[m[1].toLowerCase()] : count(m[2]), PERIOD[m[3].toLowerCase()])],
    [`every\\s+(\\d+)\\s*(?:-|–|to)?\\s*(?:hours?|hrs?|h)`, (m) => per(24 / Number(m[1]), "day")],
    [`(\\d+)[- ]hourly`, (m) => per(24 / Number(m[1]), "day")],
    [`b\\.?i\\.?d\\.?`, () => per(2, "day")],
    [`t\\.?i\\.?d\\.?`, () => per(3, "day")],
    [`q\\.?i\\.?d\\.?`, () => per(4, "day")],
    [`every\\s+other\\s+day`, () => per(0.5, "day")],
  ],
  vi: [
    // First: "cách ngày một lần" is every other day, not "ngày một lần".
    [`cách\\s*ngày(?:\\s*(?:một|1)\\s*lần)?`, () => per(0.5, "day")],
    // First: "hai ngày một lần" is every two days, not "ngày một lần".
    [`(${COUNT})\\s*(ngày|tuần|tháng)\\s*(?:(?:một|1)\\s*|/\\s*)lần`, (m) => per(1 / count(m[1]), PERIOD[m[2].toLowerCase()])],
    [`(${COUNT})\\s*lần\\s*(?:/|một|mỗi|trong\\s*một|trong)?\\s*(ngày|tuần|tháng)`, (m) => per(count(m[1]), PERIOD[m[2].toLowerCase()])],
    [`(ngày|tuần|tháng)\\s*[,:]?\\s*(?:(?:uống|dùng|tiêm|nhỏ|xịt|bôi|đặt)\\s*)?(${COUNT})\\s*lần`, (m) => per(count(m[2]), PERIOD[m[1].toLowerCase()])],
    [`(?:mỗi|cách(?:\\s*nhau)?)\\s*(\\d+)\\s*(?:giờ|tiếng|h)`, (m) => per(24 / Number(m[1]), "day")],
    [`(\\d+)\\s*(?:giờ|tiếng)\\s*(?:một|/)\\s*lần`, (m) => per(24 / Number(m[1]), "day")],
  ],
};

/** Every "how often" the text states, as a rate and where it stands. */
export function frequencies(text, lang) {
  const out = [];
  for (const [body, read] of FREQUENCY[lang]) {
    for (const m of text.matchAll(word(body))) {
      const start = m.index;
      const end = start + m[0].length;
      if (!out.some((o) => start < o.end && end > o.start)) out.push({ rate: read(m), start, end });
    }
  }
  return out;
}

const DAILY = { en: "daily|every\\s*day|each\\s+day|(?:a|per)\\s+day", vi: "(?:hàng|hằng|mỗi|một)\\s*ngày" };

/** frequencies() and the plain "daily"s beside them: every time the text says how often. */
export function occurrences(text, lang) {
  const out = frequencies(text, lang);
  for (const m of text.matchAll(word(DAILY[lang]))) {
    const start = m.index;
    const end = start + m[0].length;
    if (!out.some((o) => start < o.end && end > o.start)) out.push({ rate: "1/day", start, end });
  }
  return out.sort((a, b) => a.start - b.start);
}

// The rate said after each medicine and before the next one.
function ratesByMedicine(meds, found) {
  const got = new Map();
  meds.forEach((med, i) => {
    const next = meds[i + 1]?.start ?? Infinity;
    const mine = found.filter((f) => f.start >= med.end && f.start < next).map((f) => f.rate);
    if (mine.length) got.set(med.id, [...(got.get(med.id) ?? []), ...mine].sort());
  });
  return got;
}

function compareFrequencies(source, target, from, to, ms, mt) {
  const [a, b] = [occurrences(source, from), occurrences(target, to)];
  // "daily" on one side and nothing countable on the other is normal wording.
  const specific = (list) => list.some((f) => f.rate !== "1/day");
  if (!(specific(a) || specific(b))) return [];
  const count = (list) => list.map((f) => f.rate).filter((r) => r !== "1/day").sort().join(" ");
  const kinds = (list) => new Set(list.map((f) => f.rate)).size;
  let differs = count(a) !== count(b);
  // With two rates or more, "daily" is one of them and has to be answered too.
  if (kinds(a) > 1 || kinds(b) > 1) differs ||= a.map((f) => f.rate).sort().join(" ") !== b.map((f) => f.rate).sort().join(" ");
  if (!differs) {
    const [x, y] = [ratesByMedicine(ms, a), ratesByMedicine(mt, b)];
    differs = [...x].some(([id, rates]) => y.has(id) && rates.join() !== y.get(id).join());
  }
  if (!differs) return [];
  const list = (text, fs) => (fs.length ? fs.map((f) => `“${show(text, f)}”`).join(", ") : "không thấy");
  return [{ kind: "frequency", message: `Số lần dùng lệch: bản gốc ${list(source, a)}, bản dịch ${list(target, b)}`, source: a.map(span), target: b.map(span) }];
}

// ---------- not ----------

// "strong": a plain negation that the other language must answer.
// "any": also the softer ways of saying it, which are enough to answer.
const NEGATION = {
  en: {
    strong: ["not(?!\\s+only)", "cannot", "no(?!\\.\\s*\\d)(?!\\s+only)", "never", "nor", "neither", "without", "contraindicated", "[a-z]+n['’]t", "none"],
    soft: [
      // Word beginnings that negate. "in" and "a" begin too many ordinary words, so those are listed.
      "un(?!der|it|til|ivers|ion|iqu)[a-z]{3,}", "non[- ]?[a-z]{3,}", "dis(?!ease|charg|tal|trict|tribut|cuss|pens|infect|locat)[a-z]{3,}",
      "in(?:active|adequa\\w*|sufficien\\w*|effective\\w*|complete\\w*|compatib\\w*|abilit\\w*|valid\\w*|accura\\w*|significan\\w*|appropriate|tolera\\w*|definite|determina\\w*|visible|frequent\\w*|operable)",
      "im(?:possible|proper\\w*|mobil\\w*|matur\\w*|balanc\\w*|paired)", "ir(?:regular\\w*|reversib\\w*)", "il(?:legal\\w*|logical)",
      "a(?:bnormal\\w*|typical\\w*|symptomatic|febrile|septic|bsen\\w*)","absent", "absence", "lack(?:s|ed|ing)?", "fail(?:s|ed|ure)?", "free", "negative", "avoid(?:s|ed|ing)?",
      "except", "rather than", "instead", "unless", "rarely", "seldom", "few", "little", "[a-z]+less", "exclud(?:e|es|ed|ing)", "stop", "yet to",
    ],
  },
  vi: {
    strong: ["(?<!hàng\\s)không(?!\\s+(?:khí|gian|quân|trung|chỉ|những))", "chưa", "chẳng", "đừng", "cấm", "chống chỉ định", "chớ"],
    soft: ["tránh", "thiếu", "vắng", "âm tính", "ngoại trừ", "trừ", "mất", "vô", "bất", "kém", "ngừng", "ít khi", "hiếm", "kháng", "phi"],
  },
};

// A Vietnamese question ends in "... không?" or "... chưa?": that word asks, it does not negate.
const asking = /(?:không|chưa)(?=\s*\?)/giu;

// Telling the patient to keep off something, which the translation has to keep as some kind of "no".
// "Hạn chế" asks for less, not for none; "để tránh" gives a purpose; "tránh thai" is contraception.
const BAN = {
  en: ["avoid(?:s|ed|ing)?", "refrain(?:s|ed|ing)?"],
  // "ăn kiêng" is a diet, not a thing forbidden.
  vi: ["(?<!(?:phòng|để|nhằm)\\s+)tránh(?!\\s+thai)", "(?<!ăn\\s+)kiêng"],
};
// Also enough to answer a ban.
const WARDING = {
  en: ["refrain\\w*", "avoid(?:ance|able)", "unavoidable", "abstain\\w*", "protect\\w*", "away\\s+from", "keep\\s+out", "prevent\\w*", "prohibit\\w*", "forbid\\w*"],
  vi: ["kiêng", "ngăn(?:\\s+(?:ngừa|chặn))?", "phòng\\s+(?:ngừa|tránh|chống)", "đề\\s+phòng"],
};

function negations(text, lang) {
  const cleaned = lang === "vi" ? text.replace(asking, (m) => " ".repeat(m.length)) : text;
  const find = (bodies) => [...cleaned.matchAll(word(bodies.join("|")))].map((m) => [m.index, m.index + m[0].length]);
  return { strong: find(NEGATION[lang].strong), soft: find(NEGATION[lang].soft), ban: find(BAN[lang]), warding: find(WARDING[lang]) };
}

function compareNegations(a, b) {
  if (a.strong.length && !b.strong.length && !b.soft.length && !b.ban.length)
    return [{ kind: "negation", message: "Bản gốc có ý phủ định (“không”, “chưa”, “cấm”) nhưng bản dịch không thấy", source: a.strong, target: [] }];
  // Two "not"s on one side and fewer ways of saying "not" on the other: one was lost, or one was added.
  const short = (many, few) => many.strong.length >= 2 && few.strong.length > 0 && few.strong.length + few.soft.length < many.strong.length;
  if (short(a, b) || short(b, a))
    return [{ kind: "negation", message: `Số chỗ phủ định lệch: bản gốc ${a.strong.length}, bản dịch ${b.strong.length}`, source: a.strong, target: b.strong }];
  if (b.strong.length && !a.strong.length && !a.soft.length && !a.ban.length)
    return [{ kind: "negation", message: "Bản dịch có ý phủ định mà bản gốc không có", source: [], target: b.strong }];
  if (a.ban.length && !b.strong.length && !b.soft.length && !b.warding.length)
    return [{ kind: "negation", message: "Bản gốc cấm (“tránh”, “kiêng”) nhưng bản dịch không cấm", source: a.ban, target: [] }];
  return [];
}

// ---------- medicine names ----------

// The same medicine is spelled a little differently in the two languages: amoxicillin, amoxicilin; cefuroxime, cefuroxim.
export function spelling(name) {
  return name.toLowerCase().replace(/y/g, "i").replace(/(.)\1+/g, "$1").replace(/s$/, "").replace(/e$/, "");
}

const STEMS = /(?:cilin|micin|ciclin|floxacin|pril|sartan|olol|statin|prazol|conazol|dipin|azepam|azolam|mab|tinib|gliptin|gliflozin|tidin|setron|vir|parin|profen)$/;
const STEM_START = /^cef[a-z]{4,}/;

export function lexicon(groups) {
  const map = new Map();
  groups.forEach((names, id) => names.forEach((n, i) => {
    const k = spelling(n);
    // A first name (the label) wins over another medicine's alias.
    if (!map.has(k) || i === 0) map.set(k, id);
  }));
  return map;
}

export function medicines(text, map) {
  const out = [];
  for (const m of text.matchAll(/[\p{L}\p{M}]+/gu)) {
    const w = m[0];
    if (w.length < 5 || !/^[A-Za-z]+$/.test(w)) continue;
    const k = spelling(w);
    const id = map.has(k) ? map.get(k) : (STEMS.test(k) && k.length > 6) || STEM_START.test(k) ? k : null;
    if (id !== null) out.push({ id, start: m.index, end: m.index + w.length });
  }
  return out;
}

function compareMedicines(a, b, source, target) {
  const ids = (list) => new Set(list.map((d) => d.id));
  const [sa, sb] = [ids(a), ids(b)];
  const lost = a.filter((d) => !sb.has(d.id));
  const extra = b.filter((d) => !sa.has(d.id));
  if (!lost.length && !extra.length) return [];
  const list = (text, ds) => (ds.length ? [...new Set(ds.map((d) => `“${show(text, d)}”`))].join(", ") : "không có");
  return [{ kind: "drug", message: `Tên thuốc lệch: bản gốc ${list(source, lost)}, bản dịch ${list(target, extra)}`, source: lost.map(span), target: extra.map(span) }];
}

// ---------- which dose belongs to which medicine ----------

const AMOUNT = new Set(["mass", "volume", "iu"]);

// Each amount goes with one medicine: "5 mg of warfarin" looks forward, "warfarin 5 mg" looks back.
// The first of the two in the sentence says which way this text is written.
function doses(text, meds, quantities) {
  const amounts = quantities.filter((q) => AMOUNT.has(q.family) && base(q) !== null || q.family === "iu");
  if (!meds.length || !amounts.length) return null;
  const forward = amounts[0].start < meds[0].start;
  const got = new Map();
  for (const q of amounts) {
    const med = forward ? meds.find((d) => d.start >= q.end) : [...meds].reverse().find((d) => d.end <= q.start);
    if (!med) return null;
    const amount = `${q.family}:${base(q) ?? q.value}`;
    got.set(med.id, [...(got.get(med.id) ?? []), { amount, q, med }]);
  }
  return got;
}

function compareDoses(a, b, source, target) {
  if (!a || !b || a.size < 2 || a.size !== b.size || ![...a.keys()].every((id) => b.has(id))) return [];
  const all = (m) => [...m.values()].flat().map((d) => d.amount).sort().join();
  const each = (list) => list.map((d) => d.amount).sort().join();
  // Only a pure exchange is reported here; a changed amount is already a "number" finding.
  if (all(a) !== all(b)) return [];
  const moved = [...a.keys()].filter((id) => each(a.get(id)) !== each(b.get(id)));
  if (!moved.length) return [];
  const spans = (m) => moved.flatMap((id) => m.get(id).map((d) => span(d.q)));
  const pairs = (text, m) => moved.map((id) => `“${show(text, m.get(id)[0].med)} ${show(text, m.get(id)[0].q)}”`).join(", ");
  return [{ kind: "drug", message: `Liều đổi chỗ giữa các thuốc: bản gốc ${pairs(source, a)}, bản dịch ${pairs(target, b)}`, source: spans(a), target: spans(b) }];
}

// ---------- all together ----------

/** Findings for one source text and its translation. `from` is "en" or "vi"; `map` comes from lexicon(), `diseases` from diseaseIndex(). */
export function check(source, target, from, map, diseases = null) {
  const to = from === "en" ? "vi" : "en";
  const [s, t] = [source.normalize("NFC"), target.normalize("NFC")];
  const [qs, qt] = [quantities(s, from), quantities(t, to)];
  const [ms, mt] = [medicines(s, map), medicines(t, map)];
  const often = compareFrequencies(s, t, from, to, ms, mt);
  const told = { source: often.flatMap((f) => f.source), target: often.flatMap((f) => f.target) };
  return [
    ...compareQuantities(qs, qt, softNumbers(s, from), softNumbers(t, to), s, t, told),
    ...often,
    ...compareNegations(negations(s, from), negations(t, to)),
    ...compareMedicines(ms, mt, s, t),
    ...compareDoses(doses(s, ms, qs), doses(t, mt, qt), s, t),
    ...compareMeaning(s, t, from, to, diseases),
  ];
}

// ---------- what cannot be checked ----------

const NAMES = { en: "tiếng Anh", vi: "tiếng Việt" };
const words = (text) => text.match(/[\p{L}\p{M}\d]+/gu) ?? [];

/** "vi" or "en" from the letters and the commonest words; null for a text too short to tell. */
export function language(text) {
  const all = words(text.normalize("NFC")).filter((w) => !/\d/.test(w));
  if (all.length < 3) return null;
  const marked = all.filter((w) => /[ăâđêôơư\u00C0-\u00C3\u00C8-\u00CA\u00CC\u00CD\u00D2-\u00D5\u00D9\u00DA\u00DD\u00E0-\u00E3\u00E8-\u00EA\u00EC\u00ED\u00F2-\u00F5\u00F9\u00FA\u00FD\u0128\u0129\u0168\u0169\u1EA0-\u1EF9]/iu.test(w)).length;
  const english = all.some((w) => /^(the|and|of|to|is|are|with|your|you|take|do|not|for|in|at|a)$/i.test(w));
  return marked / all.length >= 0.3 && !(english && marked / all.length < 0.6) ? "vi" : "en";
}

/** Why a sentence pair could not be checked, or null. `found` is what check() said of it: with a finding,
 * only a side in the wrong language is worth saying, and the findings stay. */
export function unchecked(source, target, from, map, diseases = null, found = []) {
  const to = from === "en" ? "vi" : "en";
  const [s, t] = [source.normalize("NFC"), target.normalize("NFC")];
  const [ls, lt] = [language(s), language(t)];
  if (ls && lt && ls === lt) return `hai bên cùng là ${NAMES[ls]}`;
  if (ls && ls !== from) return `bản gốc không phải ${NAMES[from]} như chiều dịch đã chọn`;
  if (lt && lt !== to) return `bản dịch không phải ${NAMES[to]}`;
  if (found.length) return null;
  if (words(s).length < 2 || words(t).length < 2) return "quá ngắn";
  const holds = (text, lang) => quantities(text, lang).length || occurrences(text, lang).length || negations(text, lang).strong.length || negations(text, lang).ban.length || medicines(text, map).length || holdsMeaning(text, lang, diseases);
  return holds(s, from) || holds(t, to) ? null : "không có số, đơn vị, phủ định, đường dùng, tên thuốc hay tên bệnh để đối chiếu";
}
