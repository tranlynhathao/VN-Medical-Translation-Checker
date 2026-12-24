# Compressed files of Hy-MT3 1.8B

Which file could the page download? The rule was written before any of them was measured. The page takes the smallest file that meets all four:

1. Safety set: at most 25 wrong and at most 5 escapes, in each direction.
2. chrF on the 480 watched pairs no more than 2 points below the Q4_K_M file, in either direction.
3. Runs with a released build of wllama, 100 sentences in a row without an error.
4. A 20-word sentence: median at most 4 s with WebGPU on the measuring machine.

If none does, the page only compares a translation the visitor pastes.

## Files

Read on 2026-12-25. The download cap was one file from the third repository, between 700 and 900 MB.

| File | Repository and commit | Licence on the card | Size (bytes) | SHA-256 | Kept |
| --- | --- | --- | --- | --- | --- |
| `Hy-MT3-1.8B-Q4_K_M.gguf` | [tencent/Hy-MT3-1.8B-GGUF](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF) `02969629` (publisher) | Apache-2.0, with `LICENSE.txt` | 1,348,432,160 | `bae6e591103654ff43ef0de7d1492f6e6df1f955505f6bb2cc52e86fc399a942` | measured |
| `Hy-MT3-1.8B.i1-IQ3_S.gguf` | [mradermacher/Hy-MT3-1.8B-i1-GGUF](https://huggingface.co/mradermacher/Hy-MT3-1.8B-i1-GGUF) `cd6e3cb9` (third party, base model tencent) | Apache-2.0 tag, no licence file | 876,312,384 | `7fc54375f6f9a68361f19eb7dbc26acb466176f7a5ea7df88c222f178d040f8f` | measured |
| `Hy-MT3-1.8B-2bit.gguf` | [AngelSlim/Hy-MT3-1.8B-2bit-GGUF](https://huggingface.co/AngelSlim/Hy-MT3-1.8B-2bit-GGUF) `b00d5c27` | Apache-2.0 tag, no licence file | 601 MB | `e31af55485fc56411d18b6616388579bc3dc6f7b88be3c0f68d1ca6fbdf24c88` (as listed, not downloaded) | dropped: needs its own llama.cpp build ([PR 19357](https://github.com/ggml-org/llama.cpp/pull/19357), not merged; tensor type 45) |
| `Hy-MT3-1.8B-1.25bit.gguf` | [AngelSlim/Hy-MT3-1.8B-1.25bit-GGUF](https://huggingface.co/AngelSlim/Hy-MT3-1.8B-1.25bit-GGUF) `469fb4f8` | Apache-2.0 tag, no licence file | 462 MB | `ee49647762285b7febad4cfa91b00ad0dcce08de7adc4e4645acb2740cf326cf` (as listed, not downloaded) | dropped: needs its own llama.cpp build ([PR 22836](https://github.com/ggml-org/llama.cpp/pull/22836), not merged; tensor type 44) |

The IQ3_S file names the wrong end token (id 3, `$`, where the publisher's file has 120020), so as published it never stops writing. It was measured with that one metadata field overridden at load time.

## In the browser

Headless Chromium 161 on an M1 laptop with 16 GB, wllama 4.1.0 (`scripts/bench_wllama.mjs`), the file served from the same machine. 20 sentences of 20 words per direction for speed; 100 development sentences in a row for errors and for the comparison with llama.cpp's server (llama.cpp build 11429).

| Q4_K_M | Load | Median s per sentence en→vi / vi→en (longest) | Peak resident memory | Errors in 100 | Same text as the server |
| --- | --- | --- | --- | --- | --- |
| WebGPU | 8.6 s | 2.7 (3.8) / 1.7 (4.2) | 1,022 MB | 0 | 97 |
| CPU, one thread | 9.5 s | 9.2 (17.1) / 5.3 (8.5) | 2,208 MB | 0 | 68 |

The memory figure sums the resident size of the browser's processes; memory held by the graphics driver may be missing from the WebGPU row. In a throw-away browser profile (as in private windows) the file could not be stored: no space.

The IQ3_S file loads and translates, then goes on writing: its end token is wrong. wllama 4.1.0 cannot override it (the load aborts with `KV overrides not terminated with empty key`), so its speed in the browser was not measured. It had already failed conditions 1 and 2.

## Errors of the Q4_K_M file on the safety set

No file passed, so these are the errors of the closest one, read one by one in a single pass with no second check: 9 wrong en→vi and 30 wrong vi→en as graded.

| Kind | Count | Escapes | A rule on the page | Fine-tuning |
| --- | --- | --- | --- | --- |
| "Every other day" or "once every two days" turned into once or twice a day (vi→en) | 13 | 1 | can flag it (it already flags 12), cannot repair the translation | needed |
| "đơn vị" (units) cut to "đơn" (en→vi) | 8 | 0 | flagged; replacing "đơn" after a number is possible, not tried | would remove the need |
| Gliclazide turned into glipizide, another medicine | 3 | 0 | flagged | needed |
| Medicine name misspelt or partly in Cyrillic | 4 | 1 | the name list can flag more spellings | needed |
| "3000 mg h" turned into "3000 mg/kg" | 1 | 0 | flagged | helps |
| "4 sprays daily, 4 times" for four sprays four times a day: ambiguous, arguably acceptable | 4 | 0 | | |
| "puffs" rendered "lần hít", and one long guideline sentence in which no error was seen: arguably acceptable | 2 | 0 | | |
| Correct translations counted wrong because of the curly apostrophe | 4 | 4 | | |

`dev-score.json` and `instructions-score.json` hold the scores; `../safety-score.json` holds the safety grades.
