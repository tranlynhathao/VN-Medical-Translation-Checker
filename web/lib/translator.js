// Hy-MT3 1.8B in the browser through wllama. Nothing here is fetched until the visitor asks to translate.
// The only script is the copy of wllama in ../vendor; everything fetched from elsewhere is checked against
// a SHA-256 written here before it is used.

import { gloss, prompt } from "./gloss.js";
import { blobSha256 } from "./sha256.js";

export const MODEL = {
  url: "https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/02969629feae5b30a9c084179517a5de188f8862/Hy-MT3-1.8B-Q4_K_M.gguf",
  bytes: 1348432160,
  sha256: "bae6e591103654ff43ef0de7d1492f6e6df1f955505f6bb2cc52e86fc399a942",
};
const CDN = "https://cdn.jsdelivr.net/npm/@wllama";
export const ENGINE = {
  wasm: { url: `${CDN}/wllama@4.1.0/esm/wasm/wllama.wasm`, sha256: "4479bbad00e1d88b434c846313ceac3e47b4fb96107e691546e78ea3d99f62f5" },
  // For browsers without JSPI or relaxed SIMD.
  compat: { url: `${CDN}/wllama-compat@4.1.0/wasm/wllama.wasm`, sha256: "2e2607e958db4acb1938fdda61bced292eefbde8d79bb6e3293db2392be8cd3d" },
};

/** Fetch one of the engine's files and give back a local address of exactly the bytes that were checked. */
async function checked({ url, sha256 }, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  const bytes = await response.arrayBuffer();
  const digest = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map((v) => v.toString(16).padStart(2, "0")).join("");
  if (digest !== sha256) throw new Error(`${url} is not the file this page was built with; it was not run`);
  return URL.createObjectURL(new Blob([bytes], { type: "application/wasm" }));
}

/** Download (or take from the browser's cache) and load the model. `progress` gets bytes loaded and bytes in all. */
export async function load(signal, progress) {
  const { Wllama } = await import("../vendor/wllama/index.js");
  const logger = { debug() {}, log() {}, warn() {}, error: (...a) => console.error(...a) };
  const paths = { default: ENGINE.wasm.url };
  const compat = { wasm: ENGINE.compat.url };
  const engine = new Wllama(paths, { logger, suppressNativeLog: true });
  engine.setCompat(compat);
  if (engine.getWorkerResources().compat) compat.wasm = await checked(ENGINE.compat, signal);
  else paths.default = await checked(ENGINE.wasm, signal);
  const model = await engine.modelManager.getModelOrDownload({ url: MODEL.url }, { signal, progressCallback: (p) => progress(p.loaded, p.total) });
  const files = model.size === MODEL.bytes ? await model.open() : [];
  if (files.length !== 1 || (await blobSha256(files[0], signal)) !== MODEL.sha256) {
    await model.remove();
    throw new Error("the downloaded file is not the model this page was built with; it was deleted");
  }
  signal.throwIfAborted();
  await engine.loadModel(model, { n_ctx: 4096, jinja: true });
  return engine;
}

/** One sentence, with the glossary prompt that was measured. */
export async function translate(engine, sentence, from, groups, map, signal) {
  const content = prompt(sentence, from, gloss(sentence, from, groups, map), "terms");
  const reply = await engine.createChatCompletion({
    messages: [{ role: "user", content }],
    temperature: 0,
    top_k: 1,
    seed: 0,
    max_tokens: 1024,
    abortSignal: signal,
  });
  return reply.choices[0].message.content.trim();
}
