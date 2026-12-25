// Hy-MT3 1.8B in the browser through wllama. Nothing here is fetched until the visitor asks to translate.

import { gloss, prompt } from "./gloss.js";

export const MODEL = {
  url: "https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/02969629feae5b30a9c084179517a5de188f8862/Hy-MT3-1.8B-Q4_K_M.gguf",
  bytes: 1348432160,
};
const CDN = "https://cdn.jsdelivr.net/npm/@wllama";

/** Download (or take from the browser's cache) and load the model. `progress` gets bytes loaded and bytes in all. */
export async function load(signal, progress) {
  const { Wllama } = await import(`${CDN}/wllama@4.1.0/esm/index.js`);
  const logger = { debug() {}, log() {}, warn() {}, error: (...a) => console.error(...a) };
  const engine = new Wllama({ default: `${CDN}/wllama@4.1.0/esm/wasm/wllama.wasm` }, { logger, suppressNativeLog: true });
  engine.setCompat({ wasm: `${CDN}/wllama-compat@4.1.0/wasm/wllama.wasm` });
  const model = await engine.modelManager.getModelOrDownload({ url: MODEL.url }, { signal, progressCallback: (p) => progress(p.loaded, p.total) });
  if (model.size !== MODEL.bytes) {
    await model.remove();
    throw new Error(`the file has ${model.size} bytes, not ${MODEL.bytes}; it was deleted`);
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
