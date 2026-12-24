# VN Medical Translation

Translates medical text between English and Vietnamese in the browser, then lines up both sides and marks where numbers, units, dose frequency, negation or medicine names differ. The text never leaves the visitor's machine. It does not replace a professional translator.

**Live demo:** https://tranlynhathao.github.io/VN-Medical-Translation/

**Provisional.** The page runs a small general translation model that has had no medical training. It makes many serious mistakes. Fine-tuning is written and trial-run but not done.

<p align="center"><img src="docs/diagrams/overview.svg" width="830" alt="Everything runs in the browser. The source text, English or Vietnamese, is cut into sentences. An OPUS-MT model in a worker translates each sentence, or the visitor pastes their own translation and skips the model. A checker compares each source sentence with its translation, using a list of medicine names from Wikidata. The result is a sheet with both sides aligned and the differences underlined."></p>

## Results

All numbers below are from the development split. The two final sets have not been scored.

480 sentence pairs (60 blocks of 8) from the MedEV validation set, both directions. chrF with 95% intervals from a bootstrap over blocks. "Flagged" is the number of sentences where the checker found a difference.

| Model | chrF en→vi | Flagged | chrF vi→en | Flagged |
| --- | --- | --- | --- | --- |
| OPUS-MT as run on the page (int8) | 41.0 [39.5, 42.5] | 126 | 40.5 [38.8, 42.1] | 121 |
| OPUS-MT, full precision | 43.7 [42.2, 45.1] | 76 | 40.6 [39.0, 42.3] | 114 |
| envit5, no extra training | 60.1 [57.8, 62.2] | 38 | 61.4 [58.9, 63.9] | 34 |
| Hy-MT3 1.8B, larger, not on the page | 57.6 [55.6, 59.5] | 25 | 59.4 [57.3, 61.5] | 21 |

- **envit5 is the model to fine-tune.** The [rule](docs/selection-rule.md) was fixed before any model was measured: highest mean chrF among models with a redistributable licence and an int8 file of at most 400 MB. The size of envit5 in int8 is estimated, not yet built.
- **envit5 scores above the larger Hy-MT3** by 2.5 points en→vi (95% interval 1.1 to 3.9) and 1.9 points vi→en (0.9 to 3.0). Hy-MT3 has fewer flagged sentences.
- **The reference translations are flagged too:** 80 of 480. A count below that does not mean a model is safer than the published translation.

On 30 dosing instructions composed for this project (one pass, no second check), chrF en→vi and vi→en: page model 49.7 and 47.7, envit5 62.4 and 74.6, Hy-MT3 67.5 and 72.0. The set is too small to rank envit5 and Hy-MT3.

### The checker

Measured on 8,887 validation pairs. Errors were planted by a separate program that edits the reference translation. Real model errors are harder than these mechanical edits, so read the catch rates as optimistic.

| Planted error | Caught en→vi | Caught vi→en |
| --- | --- | --- |
| Number | 99.3% [99.0, 99.7] | 99.1% [98.7, 99.5] |
| Unit | 90.0% [87.7, 92.2] | 92.6% [90.5, 94.4] |
| Dose frequency | 95.7% [90.5, 100] | 92.7% [84.6, 98.4] |
| Negation | 80.1% [78.6, 81.6] | 81.7% [80.3, 82.9] |
| Medicine name | 100% (147 cases) | 100% (145 cases) |

It flags 15.7% [14.7, 16.7] of the unedited reference pairs. In 50 of those flags, judged in one pass with no second check, 27 were real differences between the two published sides and 23 were false alarms.

### Data

| Source | Pairs (train, validation, test) | Duplicates (train) | Suspect pairs (train) |
| --- | --- | --- | --- |
| [MedEV](https://huggingface.co/datasets/nhuvo/MedEV) | 340,897, 8,939, 8,960 | 949 (0.28%) | 2,497 (0.73%) |
| [MultiMed-ST](https://huggingface.co/datasets/leduckhai/MultiMed-ST), English side | 25,512, 2,816, 4,751 | 17 (0.07%) | 80 (0.31%) |

"Suspect" means a rule fired (length mismatch, same text on both sides, no number in common, or a Vietnamese side that is not Vietnamese). It is not a judged misalignment rate. In 50 sampled MedEV training pairs, judged in one pass with no second check: 41 had the same meaning, 5 added or dropped content on one side, 2 were fragments and 2 had a wrong medical term.

MedEV has no document identifiers. Training lines that repeat validation or test text were removed together with 5 lines on each side: 306,250 training pairs remain. MultiMed-ST is not used for training: in its own split, 114 of 116 test videos also appear in training.

## Limits

- **Do not take medicine by these translations.** The page model has translated "4 tablets" as "4 bảng" (4 tables), and the checker did not mark it.
- The checker reads numbers, units, frequency, negation words and medicine names. It does not understand meaning. An unmarked sentence can be completely wrong.
- The browser version of the page model scores lower en→vi than the full model (41.0 and 43.7).
- The final sets are MedEV test and the human-corrected MultiMed-ST test. They stay closed until the fine-tuned model exists.
- COMET was not computed: its model did not fit the disk budget.
- Whether envit5's general training data overlaps MedEV has not been checked.
- The samples on the page were composed in one pass and have not been checked by real users or anyone in medicine.

## Run

```bash
node web/test/server.mjs 8000      # the page at http://127.0.0.1:8000
uv sync && uv run pytest -q        # data split and training code
npm install --no-save --no-package-lock playwright@1.66.1 && npx playwright install chromium
node --test web/test/*.test.mjs              # checker and page
```

Fine-tuning, resumable from `run/last/`:

```bash
uv sync --group train
uv run python scripts/prepare_data.py DATA    # DATA holds the datasets, see eval/README.md
uv run python -m medmt.train --model ENVIT5_DIR --data DATA/clean --out run --batch 32
```

It has been run for 6 steps on a CPU, including one resume. It has not been run on a GPU.

## Sources and licences

Code: Apache-2.0. Data and models keep their own licences.

| Item | Version | Licence |
| --- | --- | --- |
| [OPUS-MT en-vi](https://huggingface.co/Xenova/opus-mt-en-vi), [vi-en](https://huggingface.co/Xenova/opus-mt-vi-en) (ONNX, on the page) | `30bcd461`, `541dfd72` | Apache-2.0 |
| [envit5-translation](https://huggingface.co/VietAI/envit5-translation) | `840bc881` | OpenRAIL |
| [Hy-MT3 1.8B GGUF](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF) | `02969629` | Apache-2.0 |
| [MedEV](https://huggingface.co/datasets/nhuvo/MedEV) | `5df8bce9` | for research; its msd.com part not for public or commercial use. No MedEV text is in this repository |
| [MultiMed-ST](https://huggingface.co/datasets/leduckhai/MultiMed-ST) | `d8c3b300` | MIT |
| Medicine names, from [Wikidata](https://www.wikidata.org) | 2026-12-24 | CC0 |
| [Transformers.js](https://github.com/huggingface/transformers.js) | 4.3.2 | Apache-2.0 |
| Be Vietnam Pro, Source Serif 4 | 5.2.8, 5.2.9 | OFL |
| Diagram icons, [Lucide](https://lucide.dev) | 0.460.0 | ISC |
