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
| OPUS-MT, full precision | 43.7 [42.2, 45.1] | 78 | 40.6 [39.0, 42.3] | 117 |
| envit5, no extra training | 60.1 [57.8, 62.2] | 40 | 61.4 [58.9, 63.9] | 37 |
| envit5, int8 export run in Chromium | 59.5 [57.3, 61.5] | 42 | 60.8 [58.3, 63.2] | 37 |
| Hy-MT3 1.8B, larger, not on the page | 57.6 [55.6, 59.5] | 27 | 59.4 [57.3, 61.5] | 24 |

- **envit5 is the model to fine-tune.** The [rule](docs/selection-rule.md) was fixed before any model was measured: highest mean chrF among models with a redistributable licence and an int8 file of at most 400 MB.
- **envit5 scores above the larger Hy-MT3** by 2.5 points en→vi (95% interval 1.1 to 3.9) and 1.9 points vi→en (0.9 to 3.0). Hy-MT3 has fewer flagged sentences.
- **The reference translations are flagged too:** 81 of 480. A count below that does not mean a model is safer than the published translation.

On 30 dosing instructions composed for this project (one pass, no second check), chrF en→vi and vi→en: page model 49.7 and 47.7, envit5 62.4 and 74.6 (int8 export 66.2 and 76.5), Hy-MT3 67.5 and 72.0. The set is too small to rank envit5 and Hy-MT3.

### The checker

Measured on 8,887 validation pairs. Errors were planted by a separate program that edits the reference translation. Real model errors are harder than these mechanical edits, so read the catch rates as optimistic.

| Planted error | Caught en→vi | Caught vi→en |
| --- | --- | --- |
| Number | 99.3% [99.0, 99.7] | 99.1% [98.7, 99.5] |
| Unit | 90.3% [88.0, 92.4] | 92.6% [90.5, 94.4] |
| Dose frequency | 95.7% [90.5, 100] | 92.7% [84.6, 98.4] |
| Negation | 81.7% [80.2, 83.2] | 82.4% [81.0, 83.6] |
| Medicine name | 100% (147 cases) | 100% (145 cases) |

It flags 16.1% [15.2, 17.1] of the unedited reference pairs. In 50 flags of an earlier version (15.7%), judged in one pass with no second check, 27 were real differences between the two published sides and 23 were false alarms. The flags added since (dose form units, a dose moved between two medicines, one of two negations lost) have not been judged.

### Safety set

500 sentences per direction about dose, frequency, route and contraindication, frozen before any model translated them ([eval/safety](eval/safety/README.md)). A program grades each translation against known answers; no person or clinician has checked them. "Escapes" are wrong translations that the page's checker does not mark.

| Model | en→vi wrong / unclear / escapes | vi→en wrong / unclear / escapes |
| --- | --- | --- |
| OPUS-MT on the page (int8) | 244 / 69 / 0 | 232 / 154 / 15 |
| envit5, full | 11 / 30 / 0 | 16 / 62 / 4 |
| envit5, int8 in the browser | 15 / 35 / 0 | 17 / 66 / 4 |

The page model is wrong on about half of these sentences, most often by losing or garbling the medicine name. The grader was corrected once after reading the first results; [the note](eval/safety/README.md) gives the numbers before and after.

### Data

| Source | Pairs (train, validation, test) | Duplicates (train) | Suspect pairs (train) |
| --- | --- | --- | --- |
| [MedEV](https://huggingface.co/datasets/nhuvo/MedEV) | 340,897, 8,939, 8,960 | 949 (0.28%) | 2,497 (0.73%) |
| [MultiMed-ST](https://huggingface.co/datasets/leduckhai/MultiMed-ST), English side | 25,512, 2,816, 4,751 | 17 (0.07%) | 80 (0.31%) |

"Suspect" means a rule fired (length mismatch, same text on both sides, no number in common, or a Vietnamese side that is not Vietnamese). It is not a judged misalignment rate. In 50 sampled MedEV training pairs, judged in one pass with no second check: 41 had the same meaning, 5 added or dropped content on one side, 2 were fragments and 2 had a wrong medical term.

MedEV has no document identifiers. Training lines that repeat validation or test text were removed together with 5 lines on each side. Lines of the same article can still sit on both sides without repeating: at least 18 of 200 random validation blocks had a training block from their article. Training blocks similar to a held-out block are now removed too ([measurement](eval/same-article.json)), after which at most 3 of 200 did: 258,067 training pairs remain.

### envit5 in the browser, and its training data

The int8 export of envit5 as published (`scripts/export_onnx.py`) is about 319 MB with its tokenizer. In headless Chromium on a laptop, one thread, a 20-word sentence took a median 1.4 s en→vi (longest 2.6 s) and 0.9 s vi→en, with about 2.5 GB peak memory. Its tokenizer gave the same ids as the Python one on 1,000 of 1,000 sentences. Against the full model on the 480 pairs it loses 0.6 chrF in each direction (95% interval about 1.5 lower to 0.4 higher). It has not been tried on a phone.

envit5 was trained on MTet and PhoMT. 2.1% of the 480 development pairs, 3.9% of the validation set and 5.1% of MedEV test appear in MTet, as a whole sentence or half of its 8-word runs; PhoMT was not checked. On the 470 pairs not found in MTet its chrF is 60.1 and 61.6. MultiMed-ST is not used for training: in its own split, 114 of 116 test videos also appear in training.

## Limits

- **Do not take medicine by these translations.** The page model has translated "4 tablets" as "4 bảng" (4 tables).
- The checker reads numbers, units, frequency, negation words and medicine names. It does not understand meaning. An unmarked sentence can be completely wrong.
- The browser version of the page model scores lower en→vi than the full model (41.0 and 43.7).
- The final sets are MedEV test and the human-corrected MultiMed-ST test. They stay closed until the fine-tuned model exists.
- COMET was not computed: its model did not fit the disk budget.
- Overlap between envit5's PhoMT training data and MedEV has not been checked.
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

It writes `last/` and `best/` as whole folders, resumes only with the same settings and data files, and leaves out pairs longer than 512 tokens. It has been tried on a CPU with a tiny model, including a killed and resumed run. It has not been run on a GPU. The thresholds that decide what happens to a trained model are in `scripts/decide.py`.

## Sources and licences

Code: Apache-2.0. Data and models keep their own licences.

| Item | Version | Licence |
| --- | --- | --- |
| [OPUS-MT en-vi](https://huggingface.co/Xenova/opus-mt-en-vi), [vi-en](https://huggingface.co/Xenova/opus-mt-vi-en) (ONNX, on the page) | `30bcd461`, `541dfd72` | Apache-2.0 |
| [envit5-translation](https://huggingface.co/VietAI/envit5-translation) | `840bc881` | OpenRAIL |
| [Hy-MT3 1.8B GGUF](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF) | `02969629` | Apache-2.0 |
| [MedEV](https://huggingface.co/datasets/nhuvo/MedEV) | `5df8bce9` | for research; its msd.com part not for public or commercial use. No MedEV text is in this repository |
| [MultiMed-ST](https://huggingface.co/datasets/leduckhai/MultiMed-ST) | `d8c3b300` | MIT |
| [MTet](https://huggingface.co/datasets/phongmt184172/mtet) (only counted against held-out text) | `7a08e0cc` | CC BY-NC-SA 4.0 or CC BY 4.0, the two sources differ. No MTet text is in this repository |
| [MedlinePlus](https://medlineplus.gov) summaries (safety set) | 2026-12-24 file | public domain |
| Ministry of Health of Vietnam guidelines (safety set) | | administrative documents, outside copyright |
| Medicine names, from [Wikidata](https://www.wikidata.org) | 2026-12-24 | CC0 |
| [Transformers.js](https://github.com/huggingface/transformers.js) | 4.3.2 | Apache-2.0 |
| Be Vietnam Pro, Source Serif 4 | 5.2.8, 5.2.9 | OFL |
| Diagram icons, [Lucide](https://lucide.dev) | 0.460.0 | ISC |
