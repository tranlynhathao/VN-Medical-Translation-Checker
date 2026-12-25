import { check, lexicon } from "./lib/check.js";
import { diseaseIndex } from "./lib/meaning.js";
import { cut, sentences } from "./lib/text.js";
import { load, translate } from "./lib/translator.js";

const $ = (id) => document.getElementById(id);

const [drugs, samples, measured, named] = await Promise.all(["data/drugs.json", "data/samples.json", "data/measured.json", "data/diseases.json"].map((u) => fetch(u).then((r) => r.json())));
const map = lexicon(drugs.groups);
const diseases = diseaseIndex(named.diseases);

const from = () => new FormData($("form")).get("from");
const element = (tag, text, className) => Object.assign(document.createElement(tag), { textContent: text ?? "", className: className ?? "" });

function status(text) {
  $("status").textContent = text;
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
  const found = check(source, target, lang, map, diseases);
  const li = element("li");
  li.dataset.findings = found.length;
  li.append(marked(source, found.flatMap((f) => f.source), lang), marked(target, found.flatMap((f) => f.target), other));
  if (found.length) {
    const list = element("ul", "", "findings");
    for (const f of found) list.append(element("li", f.message));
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
    : `Không thấy lệch về số, đơn vị, số lần dùng, đường dùng, phủ định hay tên thuốc, tên bệnh trong ${rows.length} câu. Điều đó chưa có nghĩa là bản dịch đúng.`;
  $("verdict").className = count ? "alert" : "";
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  const lang = from();
  const texts = sentences($("source").value);
  const own = sentences($("own").value);
  if (!texts.length) return status("Hãy dán văn bản gốc vào ô bên trên.");
  if (!own.length) return status("Hãy dán bản dịch cần kiểm.");
  // Sentence by sentence when both sides split alike; otherwise the whole text as one row.
  const alike = own.length === texts.length;
  const pairs = alike ? texts.map((t, i) => [t, own[i]]) : [[$("source").value.trim(), $("own").value.trim()]];
  $("rows").replaceChildren(...pairs.map(([s, t]) => row(s, t, lang)));
  $("result").hidden = false;
  status(alike ? "Đã đối chiếu từng câu." : "Hai bên có số câu khác nhau nên được đối chiếu cả đoạn.");
  verdict();
});

// ---------- machine translation, on request ----------

let engine = null;
let running = null; // AbortController of the download or translation under way

function busy(controller) {
  running = controller;
  $("stop").hidden = !controller;
  for (const button of [$("translate"), $("fetch"), $("go"), ...$("samples").children]) button.disabled = !!controller;
}

async function translateAll() {
  const lang = from();
  const texts = sentences($("source").value);
  busy(new AbortController());
  const pairs = [];
  $("rows").replaceChildren();
  try {
    for (const [i, text] of texts.entries()) {
      status(`Đang dịch câu ${i + 1} trên ${texts.length}…`);
      const got = await translate(engine, text, lang, drugs.groups, map, running.signal);
      running.signal.throwIfAborted();
      pairs.push(got);
      $("own").value = pairs.join("\n");
      $("rows").append(row(text, got, lang));
      $("result").hidden = false;
      verdict();
    }
    status("Máy đã dịch và đối chiếu từng câu. Câu không bị đánh dấu vẫn có thể sai.");
  } catch (error) {
    status(running.signal.aborted ? `Đã dừng sau ${pairs.length} trên ${texts.length} câu.` : `Không dịch được: ${error.message}`);
  } finally {
    busy(null);
  }
}

$("translate").addEventListener("click", async () => {
  if (!sentences($("source").value).length) return status("Hãy dán văn bản gốc vào ô bên trên.");
  if (engine) return translateAll();
  $("download").hidden = false;
  const adapter = await navigator.gpu?.requestAdapter().catch(() => null);
  $("slow").hidden = !!adapter;
  status("Cần tải mô hình trước khi dịch.");
});

$("fetch").addEventListener("click", async () => {
  busy(new AbortController());
  status("Đang tải mô hình…");
  $("progress").hidden = false;
  try {
    engine = await load(running.signal, (loaded, total) => {
      $("progress").value = loaded / total;
      status(loaded < total ? `Đã tải ${Math.floor((100 * loaded) / total)}% của 1,35 GB.` : "Đang nạp mô hình vào bộ nhớ…");
    });
    $("download").hidden = true;
  } catch (error) {
    status(running.signal.aborted ? "Đã dừng tải. Phần đã tải được giữ lại cho lần sau." : `Không tải được mô hình: ${error.message}`);
  } finally {
    $("progress").hidden = true;
    busy(null);
  }
  if (engine) await translateAll();
});

$("stop").addEventListener("click", () => running?.abort());

for (const sample of samples.samples) {
  const button = element("button", sample.label);
  button.type = "button";
  button.addEventListener("click", () => {
    for (const other of $("samples").children) other.setAttribute("aria-pressed", other === button);
    $("form").elements.from.value = sample.from;
    $("source").value = sample.source;
    $("own").value = sample.own;
    $("form").requestSubmit();
  });
  $("samples").append(button);
}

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

// The page opens on a worked example, already checked, not on an empty box.
$("samples").firstElementChild.click();
