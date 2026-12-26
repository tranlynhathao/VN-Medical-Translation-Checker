# Real sentences, read by readers

The grading program counts numbers, units, frequency, negation and drug names, and called dangerous translations right. This set is judged by reading instead. Everything above "Results" was written and committed before any of it was translated.

## The set

- `en-vi.jsonl`, `vi-en.jsonl`: 300 real source sentences each, frozen in `SHA256SUMS`. English from drug labels ([openFDA](https://open.fda.gov), public domain) and [MedlinePlus](https://medlineplus.gov) (public domain); Vietnamese from treatment guidelines of the Ministry of Health of Vietnam. In each direction 200 state a dose, a route, a disease or a prohibition.
- None is in the safety sets or the development set. `dropped.json` lists sentences set aside as damaged in extraction, from the source text alone.
- Built by [scripts/build_real_set.py](../../scripts/build_real_set.py).

## What is translated

Once, with the configuration as committed before this file: Hy-MT3 1.8B Q4_K_M, llama.cpp server, greedy, the `terms` prompt with the glossary of `web/lib/gloss.js` (since moved to `scripts/gloss.mjs`). `to-read.jsonl` holds direction, line, source and translation, and nothing the page's checker says.

## The rule

1. Two readers, working apart, give every translation one verdict: `correct`, `minor` or `harmful` ([READING.md](READING.md)). Where they differ, a third reader decides. No reader sees the page's flags.
2. The model may be offered on the page only if all of these hold, in **each** direction:
   - at most **3 of 300** translations are `harmful` and not flagged by the page's checker;
   - the checker flags at most **15%** of the `correct` ones;
   - a 20-word sentence takes a median of at most **4 s** in the browser ([eval/gloss](../gloss/README.md)).
3. The thresholds are not loosened after the numbers are seen. A harmful sentence with any flag counts as flagged, even if the flag is about something else; the result lists the flags so this can be seen.

The checker's patterns were last changed after the second safety set was read, and before this set was built by the same author. Who reads is stated with the results; no clinician is assumed.

`python scripts/score_real.py OUTPUTS reader-a.jsonl reader-b.jsonl third.jsonl` applies the rule. A reader's file holds one `{"direction": "en-vi", "line": 0, "verdict": "correct"}` per line.

## Results

The rule was applied once, on 2026-12-25. **The model fails it** in both directions, whatever its speed, so the page does not translate.

| 300 sentences each way | en→vi | vi→en | Rule |
| --- | --- | --- | --- |
| correct / minor / harmful | 216 / 51 / 33 | 176 / 61 / 63 | |
| harmful and not flagged by the checker | 25 | 52 | at most 3 |
| correct translations flagged | 7.9% | 8.5% | at most 15% |
| the two readers differed | 26 | 27 | |

The checker flagged 19 of the 96 harmful translations. Totals, with the kinds of the flags, are in [score.json](score.json).

**Rules as they stand (measured after the set was opened).** On 2026-12-26 four gaps in the rules, found with sentences written for the purpose and not from this set, were closed. On the same verdicts the page now marks 8 of 33 (en→vi) and 11 of 63 (vi→en) harmful translations and 17 of 216 and 15 of 176 correct ones: the same totals, 19 of 96 and 32 of 392 ([score-current.json](score-current.json)). The figures above remain the result.

**Who read.** The readers were large language models, not people. Two separate sessions of large language models, Claude Opus 5.6 and Claude Sonnet 5.6, each giving every translation one verdict in its own order; a third, fresh session of Claude Opus 5.6 decided the sentences on which they differed, without seeing what they had said. None had tools, project notes or the checker's flags. None is a person or a clinician, so read the counts as a model's judgement. Before this set, the two readers were tried on 200 earlier sentences: none of 15 known errors was called correct, and they agreed on 181.

**A limit for the error finder.** The error finder below was trained on sentences from the same Ministry of Health guideline files as most Vietnamese sentences here; no sentence is shared. [unseen-documents.json](unseen-documents.json) lists the lines whose documents it did not learn from (176 English, 37 Vietnamese), so that its score on them can be reported apart. It was made from the source sentences and document names only.

**Sentence by sentence.** The verdicts were sealed until the error finder had been judged on this set, and are published now: [real-a.jsonl](real-a.jsonl) and [real-b.jsonl](real-b.jsonl) from the two readers, [real-third.jsonl](real-third.jsonl) for the sentences on which they differed. Their SHA-256, recorded before (`score-real.json` holds totals only and is not copied):

```
e771aa4b08a973a14c76db0590543a05197144e3428fafdf66981619d0e358f8  real-a.jsonl
a758f00c00027718834c36c674a4c89737afc463459100d7ee31f9b0f36f9827  real-b.jsonl
319444baa29ee852b2bfb6b4b99a94cc4bdaee8cd3514d27f36a01d4e130b299  real-third.jsonl
1f545f289a3af2423118828192e2f0ebdd1e5781475af7c24fec33a029cf7083  score-real.json
```

## The error finder

An error finder was trained to mark harmful translations that the page's rules miss, and was judged on these 600 sentences once, on 2026-12-26. **It fails the rule written beforehand**, so it is not on the page.

The rule, for each direction, with a sentence marked when either the rules or the model mark it: at least 60% of the `harmful` translations marked and at most 15% of the `correct` ones. The model, its two thresholds and [the program](../../scripts/score_finder.py) were fixed, with their SHA-256, before the verdicts were opened.

| Translations judged | Marked by | en→vi | vi→en |
| --- | --- | --- | --- |
| harmful | rules | 8/33, 24.2% [12.8, 41.0] | 11/63, 17.5% [10.0, 28.6] |
| harmful | rules and model | 22/33, 66.7% [49.6, 80.2] | 36/63, 57.1% [44.9, 68.6] |
| minor | rules | 7/51, 13.7% [6.8, 25.7] | 2/61, 3.3% [0.9, 11.2] |
| minor | rules and model | 15/51, 29.4% [18.7, 43.0] | 18/61, 29.5% [19.6, 41.9] |
| correct (false alarms) | rules | 17/216, 7.9% [5.0, 12.2] | 15/176, 8.5% [5.2, 13.6] |
| correct (false alarms) | rules and model | 37/216, 17.1% [12.7, 22.7] | 36/176, 20.5% [15.2, 27.0] |

Counts, shares and 95% Wilson intervals; totals in [score-finder.json](score-finder.json). It caught 58 of 96 harmful translations against 19 for the rules alone, and marked 73 of 392 correct ones against 32. Catching falls short of 60% vi→en, and false alarms exceed 15% in both directions.

**Sentences from documents not learned from**, reported apart ([unseen-documents.json](unseen-documents.json)):

| Translations judged | Marked by | en→vi | vi→en |
| --- | --- | --- | --- |
| harmful | rules | 3/9, 33.3% [12.1, 64.6] | 4/10, 40.0% [16.8, 68.7] |
| harmful | rules and model | 4/9, 44.4% [18.9, 73.3] | 5/10, 50.0% [23.7, 76.3] |
| minor | rules | 6/22, 27.3% [13.2, 48.1] | 0/5, 0.0% [0.0, 43.5] |
| minor | rules and model | 7/22, 31.8% [16.4, 52.7] | 1/5, 20.0% [3.6, 62.5] |
| correct (false alarms) | rules | 9/145, 6.2% [3.3, 11.4] | 1/22, 4.5% [0.8, 21.8] |
| correct (false alarms) | rules and model | 16/145, 11.0% [6.9, 17.2] | 9/22, 40.9% [23.3, 61.3] |

These groups are small (9 and 10 harmful translations), so the intervals are wide.

**What it is.** [mmBERT-small](https://huggingface.co/jhu-clsp/mmBERT-small) reading the source and the translation together, trained on 3,000 pairs translated by four machine translation models (Hy-MT3 1.8B in two compressions, OPUS-MT, Qwen3.5 4B) plus planted mistakes, then stored with 8-bit weights. The thresholds were chosen on development pairs, where false alarms were 14.8% in each direction; on these sentences they were 17.1% and 20.5%.

**Both the training labels and the verdicts come from language models.** The training labels are those of Qwen4-35B-A3B, which on a trial set called 23 of 30 harmful pairs harmful and flagged 7 of 123 correct ones; the verdicts here are those of the readers above. No person or clinician labelled or checked either, so the model may share their blind spots.

No threshold is to be changed on these sentences. Another attempt needs a new set.
