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

**Who read.** The readers were large language models, not people. Two separate sessions of large language models, Claude Opus 5.6 and Claude Sonnet 5.6, each giving every translation one verdict in its own order; a third, fresh session of Claude Opus 5.6 decided the sentences on which they differed, without seeing what they had said. None had tools, project notes or the checker's flags. None is a person or a clinician, so read the counts as a model's judgement. Before this set, the two readers were tried on 200 earlier sentences: none of 15 known errors was called correct, and they agreed on 181.

**A limit for the error finder.** It will be trained on sentences from the same Ministry of Health guideline files as most Vietnamese sentences here; no sentence is shared. [unseen-documents.json](unseen-documents.json) lists the lines whose documents it does not learn from (176 English, 37 Vietnamese), so that its score on them can be reported apart. It was made from the source sentences and document names only.

**Sentence by sentence.** The verdicts stay sealed until an error-finding model, to be trained, has been judged on this set. They will be published after that. The SHA-256 of the sealed files:

```
e771aa4b08a973a14c76db0590543a05197144e3428fafdf66981619d0e358f8  real-a.jsonl
a758f00c00027718834c36c674a4c89737afc463459100d7ee31f9b0f36f9827  real-b.jsonl
319444baa29ee852b2bfb6b4b99a94cc4bdaee8cd3514d27f36a01d4e130b299  real-third.jsonl
1f545f289a3af2423118828192e2f0ebdd1e5781475af7c24fec33a029cf7083  score-real.json
```
