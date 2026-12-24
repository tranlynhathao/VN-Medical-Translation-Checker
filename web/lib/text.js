// Cut a document into sentences: the models translate one at a time, and the check is per sentence.
export function sentences(text) {
  return text
    .normalize("NFC")
    .split(/\n+|(?<=[.!?…])(?<!\b(?:e\.g|i\.e|vs|Dr|BS|TS|No)\.)\s+(?=[\p{Lu}\d“"(-])/u)
    .map((s) => s.trim())
    .filter(Boolean);
}

/** Split `text` at the spans, returning [piece, isMarked] pairs. Overlapping spans are merged. */
export function cut(text, spans) {
  const merged = [];
  for (const [a, b] of [...spans].sort((x, y) => x[0] - y[0])) {
    const last = merged.at(-1);
    if (last && a <= last[1]) last[1] = Math.max(last[1], b);
    else merged.push([a, b]);
  }
  const out = [];
  let at = 0;
  for (const [a, b] of merged) {
    if (a > at) out.push([text.slice(at, a), false]);
    out.push([text.slice(a, b), true]);
    at = b;
  }
  if (at < text.length) out.push([text.slice(at), false]);
  return out;
}
