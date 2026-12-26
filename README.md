# VN Medical Translation Checker

Paste a medical text in English or Vietnamese together with its translation. The page lines the two up sentence by sentence and marks where numbers, units, dose frequency, route, release form, negation, medicine or disease names differ. It runs in the browser and the text never leaves the machine. It does not translate, and it does not replace a professional translator.

**Live page:** https://tranlynhathao.github.io/VN-Medical-Translation-Checker/

<p align="center"><img src="docs/screens/checker.png" width="830" alt="The page: two boxes for the text and its translation, then one capsule per sentence, held open where a dose, a negation or a medicine name differs."></p>

## What it catches

**About one dangerous error in five.** A machine translation model translated 600 real sentences from drug labels, patient information and treatment guidelines. Large language models, not people, judged each translation.

| | en→vi | vi→en | Together |
| --- | --- | --- | --- |
| Harmful translations the page marked | 8 of 33 | 11 of 63 | 19 of 96 |
| Correct translations it marked (false alarms) | 17 of 216 | 15 of 176 | 32 of 392 |

These are the figures of the rules as they stand, measured after the set had been opened: four gaps found with sentences written for the purpose were closed after the judging, and the totals did not change.

The set, the rule fixed beforehand, the verdicts and the intervals are in [eval/real](eval/real/README.md). An unmarked sentence can be completely wrong: the page does not read meaning. Where it cannot check at all (too short, the wrong language, nothing to compare) it says so.

<p align="center"><img src="docs/diagrams/overview.svg" width="830" alt="Everything runs in the browser. The source text, English or Vietnamese, is cut into sentences and compared with the pasted translation by the checker, which uses medicine and disease names from Wikidata. Each sentence becomes a capsule, open where the sides differ and dashed if it could not be checked."></p>

## Tried, and left off the page

Each of these was measured against a limit and did not meet it.

| What | Result | Why it is not on the page |
| --- | --- | --- |
| OPUS-MT translating in the browser (8-bit; an earlier version of the page) | wrong on 244 of 500 en→vi and 232 of 500 vi→en sentences about dose and warnings | it often lost or garbled the medicine name ([safety set](eval/safety/README.md)) |
| Hy-MT3 1.8B translating in the browser, also with a glossary in the prompt | 25 en→vi and 52 vi→en of 300 real translations were harmful and unmarked, against 3 allowed | nothing could tell which of its sentences to distrust ([eval/real](eval/real/README.md), [eval/gloss](eval/gloss/README.md)) |
| A trained error finder reading each sentence pair after the rules | marked 58 of 96 harmful translations, and 73 of 392 correct ones | it had to mark at least 60% and at most 15% in each direction; it missed the first vi→en and the second both ways ([table](eval/real/README.md#the-error-finder)) |

The error finder was judged once. Its training labels come from a language model, as do the verdicts, and its thresholds are not moved after the fact. Earlier development measurements are in [eval/results.md](eval/results.md).

## Errors planted on purpose

Measured on 8,887 validation pairs. Errors were planted by a separate program that edits the reference translation. Real model errors are harder than these mechanical edits, so read the catch rates as optimistic.

| Planted error | Caught en→vi | Caught vi→en |
| --- | --- | --- |
| Number | 98.7% [98.2, 99.1] | 98.5% [98.0, 99.0] |
| Unit | 90.3% [87.9, 92.4] | 92.6% [90.5, 94.4] |
| Dose frequency | 100% (69 cases) | 98% (55 cases) |
| Negation | 81.7% [80.2, 83.2] | 82.4% [81.2, 83.7] |
| Medicine name | 100% (147 cases) | 100% (145 cases) |
| Route (under the skin, into a vein, by mouth) | 93% (85 cases) | 91% (132 cases) |
| Release form | 50% (6 cases) | 0% (1 cases) |
| Letters of another script | 100.0% [100.0, 100.0] | 100.0% [100.0, 100.0] |
| Opposite word (hyper/hypo, left/right, mild/severe, total/maximum) | 55.7% [51.3, 60.1] | 58.5% [54.8, 62.1] |
| Per minute or per hour | no case | 0% (1 cases) |
| Disease name | 23.3% [18.1, 28.9] | 19.9% [14.4, 25.7] |

A number that belongs to a changed "how often" is reported once, as the frequency, so fewer planted numbers are reported as numbers than before; as many pairs are flagged.

The checks from "Route" down were added after the reading of the second safety set, by the same author as the planting program, so their catch rates say little beyond "the pattern matches". Release form has almost no cases on this split, and no planted per-minute error could be made.

The checker flags 19.1% [18.0, 20.2] of the unedited reference pairs in either direction, against 16.1% before these checks. The disease-name check is the noisiest: it flags 2.8% of the pairs, and the sampled flags were nearly all two ways of saying the same illness. It catches about one planted disease swap in five. In 50 flags of an earlier version (15.7%), judged in one pass with no second check, 27 were real differences between the two published sides and 23 were false alarms. Flags from checks added since have not been judged that way.

## Run it again

```bash
node web/test/server.mjs 8000      # the page at http://127.0.0.1:8000
uv sync && uv run pytest -q        # data split, grader and training code
npm install --no-save --no-package-lock playwright@1.66.1 && npx playwright install chromium
node --test web/test/*.test.mjs              # checker and page
```

The measurements are rebuilt as described in [eval](eval/README.md), with the model files and their digests in `scripts/errfind_pins.json`. The verdicts on the 600 sentences are published; the error finder's weights are not.

## Limits

- **An unmarked sentence can be completely wrong.** The checker reads numbers, units, frequency, route, release form, negation words, a few pairs of opposites, medicine and disease names. It does not understand meaning.
- When the two sides split into different numbers of sentences they are compared as one block, which misses more.
- The samples' translations were made by Hy-MT3 1.8B, except the one with planted mistakes. The samples were composed in one pass and have not been checked by real users or anyone in medicine.
- No person or clinician has judged any translation here.

## Sources and licences

Code: Apache-2.0. Data and models keep their own licences.

| Item | Version | Licence |
| --- | --- | --- |
| [envit5-translation](https://huggingface.co/VietAI/envit5-translation) | `840bc881` | OpenRAIL |
| [Hy-MT3 1.8B GGUF](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF) (samples, measurements) | `02969629` | Apache-2.0 |
| [Hy-MT3 1.8B i1 GGUF](https://huggingface.co/mradermacher/Hy-MT3-1.8B-i1-GGUF) (measured only) | `cd6e3cb9` | Apache-2.0 tag |
| [wllama](https://github.com/ngxson/wllama) (measurements only) | 4.1.0 | MIT |
| [mmBERT-small](https://huggingface.co/jhu-clsp/mmBERT-small) (error finder, not on the page) | `abc32620` | MIT |
| [OPUS-MT en-vi, vi-en](https://huggingface.co/Helsinki-NLP/opus-mt-en-vi) (measured, training pairs) | `989c9fb9`, `c8d2853e` | Apache-2.0 |
| [Qwen3.5 4B GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) (training pairs) | `e87f1764` | Apache-2.0 |
| [Qwen4-35B-A3B GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) (training labels) | `3260a77d` | Apache-2.0 |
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
