import { amounts, circles, distinct, rejoin } from "./lib/amounts.js";
import { check, language, lexicon, unchecked } from "./lib/check.js";
import { diseaseIndex } from "./lib/meaning.js";
import { cut, sentences } from "./lib/text.js";

const $ = (id) => document.getElementById(id);

const [drugs, samples, measured, named] = await Promise.all(["data/drugs.json", "data/samples.json", "data/measured.json", "data/diseases.json"].map((u) => fetch(u).then((r) => r.json())));
const map = lexicon(drugs.groups);
const diseases = diseaseIndex(named.diseases);

const from = () => new FormData($("form")).get("from");
const element = (tag, text, className) => Object.assign(document.createElement(tag), { textContent: text ?? "", className: className ?? "" });

function status(text) {
  $("status").textContent = text;
}

function marked(p, text, spans) {
  p.replaceChildren(...cut(text, spans).map(([piece, isMarked]) => (isMarked ? element("mark", piece) : piece)));
}

// ---------- one capsule per sentence ----------

const count = new Intl.NumberFormat("vi", { maximumFractionDigits: 1 });

/** The two readings of one finding, drawn small: a dose by area, times a day as so many pills, a "no". */
function drawing(finding, source, target, lang) {
  const said = amounts(finding, source, target, lang);
  if (said.what === "words") return null; // the sentence beside it says as much
  const pill = (size, extra = "") => {
    const one = element("i", "", extra);
    if (size) one.style.width = one.style.height = `${size.toFixed(1)}px`;
    return one;
  };
  const sizes = said.what === "dose" ? circles(said.a, said.b, 28, 5) : null;
  const pills = (n) => Array.from({ length: n }, () => pill(n > 6 ? 5 : 9));
  const [a, b] = sizes ? sizes.map((d) => [pill(d)])
    : said.what === "times" ? [pills(said.a), pills(said.b)]
    : said.what === "not" ? [said.left, said.right].map((words) => [pill(24, words.length ? "stop" : "")])
    : [[], []];
  const box = element("div", "", `drawing ${said.what}`);
  box.ariaHidden = "true"; // the list beside it says the same in words
  const side = (name, shapes) => {
    const shape = element("span", "", `shape ${name}`);
    shape.append(...shapes);
    return shape;
  };
  box.append(side("from", a), side("to", b));
  if (said.times) box.append(element("strong", `${said.b > said.a ? "gấp" : "chỉ còn 1 phần"} ${count.format(said.times)}${said.b > said.a ? " lần" : ""}`));
  return box;
}

/** Read the two halves again and open or close the capsule. The half being typed in is left alone. */
function read(li, lang, typing = false) {
  const [left, right] = li.children;
  const [source, target] = [left.textContent, right.textContent];
  // Vietnamese where English belongs: the English patterns would read "ăn no" as a "no", so say nothing of it.
  const found = language(lang === "en" ? source : target) === "vi" ? [] : check(source, target, lang, map, diseases);
  li.dataset.findings = found.length;
  const why = unchecked(source, target, lang, map, diseases, found);
  li.dataset.unchecked = why ?? "";
  marked(left, source, found.flatMap((f) => f.source));
  if (!typing) marked(right, target, found.flatMap((f) => f.target));
  // One drawing to a sentence: the first finding that has one.
  const drawn = distinct(found).map((f) => drawing(f, source, target, lang)).find(Boolean);
  li.querySelector(".drawn").replaceChildren(...(drawn ? [drawn] : []));
  const said = found.map((f) => element("li", f.message));
  if (why) said.push(element("li", `Chưa kiểm được: ${why}.`, "unread"));
  li.querySelector(".findings").replaceChildren(...said);
}

function row(source, target, lang) {
  const li = element("li", "", "pill");
  const left = element("p", source, "side half cap");
  const right = element("p", target, "side half body");
  left.lang = lang;
  right.lang = lang === "en" ? "vi" : "en";
  right.contentEditable = "plaintext-only";
  right.spellcheck = false;
  right.setAttribute("role", "textbox");
  right.setAttribute("aria-label", "Bản dịch của câu này, sửa được");
  const gap = element("div", "", "gap");
  gap.append(element("div", "", "drawn"), element("ul", "", "findings"));
  li.append(left, right, gap);
  right.addEventListener("keydown", (e) => e.key === "Enter" && !e.isComposing && e.preventDefault());
  right.addEventListener("input", (e) => {
    if (e.isComposing) return;
    read(li, lang, true);
    edited();
  });
  right.addEventListener("compositionend", () => { read(li, lang, true); edited(); });
  right.addEventListener("blur", () => read(li, lang));
  read(li, lang);
  return li;
}

let original = { text: "", pieces: [] };
let whole = false; // the two sides split into different numbers of sentences

function edited() {
  $("own").value = rejoin(original.text, original.pieces, [...$("rows").children].map((li) => li.children[1].textContent));
  verdict();
}

/** What the rules can say, and nothing about the sense of a sentence: they do not read it. */
function verdict() {
  const rows = [...$("rows").children];
  const total = rows.reduce((n, li) => n + Number(li.dataset.findings), 0);
  const where = rows.filter((li) => Number(li.dataset.findings)).length;
  const unread = rows.filter((li) => li.dataset.unchecked && !Number(li.dataset.findings));
  const read = rows.length - unread.length;
  const rest = unread.length ? ` ${unread.length} câu chưa kiểm được.` : "";
  let text;
  if (total) text = `${total} chỗ lệch ở ${where} trên ${rows.length} câu. Sửa thẳng vào nửa bản dịch. Nghĩa cả câu thì trang chưa kiểm được.${rest}`;
  else if (!read) text = `Chưa kiểm được: ${unread[0].dataset.unchecked}.`;
  else text = `Không thấy lỗi về số, đơn vị, số lần dùng, đường dùng, phủ định, tên thuốc, tên bệnh trong ${read} câu; chưa kiểm được nghĩa cả câu.${rest}`;
  if (whole) text += " Hai bên khác số câu nên được so cả đoạn, dễ bỏ sót.";
  if (["source", "own"].some((id) => $(id).value.length >= $(id).maxLength)) text += " Ô đã đầy: phần vượt quá 4000 ký tự không được kiểm.";
  $("verdict").textContent = text;
  $("result").classList.toggle("unread", !total && !read);
}

/** The halves come in from both sides; those that agree meet, the others stop short. */
function join() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  [...$("rows").children].forEach((li, i) => {
    const time = { duration: 360, delay: i * 50, easing: "cubic-bezier(.2, .9, .25, 1)", fill: "backwards" };
    const upright = innerWidth <= 760;
    for (const [half, way] of [[li.children[0], -1], [li.children[1], 1]])
      half.animate([{ transform: upright ? `translateX(${way * 24}px)` : `translateX(${way * 80}px)`, opacity: 0 }, { opacity: 1, offset: .35 }, { transform: "none", opacity: 1 }], time);
    for (const shape of li.querySelectorAll(".drawing i"))
      shape.animate([{ transform: "scale(0)" }, { transform: "none" }], { ...time, duration: 380, delay: i * 50 + 240 });
  });
}

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  const lang = from();
  const texts = sentences($("source").value);
  const own = sentences($("own").value);
  // A result left on screen would read as one for the emptied boxes.
  const missing = !texts.length ? "Chưa kiểm được: hãy dán văn bản gốc vào ô bên trái." : !own.length ? "Chưa kiểm được: hãy dán bản dịch cần kiểm." : "";
  if (missing) {
    $("result").hidden = true;
    return status(missing);
  }
  // Sentence by sentence when both sides split alike; otherwise the whole text as one row.
  const alike = own.length === texts.length;
  whole = !alike;
  const pairs = alike ? texts.map((t, i) => [t, own[i]]) : [[$("source").value.trim(), $("own").value.trim()]];
  original = { text: $("own").value, pieces: pairs.map(([, t]) => t) };
  $("rows").replaceChildren(...pairs.map(([s, t]) => row(s, t, lang)));
  $("result").hidden = false;
  $("result").scrollTop = 0;
  verdict();
  // Nothing was compared when no sentence could be read, and the line must not say otherwise.
  status($("result").classList.contains("unread") ? "" : alike ? "Đã đối chiếu từng câu." : "Đã đối chiếu cả đoạn.");
  join();
});

$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("own").value);
    status("Đã chép bản dịch.");
  } catch {
    $("own").select();
    status("Trình duyệt không cho chép; bản dịch đã được chọn sẵn trong ô.");
  }
});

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

$("open-about").addEventListener("click", () => $("about").showModal());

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

// Every harmful translation of the measurement as one small capsule: filled when the page marked it, hollow when it did not.
const tally = measured.rows.map((r) => r[2].match(/^(\d+) \/ (\d+)/).slice(1).map(Number)).reduce(([a, b], [c, d]) => [a + c, b + d]);
$("caught").append(...Array.from({ length: tally[1] }, (_, i) => element("i", "", i < tally[0] ? "seen" : "")));

// The page opens on a worked example, already checked, not on an empty box: the one with planted mistakes shows what the page looks for.
$("samples").lastElementChild.click();
