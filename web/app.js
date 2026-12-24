import { check, lexicon } from "./lib/check.js";
import { MODELS } from "./lib/models.js";
import { cut, sentences } from "./lib/text.js";

const $ = (id) => document.getElementById(id);

const [drugs, samples, measured] = await Promise.all(["data/drugs.json", "data/samples.json", "data/measured.json"].map((u) => fetch(u).then((r) => r.json())));
const map = lexicon(drugs.groups);
let worker = null;
let job = 0;

const from = () => new FormData($("form")).get("from");
const element = (tag, text, className) => Object.assign(document.createElement(tag), { textContent: text ?? "", className: className ?? "" });

function status(text) {
  $("status").textContent = text;
}

function idleStatus() {
  status($("has-own").checked ? "Đối chiếu không cần tải mô hình." : `Câu mẫu đã tính sẵn. Câu bạn tự gõ cần tải mô hình khoảng ${MODELS[from()].megabytes} MB, một lần.`);
}

function marked(text, spans, lang) {
  const p = element("p", "", "side");
  p.lang = lang;
  for (const [piece, isMarked] of cut(text, spans)) p.append(isMarked ? element("mark", piece) : piece);
  return p;
}

/** One row per sentence: source, translation, and what does not match. */
function row(source, target, lang) {
  const other = lang === "en" ? "vi" : "en";
  const found = target === null ? [] : check(source, target, lang, map);
  const li = element("li");
  li.dataset.findings = found.length;
  li.append(marked(source, found.flatMap((f) => f.source), lang), marked(target ?? "Đang dịch…", found.flatMap((f) => f.target), other));
  if (found.length) {
    const list = element("ul", "", "findings");
    for (const f of found) {
      list.append(element("li", f.message));
    }
    li.append(list);
  }
  return li;
}

function verdict() {
  const rows = [...$("rows").children];
  const count = rows.reduce((n, li) => n + Number(li.dataset.findings), 0);
  const where = rows.filter((li) => Number(li.dataset.findings)).length;
  $("verdict").textContent = count
    ? `${count} chỗ lệch ở ${where} trên ${rows.length} câu. Hãy đọc lại những câu có gạch đỏ.`
    : `Không thấy lệch về số, đơn vị, số lần dùng, phủ định hay tên thuốc trong ${rows.length} câu. Điều đó chưa có nghĩa là bản dịch đúng.`;
  $("verdict").className = count ? "alert" : "";
}

function show(sources, targets, lang) {
  $("rows").replaceChildren(...sources.map((s, i) => row(s, targets[i] ?? null, lang)));
  $("result").hidden = false;
  $("verdict").textContent = "";
}

function translate(texts, lang) {
  worker ??= new Worker("worker.js", { type: "module" });
  const id = ++job;
  $("go").disabled = true;
  status("Đang chuẩn bị mô hình…");
  const fail = (message) => {
    $("go").disabled = false;
    worker.terminate();
    worker = null;
    status(`Không dịch được: ${message}. Kiểm tra mạng (lần đầu cần tải mô hình) rồi bấm lại.`);
  };
  worker.onerror = (e) => fail(e.message || "không chạy được mô hình trong trình duyệt này");
  worker.onmessage = ({ data }) => {
    if (data.type === "progress") return status(`Đang tải mô hình: ${(data.bytes / 1e6).toFixed(0)} MB`);
    if (data.id !== id) return;
    if (data.type === "error") return fail(data.message);
    if (data.type === "sentence") {
      $("rows").children[data.index].replaceWith(row(texts[data.index], data.text, lang));
      status(`Đã dịch ${data.index + 1}/${texts.length} câu`);
    }
    if (data.type === "done") {
      $("go").disabled = false;
      status("Xong. Bản dịch làm trên máy bạn, không gửi đi đâu.");
      verdict();
    }
  };
  worker.postMessage({ id, from: lang, texts });
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  const lang = from();
  const texts = sentences($("source").value);
  if (!texts.length) return status("Hãy dán văn bản gốc vào ô bên trên.");
  job++; // anything still coming from an earlier run is ignored
  if ($("has-own").checked) {
    const own = sentences($("own").value);
    if (!own.length) return status("Hãy dán bản dịch cần kiểm.");
    // Sentence by sentence when both sides split alike; otherwise the whole text as one row.
    const alike = own.length === texts.length;
    show(alike ? texts : [$("source").value.trim()], alike ? own : [$("own").value.trim()], lang);
    status(alike ? "Đã đối chiếu từng câu." : "Hai bên có số câu khác nhau nên được đối chiếu cả đoạn.");
    return verdict();
  }
  // A sample that was not edited has its translation stored: no model needed.
  const sample = samples.samples.find((s) => !s.own && s.from === lang && s.source === $("source").value);
  if (sample) {
    show(texts, sample.translation, lang);
    status("Bản dịch của câu mẫu đã tính sẵn bằng cùng mô hình, không tải gì.");
    return verdict();
  }
  show(texts, [], lang);
  translate(texts, lang);
});

$("has-own").addEventListener("change", () => {
  $("own-box").hidden = !$("has-own").checked;
  $("go").textContent = $("has-own").checked ? "Đối chiếu" : "Dịch và đối chiếu";
  idleStatus();
});
for (const radio of $("form").elements.from) radio.addEventListener("change", idleStatus);

for (const sample of samples.samples) {
  const button = element("button", sample.label);
  button.type = "button";
  button.addEventListener("click", () => {
    for (const other of $("samples").children) other.setAttribute("aria-pressed", other === button);
    $("form").elements.from.value = sample.from;
    $("source").value = sample.source;
    $("has-own").checked = Boolean(sample.own);
    $("own").value = sample.own ?? "";
    $("has-own").dispatchEvent(new Event("change"));
    $("form").requestSubmit();
  });
  $("samples").append(button);
}

if (measured.rows) {
  const wrap = element("div", "", "table-wrap");
  const table = element("table");
  table.append(element("caption", measured.caption));
  for (const [i, cells] of [measured.head, ...measured.rows].entries()) {
    const tr = element("tr");
    tr.append(...cells.map((c) => element(i ? "td" : "th", c)));
    // On a phone each model is a block and every figure carries its column's name.
    if (i) [...tr.children].forEach((td, k) => (td.dataset.head = measured.head[k]));
    table.append(tr);
  }
  wrap.append(table);
  $("measured").append(wrap);
}
idleStatus();
// The page opens on a worked example, already translated and checked, not on an empty box.
$("samples").firstElementChild.click();
