# Measurements

| File | What it holds |
|---|---|
| `data.json` | pair counts, duplicates, suspect pairs and leak removal for both datasets |
| `sample50.json` | 50 sampled training pairs, one pass, no second check (line numbers only) |
| `check.json` | the checker on the watched split: planted mistakes caught, reference pairs flagged |
| `check-flags-judged.json` | 50 flagged reference pairs judged in one pass |
| `baselines.json` | three untrained-for-medicine models on 480 watched pairs |
| `instructions.jsonl`, `instructions-score.json` | 30 dosing instructions composed for this project in one pass, and the three models on them |

The final sets (MedEV `test`, MultiMed-ST `corrected.test`) have not been scored.

The rules fixed in advance are in `docs/selection-rule.md`.

Rebuild, with the datasets and models at the revisions in `data.json` and `web/lib/models.js`:

```bash
python scripts/prepare_data.py DATA
python scripts/translate.py opus|envit5|hymt MODELS OUTPUTS DATA/clean/dev-sample.jsonl eval/instructions.jsonl
python scripts/score.py DATA/clean/dev-sample.jsonl OUTPUTS eval/baselines.json
python scripts/measure_check.py DATA/clean/dev.jsonl
```

Drug names: `scripts/build_drugs.py EXPORT`, where EXPORT is the JSON answer of query.wikidata.org to

```sparql
SELECT ?item ?en ?vi (GROUP_CONCAT(DISTINCT ?a; separator="|") AS ?alt) WHERE {
  ?item wdt:P267 ?atc; rdfs:label ?en . FILTER(LANG(?en)="en")
  OPTIONAL { ?item rdfs:label ?vi . FILTER(LANG(?vi)="vi") }
  OPTIONAL { ?item skos:altLabel ?a . FILTER(LANG(?a) IN ("en","vi")) }
} GROUP BY ?item ?en ?vi
```
