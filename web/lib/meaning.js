// Differences of meaning that leave numbers and names alone: the route of a medicine, its release form,
// letters of another script, a word turned into its opposite, a rate per minute or per hour, and one
// disease named instead of another. Word patterns only, like the rest of the checker.

const L = "\\p{L}\\p{M}";
const word = (body) => new RegExp(`(?<![${L}\\d])(?:${body})(?![${L}])`, "giu");
const find = (text, body) => [...text.matchAll(word(body))].map((m) => [m.index, m.index + m[0].length]);
const show = (text, spans) => [...new Set(spans.map(([a, b]) => `“${text.slice(a, b)}”`))].join(", ");

// ---------- route ----------

// [name, label, {en, vi} words that state it, {en, vi} softer words that are enough to answer it]
export const ROUTES = [
  ["sc", "tiêm dưới da", { en: "subcutaneous(?:ly)?|under\\s+the\\s+skin|s\\.c\\.|(?-i:SC|SQ|SubQ)", vi: "dưới\\s*da|(?-i:TDD)" }, {}],
  ["im", "tiêm bắp", { en: "intramuscular(?:ly)?|into\\s+(?:the|a)\\s+muscle|i\\.m\\.|(?-i:IM)", vi: "tiêm\\s*bắp|(?-i:TB)(?=\\s*(?:/|,|hoặc|hay|TM|$))" }, {}],
  ["iv", "tĩnh mạch", { en: "intravenous(?:ly)?|into\\s+(?:the|a)\\s+vein|i\\.v\\.|(?-i:IV)(?=\\s+(?:injection|infusion|bolus|drip|push|over|every))", vi: "(?:tiêm|truyền|đường)(?:\\s+(?:truyền|chậm|nhanh|trực\\s+tiếp|vào|đường))*\\s+tĩnh\\s*mạch|vào\\s+(?:trong\\s+|đường\\s+)?tĩnh\\s*mạch|(?-i:TTM|TMC)" }, { en: "infus\\w*|drip|(?-i:IV)", vi: "truyền|tĩnh\\s*mạch" }],
  ["oral", "đường uống", { en: "oral(?:ly)?(?!\\s+(?:cavity|cancer|mucosa|hygiene|health|ulcer\\w*|lesion\\w*|surg\\w*|candid\\w*|feeding))|by\\s+mouth|per\\s+os|p\\.o\\.", vi: "đường\\s+uống" }, { en: "swallow\\w*|drink\\w*|tak(?:e|es|en|ing)|ingest\\w*", vi: "uống" }],
];

/** Every route the text states, in the order it appears: {route, start, end}. */
export function routes(text, lang) {
  return ROUTES.flatMap(([route, , words]) => find(text, words[lang]).map(([start, end]) => ({ route, start, end }))).sort((a, b) => a.start - b.start);
}

function compareRoutes(s, t, from, to) {
  const [a, b] = [routes(s, from), routes(t, to)];
  const soft = (text, lang) => ROUTES.filter(([, , , more]) => more[lang] && find(text, more[lang]).length).map(([name]) => name);
  const answered = (list, text, lang) => new Set([...list.map((r) => r.route), ...soft(text, lang)]);
  const inT = answered(b, t, to);
  const inS = answered(a, s, from);
  const lost = a.filter((r) => !inT.has(r.route));
  const added = b.filter((r) => !inS.has(r.route));
  if (!lost.length && !added.length) return [];
  const spans = (list) => list.map((r) => [r.start, r.end]);
  const list = (text, rs) => (rs.length ? show(text, spans(rs)) : "không có");
  // Where one side has nothing extra, say which routes it does state: "không có" only when it states none.
  return [{ kind: "route", message: `Đường dùng lệch: bản gốc ${list(s, lost.length ? lost : a)}, bản dịch ${list(t, added.length ? added : b)}`, source: spans(lost), target: spans(added) }];
}

// ---------- release form ----------

export const RELEASE = [
  ["extended", { en: "(?:extended|prolonged|sustained|modified|controlled|slow)[- ]release|(?-i:XR|SR|XL)", vi: "(?:giải\\s*phóng|phóng\\s*thích)(?:\\s+có)?\\s+(?:kéo\\s*dài|chậm|biến\\s*đổi|có\\s+kiểm\\s+soát)|(?:tác\\s*dụng|tác\\s*động)\\s+kéo\\s*dài" }, { en: "long[- ]acting", vi: "kéo\\s*dài|chậm" }],
  ["enteric", { en: "enteric[- ]coated|gastro[- ]resistant", vi: "bao\\s+tan\\s+(?:trong|ở)\\s+ruột|kháng\\s+dịch\\s+(?:vị|dạ\\s+dày)|tan\\s+trong\\s+ruột" }, {}],
];

function compareRelease(s, t, from, to) {
  const out = [];
  for (const [name, words, soft] of RELEASE) {
    const [a, b] = [find(s, words[from]), find(t, words[to])];
    const answered = (hits, text, lang) => hits.length || (soft[lang] && find(text, soft[lang]).length);
    const lost = a.length && !answered(b, t, to);
    const added = b.length && !answered(a, s, from);
    if (!lost && !added) continue;
    const label = name === "extended" ? "phóng thích kéo dài" : "bao tan trong ruột";
    out.push({ kind: "form", message: `Dạng thuốc lệch: ${lost ? "bản gốc" : "bản dịch"} có “${label}”, bên kia không thấy`, source: a, target: b });
  }
  return out;
}

// ---------- letters of another script ----------

const FOREIGN = /[\p{Script=Han}\p{Script=Hangul}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Thai}\p{Script=Cyrillic}\p{Script=Arabic}]+/gu;

function compareScript(s, t) {
  const spans = [...t.matchAll(FOREIGN)].filter((m) => !s.includes(m[0])).map((m) => [m.index, m.index + m[0].length]);
  return spans.length ? [{ kind: "script", message: `Bản dịch lẫn chữ lạ: ${show(t, spans)}`, source: [], target: spans }] : [];
}

// ---------- a word turned into its opposite ----------

// Each row is one scale: the words of each end in both languages. A finding needs one end lost and
// another end gained, so a word left out or said differently raises nothing.
const vi = (nouns) => ({ up: `tăng\\s+(?:${nouns})`, down: `(?:hạ|giảm)\\s+(?:${nouns})` });
const HYPER = [
  ["calci máu", "calc(?:a?emi)", "(?:nồng\\s+độ\\s+)?(?:calci|canxi)(?:um)?(?:\\s+(?:trong\\s+)?(?:máu|huyết))?|(?:calci|canxi)\\s*huyết"],
  ["kali máu", "kal(?:a?emi)", "kali(?:\\s+(?:máu|huyết))"],
  ["natri máu", "natr(?:a?emi)", "natri(?:\\s+(?:máu|huyết))"],
  ["magnesi máu", "magnes(?:a?emi)", "(?:magnesi|magiê|magie)(?:\\s+(?:máu|huyết))"],
  ["đường huyết", "glyc(?:a?emi)", "đường\\s*(?:huyết|(?:trong\\s+)?máu)|glucose\\s+(?:máu|huyết)"],
  ["tuyến giáp", "thyroid", "năng\\s+(?:tuyến\\s+)?giáp"],
].map(([name, en, nouns]) => [
  name,
  { en: { up: `hyper${en}\\w*`, down: `hypo${en}\\w*` }, vi: name === "tuyến giáp" ? { up: "cường\\s+(?:tuyến\\s+)?giáp", down: "(?:suy|nhược)\\s+(?:tuyến\\s+)?giáp" } : vi(nouns) },
]);
// High or low blood pressure, in words as well as in "hyper-" and "hypo-". A medicine "hạ huyết áp"
// lowers it, and so does one that "làm giảm" it: that is not the patient's pressure being low.
const PRESSURE = [
  "huyết áp",
  {
    en: { up: "hypertensi(?:on|ve)\\w*|high\\s+blood\\s+pressure", down: "hypotensi(?:on|ve)\\w*|low\\s+blood\\s+pressure" },
    vi: {
      up: "tăng\\s+huyết\\s*áp|cao\\s+huyết\\s*áp|huyết\\s*áp\\s+(?:quá\\s+|tăng\\s+)?cao",
      down: "(?<!(?:thuốc|làm|giúp|để|nhằm|dụng)\\s+)(?:hạ|giảm)\\s+huyết\\s*áp|huyết\\s*áp\\s+(?:quá\\s+)?thấp|tụt\\s+huyết\\s*áp",
    },
  },
];
// Where the English speaks of bringing the pressure down, "hạ" and "giảm" answer that and name no state.
const LOWERING = /(?:lower|reduc|decreas|control)\w*\s+(?:[\w-]+\s+){0,2}blood[- ]pressure|blood[- ]pressure[- ]lowering|anti-?hypertensive/iu;
const SCALES = [
  ...HYPER,
  PRESSURE,
  ["mức độ", { en: { mild: "mild(?:ly)?", moderate: "moderate(?:ly)?", severe: "severe(?:ly)?" }, vi: { mild: "nhẹ", moderate: "trung\\s+bình|vừa\\s+phải|(?:mức\\s+độ|đến|hoặc)\\s+vừa|vừa(?=\\s+(?:đến|và|hoặc)\\s+nặng)", severe: "(?<!cân\\s)(?<!thể\\s)nặng|nghiêm\\s+trọng|trầm\\s+trọng" } }],
  ["cấp hay mạn", { en: { acute: "acute(?:ly)?", chronic: "chronic(?:ally)?" }, vi: { acute: "cấp\\s+tính|(?<!cung\\s)cấp(?=\\s*(?:[,.;)]|$))|(?:suy|viêm|hội\\s+chứng)[\\p{L}\\p{M}\\s]{1,20}?\\s+cấp(?!\\s+(?:cứu|độ|phát))", chronic: "(?:mạn|mãn)(?:\\s+tính)?" } }],
  ["trái hay phải", { en: { left: "left(?=\\s+(?:eye|ear|arm|leg|side|lung|kidney|ventric\\w*|atri\\w*|knee|hand|foot|hip|breast))", right: "right(?=\\s+(?:eye|ear|arm|leg|side|lung|kidney|ventric\\w*|atri\\w*|knee|hand|foot|hip|breast))" }, vi: { left: "(?:mắt|tai|tay|chân|bên|phổi|thận|thất|nhĩ|gối|háng|vú)\\s+trái", right: "(?:mắt|tai|tay|chân|bên|phổi|thận|thất|nhĩ|gối|háng|vú)\\s+phải" } }],
  ["tăng hay giảm liều", { en: { up: "(?:increas|rais|escalat)\\w*\\s+(?:(?:the|your|this|in)\\s+)?(?:\\w+\\s+)?dos\\w*|dos(?:e|age)s?\\s+(?:should\\s+be\\s+|may\\s+be\\s+|can\\s+be\\s+)?(?:increas|escalat)\\w*", down: "(?:reduc|decreas|lower)\\w*\\s+(?:(?:the|your|this|in)\\s+)?(?:\\w+\\s+)?dos\\w*|dos(?:e|age)s?\\s+(?:should\\s+be\\s+|may\\s+be\\s+|can\\s+be\\s+)?(?:reduc|decreas|lower)\\w*" }, vi: { up: "tăng\\s+(?:dần\\s+)?liều", down: "(?:giảm|hạ)\\s+(?:dần\\s+)?liều" } }],
];

function compareOpposites(s, t, from, to) {
  const out = [];
  for (const [name, words] of SCALES) {
    const read = (text, lang) => Object.fromEntries(Object.entries(words[lang]).map(([end, body]) => [end, find(text, body)]));
    const [a, b] = [read(s, from), read(t, to)];
    if (name === "huyết áp" && LOWERING.test(from === "en" ? s : t)) {
      const [text, side] = from === "en" ? [t, b] : [s, a];
      side.down = side.down.filter(([x, y]) => !/^(?:hạ|giảm)/iu.test(text.slice(x, y)));
    }
    const lost = Object.keys(a).filter((end) => a[end].length && !b[end].length);
    const added = Object.keys(b).filter((end) => b[end].length && !a[end].length);
    if (!lost.length || !added.length) continue;
    const source = lost.flatMap((end) => a[end]);
    const target = added.flatMap((end) => b[end]);
    out.push({ kind: "opposite", message: `Nghĩa ngược hoặc đổi mức (${name}): bản gốc ${show(s, source)}, bản dịch ${show(t, target)}`, source, target });
  }
  // "total" turned into "maximum", or the other way round.
  const total = { en: "total", vi: "tổng" };
  const most = { en: "max(?:imum|imal(?:ly)?)?|no(?:t)?\\s+more\\s+than|not\\s+(?:to\\s+)?exceed\\w*|up\\s+to|at\\s+most|limit", vi: "tối\\s+đa|không\\s+(?:được\\s+)?(?:vượt\\s+)?quá" };
  for (const [had, got, label] of [
    [total, most, "“tổng” thành “tối đa”"],
    [{ en: "max(?:imum|imal)?", vi: "tối\\s+đa" }, total, "“tối đa” thành “tổng”"],
  ]) {
    const [a, b] = [find(s, had[from]), find(t, got[to])];
    const keep = had === total ? total : { en: most.en, vi: most.vi };
    if (a.length && b.length && !find(t, keep[to]).length && !find(s, got[from]).length) out.push({ kind: "opposite", message: `Nghĩa đổi: ${label}`, source: a, target: b });
  }
  return out;
}

// ---------- per minute, per hour, per day ----------

const PER = { phút: "minute", min: "minute", mins: "minute", minute: "minute", giờ: "hour", h: "hour", hr: "hour", hour: "hour", ngày: "day", day: "day", d: "day" };
const AMOUNT = "(?:ml|mg|mcg|µg|μg|ng|g|iu|ui|u|mui|units?|đơn\\s*vị|lần|beats?|nhịp|breaths?|mmol|meq|l)";

function perTime(text) {
  const out = [];
  const slash = new RegExp(`(?<![\\p{L}])${AMOUNT}(?:\\s*/\\s*(?:kg|m2|m²))?\\s*(?:/|\\s+per\\s+)\\s*(?:(?:kg|m2|m²)\\s*/\\s*)?(phút|mins?|minute|giờ|hr|hour|h|ngày|day|d)(?![\\p{L}])`, "giu");
  for (const m of text.matchAll(slash)) out.push({ per: PER[m[1].toLowerCase()], start: m.index, end: m.index + m[0].length });
  return out;
}

function comparePerTime(s, t) {
  const [a, b] = [perTime(s), perTime(t)];
  const has = (list) => new Set(list.map((x) => x.per));
  const lost = a.filter((x) => !has(b).has(x.per));
  const added = b.filter((x) => !has(a).has(x.per));
  if (!lost.length || !added.length) return [];
  const spans = (list) => list.map((x) => [x.start, x.end]);
  return [{ kind: "per-time", message: `Đơn vị theo thời gian lệch: bản gốc ${show(s, spans(lost))}, bản dịch ${show(t, spans(added))}`, source: spans(lost), target: spans(added) }];
}

// ---------- one disease named instead of another ----------

// Words that name no particular disease; a translation may use any of them for a fuller name.
const GENERIC = new Set(["disease", "illness", "disorder", "syndrome", "infection", "injury", "pain", "fever", "cancer", "neoplasm", "neoplasms", "tumor", "tumour", "allergy", "bệnh", "ung thư", "dị ứng", "nhiễm trùng", "hội chứng", "rối loạn"]);

/** `entries` is [{en: [names], vi: [names]}]; the longest name wins where two overlap. */
export function diseaseIndex(entries) {
  const index = { en: new Map(), vi: new Map(), longest: { en: 1, vi: 1 } };
  entries.forEach((entry, id) => {
    for (const lang of ["en", "vi"])
      for (const name of entry[lang]) {
        const words = name.toLowerCase().normalize("NFC").match(/[\p{L}\p{M}\d]+/gu) ?? [];
        const key = words.join(" ");
        if (key.length < 4 || GENERIC.has(key)) continue;
        if (!index[lang].has(key)) index[lang].set(key, new Set());
        index[lang].get(key).add(id);
        index.longest[lang] = Math.min(8, Math.max(index.longest[lang], words.length));
      }
  });
  return index;
}

function diseasesIn(text, lang, index) {
  const words = [...text.toLowerCase().matchAll(/[\p{L}\p{M}\d]+/gu)];
  const out = [];
  for (let i = 0; i < words.length; i++) {
    for (let n = Math.min(index.longest[lang], words.length - i); n > 0; n--) {
      const ids = index[lang].get(words.slice(i, i + n).map((w) => w[0]).join(" "));
      if (!ids) continue;
      out.push({ ids, start: words[i].index, end: words[i + n - 1].index + words[i + n - 1][0].length });
      i += n - 1;
      break;
    }
  }
  return out;
}

function compareDiseases(s, t, from, to, index) {
  if (!index) return [];
  const [a, b] = [diseasesIn(s, from, index), diseasesIn(t, to, index)];
  // Only where each side names one disease: with more, a name left out or said more fully looks like
  // a change, and nearly every such flag on published pairs was a false one.
  if (a.length !== 1 || b.length !== 1 || [...a[0].ids].some((id) => b[0].ids.has(id))) return [];
  const spans = [[a[0].start, a[0].end]];
  const other = [[b[0].start, b[0].end]];
  return [{ kind: "disease", message: `Tên bệnh lệch: bản gốc ${show(s, spans)}, bản dịch ${show(t, other)}`, source: spans, target: other }];
}

/** Whether one side names anything this file compares. */
export function holdsMeaning(s, lang, index) {
  const words = [...RELEASE.map(([, w]) => w[lang]), ...SCALES.flatMap(([, w]) => Object.values(w[lang]))];
  return routes(s, lang).length > 0 || words.some((body) => find(s, body).length) || perTime(s).length > 0 || (index ? diseasesIn(s, lang, index).length > 0 : false);
}

/** The findings of this file for one sentence pair. `s` and `t` are already NFC. */
export function compareMeaning(s, t, from, to, index) {
  return [
    ...compareRoutes(s, t, from, to),
    ...compareRelease(s, t, from, to),
    ...compareScript(s, t),
    ...compareOpposites(s, t, from, to),
    ...comparePerTime(s, t),
    ...compareDiseases(s, t, from, to, index),
  ];
}
