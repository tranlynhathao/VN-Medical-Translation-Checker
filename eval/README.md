# Measurements

| File | What it holds |
|---|---|
| `data.json` | pair counts, duplicates, suspect pairs and leak removal for both datasets |
| `sample50.json` | 50 sampled training pairs, one pass, no second check (line numbers only) |
| `check.json` | the checker on the watched split: planted mistakes caught, reference pairs flagged |
| `check-flags-judged.json` | 50 flagged reference pairs judged in one pass |
| `baselines.json` | three untrained-for-medicine models on 480 watched pairs |
| `safety/`, `safety-score.json` | a frozen set of 500 sentences per language about doses and warnings, and models graded on it |
| `hy-mt3/` | compressed files of Hy-MT3 1.8B: where they come from, scores, errors |
| `results.md` | development measurements of translators and of the checker, as tables |
| `real/` | 300 real sentences each way, judged by language-model readers: the set, the rule, how to read, the totals |
| `errfind/` | source sentences, frozen before translation, for a second judgement of an error finder; not used yet |
| `gloss/` | the glossary in the prompt: its own frozen sets, rule, scores and browser speed |
| `envit5-int8-speed.json`, `envit5-tokenizer.json` | the int8 export of envit5 in headless Chromium |
| `mtet-overlap.json`, `overlap-score.json` | held-out sentences found in MTet, and scores apart for them |
| `same-article.json` | training blocks from the same article as held-out blocks, before and after removal |
| `instructions.jsonl`, `instructions-score.json` | 30 dosing instructions composed for this project in one pass, and the three models on them |

The glossary experiment:

```bash
python scripts/build_gloss_sets.py MEDLINEPLUS.xml OPENFDA_LABELS.json GUIDELINE.pdf.txt [...]   # refuses: the sets are frozen
python scripts/translate.py hymt MODELS OUTPUTS eval/gloss/safety2.jsonl --gloss terms
python scripts/score_gloss.py test OUTPUTS eval/gloss/safety2-score.json terms
node scripts/bench_pair.mjs PACKAGES MODEL.gguf gpu SPEED.json eval/gloss/browser-gpu.json PROFILE 65244
```

The final sets (MedEV `test`, MultiMed-ST `corrected.test`) have not been scored.

The rules fixed in advance are in `docs/selection-rule.md`.

Rebuild, with the datasets and models at the revisions in `data.json` and `hy-mt3/README.md`:

```bash
python scripts/prepare_data.py DATA
python scripts/translate.py opus|envit5|hymt MODELS OUTPUTS DATA/clean/dev-sample.jsonl eval/instructions.jsonl
python scripts/score.py DATA/clean/dev-sample.jsonl OUTPUTS eval/baselines.json
python scripts/measure_check.py DATA/clean/dev.jsonl
python scripts/export_onnx.py MODELS/envit5-translation OUT --mode int8
node scripts/bench_browser.mjs translate OUT eval/safety/safety.jsonl OUTPUTS/envit5int8.safety
python scripts/overlap_mtet.py DATA/clean eval/mtet-overlap.json
python scripts/translate.py hymt MODELS OUTPUTS eval/safety/safety.jsonl DATA/clean/dev-sample.jsonl eval/instructions.jsonl
python scripts/translate.py hymt MODELS OUTPUTS eval/safety/safety.jsonl DATA/clean/dev-sample.jsonl eval/instructions.jsonl --gguf IQ3_S.gguf --name hymtiq3s --eos 120020
python scripts/score.py DATA/clean/dev-sample.jsonl OUTPUTS eval/hy-mt3/dev-score.json --models envit5int8 envit5 hymt hymtiq3s --base envit5int8
python scripts/score_safety.py OUTPUTS eval/safety-score.json envit5int8 envit5 hymt hymtiq3s page
python scripts/page_numbers.py   # the table on the page, from real/score.json
```

Disease names: `scripts/build_diseases.py EXPORT`, where EXPORT merges (by item) the answers to the query below with `?cls` set in turn to `wdt:P494 []`, `wdt:P4229 []`, `wdt:P493 []`, `wdt:P31 wd:Q12136` and `wdt:P31 wd:Q112193867`:

```sparql
SELECT ?item ?en ?vi (GROUP_CONCAT(DISTINCT ?ea; separator="|") AS ?enAlt) (GROUP_CONCAT(DISTINCT ?va; separator="|") AS ?viAlt) WHERE {
  ?item ?cls ; rdfs:label ?en, ?vi . FILTER(LANG(?en) = "en" && LANG(?vi) = "vi")
  OPTIONAL { ?item skos:altLabel ?ea . FILTER(LANG(?ea) = "en") }
  OPTIONAL { ?item skos:altLabel ?va . FILTER(LANG(?va) = "vi") }
} GROUP BY ?item ?en ?vi
```

Drug names: `scripts/build_drugs.py EXPORT`, where EXPORT is the JSON answer of query.wikidata.org to

```sparql
SELECT ?item ?en ?vi (GROUP_CONCAT(DISTINCT ?a; separator="|") AS ?alt) WHERE {
  ?item wdt:P267 ?atc; rdfs:label ?en . FILTER(LANG(?en)="en")
  OPTIONAL { ?item rdfs:label ?vi . FILTER(LANG(?vi)="vi") }
  OPTIONAL { ?item skos:altLabel ?a . FILTER(LANG(?a) IN ("en","vi")) }
} GROUP BY ?item ?en ?vi
```

The error finder (judged on `real/`, failed, not on the page): `scripts/build_error_sources.py` picks the sentences, `scripts/make_kaggle.py` writes the translation and labelling jobs, `scripts/label_gate.py` scores a labeller against the readers' 200 trial pairs, `scripts/pick_label_sentences.py` draws by seed the sentences to label first, `scripts/label_pairs.py` turns translations into the pairs to label, `scripts/prepare_tagger_data.py` and `scripts/train_tagger.py` build the rows and train. Model files and their digests are in `scripts/errfind_pins.json`. Labeller gate, 2026-12-25: Qwen4-35B-A3B called 23 of the 30 pairs both readers found harmful harmful (bar 75%) and flagged 7 of the 123 they found correct (bar 10%), on 181 agreed pairs; it passes by one pair.
