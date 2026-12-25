// What a finding means for the patient, as amounts that can be drawn: one dose against another, so many times a day against so many.

import { occurrences, value } from "./check.js";

const quote = (text, [a, b]) => text.slice(a, b).trim();

/** {what, left, right, times}: `times` is how many times larger the bigger one is, when both sides state one plain amount. */
export function amounts(finding, source, target, lang) {
  const other = lang === "en" ? "vi" : "en";
  const [left, right] = [finding.source.map((s) => quote(source, s)), finding.target.map((s) => quote(target, s))];
  const plain = { what: "words", left, right };
  if (finding.kind === "number" && left.length === 1 && right.length === 1) {
    const [a, b] = [[left[0], lang], [right[0], other]].map(([text, l]) => {
      const m = text.match(/^(\d+(?:[.,]\d+)*)\s*(\D*)$/u);
      const n = m && value(m[1], l);
      return typeof n === "number" && n > 0 ? { n, unit: m[2].trim().toLowerCase() } : null;
    });
    if (a && b && a.unit === b.unit && a.n !== b.n) return { what: "dose", left, right, a: a.n, b: b.n, times: Math.max(a.n, b.n) / Math.min(a.n, b.n) };
  }
  if (finding.kind === "frequency") {
    const [a, b] = [occurrences(source, lang), occurrences(target, other)].map((o) => (o.length === 1 && /^(\d+)\/day$/.exec(o[0].rate)?.[1]) || 0).map(Number);
    if (a && b && a <= 12 && b <= 12) return { what: "times", left, right, a, b, times: Math.max(a, b) / Math.min(a, b) };
  }
  if (finding.kind === "negation" && !left.length !== !right.length) return { what: "not", left, right };
  return plain;
}

/** Findings worth a drawing of their own: the 3 of "3 lần" is already drawn with how often. */
export function distinct(findings) {
  const inside = (spans, wider) => spans.every(([a, b]) => wider.some(([c, d]) => a >= c && b <= d));
  return findings.filter((f) => f.kind !== "number" || !findings.some((g) => g.kind === "frequency" && inside(f.source, g.source) && inside(f.target, g.target)));
}

/** Diameters whose areas stand as a to b; null when one would be too small to see. */
export function circles(a, b, largest = 76, smallest = 9) {
  const small = largest * Math.sqrt(Math.min(a, b) / Math.max(a, b));
  if (small < smallest) return null;
  return a > b ? [largest, small] : [small, largest];
}

/** Put edited sentences back where the originals stood, keeping line breaks and spacing. */
export function rejoin(text, before, after) {
  const whole = text.normalize("NFC");
  let out = "", at = 0;
  for (const [i, sentence] of before.entries()) {
    const k = whole.indexOf(sentence, at);
    if (k < 0) return after.join("\n");
    out += whole.slice(at, k) + after[i];
    at = k + sentence.length;
  }
  return out + whole.slice(at);
}
