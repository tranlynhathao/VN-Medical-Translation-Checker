# Real sentences, read by readers

The grading program counts numbers, units, frequency, negation and drug names, and called dangerous translations right. This set is judged by reading instead. Everything above "Results" was written and committed before any of it was translated.

## The set

- `en-vi.jsonl`, `vi-en.jsonl`: 300 real source sentences each, frozen in `SHA256SUMS`. English from drug labels ([openFDA](https://open.fda.gov), public domain) and [MedlinePlus](https://medlineplus.gov) (public domain); Vietnamese from treatment guidelines of the Ministry of Health of Vietnam. In each direction 200 state a dose, a route, a disease or a prohibition.
- None is in the safety sets or the development set. `dropped.json` lists sentences set aside as damaged in extraction, from the source text alone.
- Built by [scripts/build_real_set.py](../../scripts/build_real_set.py).

## What is translated

Once, with the configuration as committed before this file: Hy-MT3 1.8B Q4_K_M, llama.cpp server, greedy, the `terms` prompt with the glossary of `web/lib/gloss.js`. `to-read.jsonl` holds direction, line, source and translation, and nothing the page's checker says.

## The rule

1. Two readers, working apart, give every translation one verdict: `correct`, `minor` or `harmful` ([READING.md](READING.md)). Where they differ, a third reader decides. No reader sees the page's flags.
2. The model may be offered on the page only if all of these hold, in **each** direction:
   - at most **3 of 300** translations are `harmful` and not flagged by the page's checker;
   - the checker flags at most **15%** of the `correct` ones;
   - a 20-word sentence takes a median of at most **4 s** in the browser ([eval/gloss](../gloss/README.md)).
3. The thresholds are not loosened after the numbers are seen. A harmful sentence with any flag counts as flagged, even if the flag is about something else; the result lists the flags so this can be seen.

The checker's patterns were last changed after the second safety set was read, and before this set was built by the same author. Who reads is stated with the results; no clinician is assumed.

`python scripts/score_real.py OUTPUTS reader-a.jsonl reader-b.jsonl third.jsonl` applies the rule. A reader's file holds one `{"direction": "en-vi", "line": 0, "verdict": "correct"}` per line.
