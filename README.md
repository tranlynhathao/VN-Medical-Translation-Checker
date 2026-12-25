# VN Medical Translation Checker

Lines up a medical text in English or Vietnamese with its translation and marks where numbers, units, dose frequency, route, negation, medicine or disease names differ. It runs in the browser; the text never leaves the visitor's machine. It does not translate, and it does not replace a professional translator.

**On real sentences its rules catch 20% of the dangerous errors.** Of 600 sentences translated by a machine translation model, readers judged 96 translations harmful; the checker marked 19 of them (8 of 33 en→vi, 11 of 63 vi→en) and also marked 7.9% and 8.5% of the correct ones. The readers were large language models, not people ([how it was judged](eval/real/README.md)). Do not use an unmarked sentence as proof of anything.

**Live demo:** https://tranlynhathao.github.io/VN-Medical-Translation-Checker/

**Why the page does not translate.** Hy-MT3 1.8B was the candidate. A grading program put it within the limit fixed for it, reading real sentences then showed dangerous errors the program had not reported ([lines and examples](eval/gloss/README.md#reading-the-real-sentences)), and on a frozen set it failed the rule written beforehand: 25 en→vi and 52 vi→en translations of 300 were harmful and unmarked, against 3 allowed.

<p align="center"><img src="docs/diagrams/overview.svg" width="830" alt="Everything runs in the browser. The source text, English or Vietnamese, is cut into sentences and compared, sentence by sentence, with the translation the visitor pasted. The checker uses a list of medicine names from Wikidata. Each sentence becomes a capsule whose two halves stay open where the sides differ."></p>

## A glossary in the prompt (measured, not on the page)

Code names, in the translation prompt, how often, which medicine and "units" the sentence says, using the publisher's terminology template ([scripts/gloss.mjs](scripts/gloss.mjs)). The wording was chosen on a development set and graded once on a second safety set of 500 sentences per direction, both written and frozen before translation ([eval/gloss](eval/gloss/README.md)).

| Hy-MT3 1.8B Q4_K_M, second safety set | en→vi wrong / unclear / escapes | vi→en wrong / unclear / escapes | chrF en→vi, vi→en (480 pairs) |
| --- | --- | --- | --- |
| plain request | 12 / 71 / 3 | 44 / 42 / 20 | 57.6, 59.4 |
| with glossary | 9 / 41 / 3 | 6 / 10 / 5 | 57.5, 59.5 |

The limit is 25 wrong and 5 escapes in each direction. "Unclear" hides some real errors ("testicular" turned into "prostate"), and the same author wrote the sentences and the glossary code; the code was committed first. Above all, the program's counts did not show the errors that reading the real sentences showed. The glossary has since been changed (routes and release forms added, no frequency when two rates or two medicines are named); those numbers are for the earlier one. The judgement by reading that followed is in [eval/real](eval/real/README.md). With WebGPU a 20-word sentence took a median 6.9 s en→vi and 4.0 s vi→en against a limit of 4 s, with other work loading the machine.

## The compressed files without a glossary

The first selection, on the first safety set. The page was to download the smallest compressed file of [Hy-MT3 1.8B](https://huggingface.co/tencent/Hy-MT3-1.8B) (Apache-2.0) that met all of: at most 25 wrong and 5 escaped sentences of 500 in each direction; chrF within 2 points of the Q4_K_M file; running in a released build of wllama; a median of at most 4 s for a 20-word sentence with WebGPU. None did.

| File | chrF en→vi | chrF vi→en | Safety en→vi wrong / escapes | Safety vi→en wrong / escapes | Verdict |
| --- | --- | --- | --- | --- | --- |
| Q4_K_M, 1.35 GB | 57.6 [55.6, 59.5] | 59.4 [57.3, 61.5] | 9 / 0 | 30 / 6 | fails the safety limit vi→en |
| IQ3_S, 876 MB | 54.7 [52.9, 56.4] | 56.8 [54.6, 59.0] | 27 / 0 | 34 / 5 | fails safety and chrF |
| 2-bit, 601 MB | | | | | needs its own llama.cpp build |
| 1.25-bit, 462 MB | | | | | needs its own llama.cpp build |

The main error of the Q4_K_M file is serious: 13 times it turned "every other day" or "once every two days" into once or twice a day. Commits, checksums and every kind of error are in [eval/hy-mt3](eval/hy-mt3/README.md). The grader has a fault with curly apostrophes, found after grading; repaired, the Q4_K_M file would have 26 wrong vi→en and still fail. The grader now reads them; the numbers above were measured with the grader as it was before and are not regraded.

In headless Chromium on an M1 laptop with 16 GB and no other heavy work, the Q4_K_M file in wllama 4.1.0 met the other three conditions: it loaded in 9 s from the local disk, a 20-word sentence took a median 2.7 s en→vi and 1.7 s vi→en with WebGPU (9.2 and 5.3 s on the CPU), and 100 sentences in a row ran without an error. 97 of them came out exactly as llama.cpp's server writes them with WebGPU, 68 on the CPU. The download time over a network is not measured.

## Results

All numbers below are from the development split. The two final sets have not been scored.

480 sentence pairs (60 blocks of 8) from the MedEV validation set, both directions. chrF with 95% intervals from a bootstrap over blocks. "Flagged" is the number of sentences where the checker found a difference.

| Model | chrF en→vi | Flagged | chrF vi→en | Flagged |
| --- | --- | --- | --- | --- |
| OPUS-MT, int8 (was on an earlier version of the page) | 41.0 [39.5, 42.5] | 126 | 40.5 [38.8, 42.1] | 121 |
| OPUS-MT, full precision | 43.7 [42.2, 45.1] | 78 | 40.6 [39.0, 42.3] | 117 |
| envit5, no extra training | 60.1 [57.8, 62.2] | 40 | 61.4 [58.9, 63.9] | 37 |
| envit5, int8 export run in Chromium | 59.5 [57.3, 61.5] | 42 | 60.8 [58.3, 63.2] | 37 |
| Hy-MT3 1.8B, Q4_K_M in llama.cpp | 57.6 [55.6, 59.5] | 27 | 59.4 [57.3, 61.5] | 24 |

- **envit5 is the baseline, not a candidate for the page.** It scores 2.5 points en→vi (95% interval 1.1 to 3.9) and 1.9 points vi→en (0.9 to 3.0) above Hy-MT3, but its card says only `openrail` with no licence file and its training data includes research-only sources, so fine-tuned weights of it could not be published.
- **The reference translations are flagged too:** 81 of 480. A count below that does not mean a model is safer than the published translation.

On 30 dosing instructions composed for this project (one pass, no second check), chrF en→vi and vi→en: OPUS-MT int8 49.7 and 47.7, envit5 62.4 and 74.6 (int8 export 66.2 and 76.5), Hy-MT3 67.5 and 72.0. The set is too small to rank envit5 and Hy-MT3.

### The checker

Measured on 8,887 validation pairs. Errors were planted by a separate program that edits the reference translation. Real model errors are harder than these mechanical edits, so read the catch rates as optimistic.

| Planted error | Caught en→vi | Caught vi→en |
| --- | --- | --- |
| Number | 99.3% [99.0, 99.7] | 99.1% [98.7, 99.5] |
| Unit | 90.3% [87.9, 92.4] | 92.6% [90.5, 94.4] |
| Dose frequency | 100% (69 cases) | 98% (55 cases) |
| Negation | 81.7% [80.2, 83.2] | 82.4% [81.2, 83.7] |
| Medicine name | 100% (147 cases) | 100% (145 cases) |
| Route (under the skin, into a vein, by mouth) | 93% (85 cases) | 91% (132 cases) |
| Release form | 50% (6 cases) | 0% (1 cases) |
| Letters of another script | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| Opposite word (hyper/hypo, left/right, mild/severe, total/maximum) | 55.5% [50.9, 59.9] | 57.2% [53.4, 60.9] |
| Per minute or per hour | no case | 0% (1 cases) |
| Disease name | 23.3% [18.1, 28.9] | 19.9% [14.4, 25.7] |

The checks from "Route" down were added after the reading of the second safety set, by the same author as the planting program, so their catch rates say little beyond "the pattern matches". Release form has almost no cases on this split, and no planted per-minute error could be made.

The checker flags 19.1% [18.0, 20.2] of the unedited reference pairs, against 16.1% before these checks. The disease-name check is the noisiest: it flags 2.8% of the pairs, and the sampled flags were nearly all two ways of saying the same illness. It catches about one planted disease swap in five. In 50 flags of an earlier version (15.7%), judged in one pass with no second check, 27 were real differences between the two published sides and 23 were false alarms. Flags from checks added since have not been judged that way.

### Safety set

500 sentences per direction about dose, frequency, route and contraindication, frozen before any model translated them ([eval/safety](eval/safety/README.md)). A program grades each translation against known answers; no person or clinician has checked them. "Escapes" are wrong translations that the page's checker does not mark.

| Model | en→vi wrong / unclear / escapes | vi→en wrong / unclear / escapes |
| --- | --- | --- |
| OPUS-MT, int8 (earlier version of the page) | 244 / 69 / 0 | 232 / 154 / 15 |
| envit5, full | 11 / 30 / 0 | 16 / 62 / 4 |
| envit5, int8 in the browser | 15 / 35 / 0 | 17 / 66 / 4 |
| Hy-MT3 1.8B, Q4_K_M | 9 / 49 / 0 | 30 / 21 / 6 |
| Hy-MT3 1.8B, IQ3_S | 27 / 59 / 0 | 34 / 54 / 5 |

OPUS-MT int8 is wrong on about half of these sentences, most often by losing or garbling the medicine name. The grader was corrected once after reading the first results; [the note](eval/safety/README.md) gives the numbers before and after.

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

- **An unmarked sentence can be completely wrong.** The checker reads numbers, units, frequency, route, release form, negation words, a few pairs of opposites, medicine and disease names. It does not understand meaning.
- The samples' translations were made by Hy-MT3 1.8B, except the one with planted mistakes. The samples were composed in one pass and have not been checked by real users or anyone in medicine.
- The error finder now in preparation will learn from Vietnamese sentences of the same guideline files that 263 of the 300 Vietnamese sentences of [eval/real](eval/real/README.md) come from (the sentences themselves are not shared). Its score on the other 37 will be reported apart.
- The final sets are MedEV test and the human-corrected MultiMed-ST test. Neither has been opened.
- COMET was not computed: its model did not fit the disk budget.

## Run

```bash
node web/test/server.mjs 8000      # the page at http://127.0.0.1:8000
uv sync && uv run pytest -q        # data split, grader and training code
npm install --no-save --no-package-lock playwright@1.66.1 && npx playwright install chromium
node --test web/test/*.test.mjs              # checker and page
```

The measurements are rebuilt as described in [eval](eval/README.md). The training code (`src/medmt/train.py`, for sequence-to-sequence models such as envit5) has been tried on a CPU with a tiny model and has not been run on a GPU.

## Sources and licences

Code: Apache-2.0. Data and models keep their own licences.

| Item | Version | Licence |
| --- | --- | --- |
| [envit5-translation](https://huggingface.co/VietAI/envit5-translation) | `840bc881` | OpenRAIL |
| [Hy-MT3 1.8B GGUF](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF) (samples, measurements) | `02969629` | Apache-2.0 |
| [Hy-MT3 1.8B i1 GGUF](https://huggingface.co/mradermacher/Hy-MT3-1.8B-i1-GGUF) (measured only) | `cd6e3cb9` | Apache-2.0 tag |
| [wllama](https://github.com/ngxson/wllama) (measurements only) | 4.1.0 | MIT |
| [openFDA](https://open.fda.gov) drug labels (second safety set) | 2026-12-24 | public domain |
| [MedEV](https://huggingface.co/datasets/nhuvo/MedEV) | `5df8bce9` | for research; its msd.com part not for public or commercial use. No MedEV text is in this repository |
| [MultiMed-ST](https://huggingface.co/datasets/leduckhai/MultiMed-ST) | `d8c3b300` | MIT |
| [MTet](https://huggingface.co/datasets/phongmt184172/mtet) (only counted against held-out text) | `7a08e0cc` | CC BY-NC-SA 4.0 or CC BY 4.0, the two sources differ. No MTet text is in this repository |
| [MedlinePlus](https://medlineplus.gov) summaries (safety set) | 2026-12-24 file | public domain |
| Ministry of Health of Vietnam guidelines (safety set) | | administrative documents, outside copyright |
| Medicine names, from [Wikidata](https://www.wikidata.org) | 2026-12-24 | CC0 |
| Rounded M+ 1c font | Google Fonts, 2026-12-25 | OFL |
| Be Vietnam Pro, Source Serif 4 | 5.2.8, 5.2.9 | OFL |
| Diagram icons, [Lucide](https://lucide.dev) | 0.460.0 | ISC |
