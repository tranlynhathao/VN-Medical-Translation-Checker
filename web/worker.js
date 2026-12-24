// The translation model, off the main thread. Downloaded on the first translation, then cached.
import { AutoModelForSeq2SeqLM, AutoTokenizer, env, Tensor } from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2";
import { MODELS } from "./lib/models.js";

env.allowLocalModels = false;
const loaded = {};

function load(from) {
  const { id, revision } = MODELS[from];
  const files = {};
  const progress_callback = (p) => {
    if (p.status !== "progress") return;
    files[p.file] = p.loaded;
    postMessage({ type: "progress", bytes: Object.values(files).reduce((a, b) => a + b, 0) });
  };
  loaded[from] ??= Promise.all([
    AutoTokenizer.from_pretrained(id, { revision, progress_callback }),
    AutoModelForSeq2SeqLM.from_pretrained(id, { revision, dtype: "q8", device: "wasm", progress_callback }),
  ]);
  return loaded[from];
}

// The en→vi model wants the target language as its first token. This tokenizer would spell ">>vie<<" out
// as ordinary characters, so the token's number is put in front of the encoded sentence instead.
function encode(tokenizer, text, language) {
  const ids = tokenizer.encode(text);
  if (language !== null) ids.unshift(language);
  const shape = [1, ids.length];
  return {
    input_ids: new Tensor("int64", BigInt64Array.from(ids, BigInt), shape),
    attention_mask: new Tensor("int64", new BigInt64Array(ids.length).fill(1n), shape),
  };
}

onmessage = async ({ data: { id, from, texts } }) => {
  try {
    const [tokenizer, model] = await load(from);
    for (let i = 0; i < texts.length; i++) {
      const output = await model.generate({ ...encode(tokenizer, texts[i], MODELS[from].language), num_beams: 1, max_new_tokens: 256 });
      const [text] = tokenizer.batch_decode(output, { skip_special_tokens: true });
      postMessage({ type: "sentence", id, index: i, text: text.trim() });
    }
    postMessage({ type: "done", id });
  } catch (error) {
    delete loaded[from];
    postMessage({ type: "error", id, message: String(error?.message ?? error) });
  }
};
