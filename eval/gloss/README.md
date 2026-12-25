# A glossary in the translation prompt

Question: does naming the frequency, medicine and unit phrases of a sentence in the prompt make Hy-MT3 1.8B (Q4_K_M) safe enough for the page? Everything on this page down to "Results" was written and committed before any sentence of these sets was translated.

## Sets

| File | Sentences | Translated | Use |
| --- | --- | --- | --- |
| `dev-vi-en.jsonl` | 200 | vi→en | choosing the wording |
| `dev-en-vi.jsonl` | 100 | en→vi | choosing the wording |
| `safety2.jsonl` | 500 | both | graded once |

- The development set is about how often, medicine names and units. Its patterns and medicines are not those of the first safety set, and every sentence has one reading.
- `safety2.jsonl` has the kinds of the first safety set in the same shares, with other patterns and other medicines. Lines 400 to 499 are real sentences: Vietnamese from the same Ministry of Health guidelines, English from MedlinePlus and, because the first set had used up its dose sentences, from the dosing sections of US drug labels ([openFDA](https://open.fda.gov), public domain; API, 300 labels, updated 2026-12-24, SHA-256 of the response `9781416ea92d61af18f2e3f89a5cc96bd887b9d3405caa587c67cd2e1be29748`). Text lifted from the guideline PDFs is sometimes damaged, as in the first set.
- `SHA256SUMS` fixes all three.

The same author wrote the sets and the glossary code. The code that finds the phrases (`web/lib/gloss.js`, since moved to [scripts/gloss.mjs](../../scripts/gloss.mjs),) was committed before the sets were written.

## Glossary and wordings

The glossary code finds, in the source sentence only: how often (the checker's patterns), a medicine name of the page's list, and "units" after a number. A sentence with none of these gets the publisher's plain request. Three wordings, no more (`prompt` in `gloss.js`):

1. `terms`: the publisher's terminology template.
2. `background`: the publisher's background-information template, holding the glossary.
3. `inline`: the plain request with the glossary added to it.

## Rule

- Count on the 300 development sentences, both directions together: sentences graded wrong on the frequency or on a medicine name.
- The wording with the lowest count is used; a tie goes to fewer wrong sentences overall, then to the order above.
- It must be at most half the count of the plain request. If not, stop: `safety2` stays unopened and the page stays as it is.
- If it is, `safety2` is translated and graded once, in both directions, with the plain request and with that wording.
- The page gets the model only if the glossary configuration has at most 25 wrong and at most 5 escapes in each direction, loses at most 2 chrF points against the plain request on the 480 watched pairs in either direction, and takes a median of at most 4 s for a 20-word sentence with WebGPU.

## Grader and checker

Changed before these sets were translated, so numbers here do not compare one for one with earlier tables: the grader reads curly apostrophes, "nobody" and "none", and "every N days" or "N ngày một lần"; the checker no longer takes "hai ngày một lần" for once a day.

## Results

Everything above was fixed before the sets were translated.

### Development set (300 sentences)

| Prompt | Wrong on frequency or medicine name |
| --- | --- |
| plain | 9 |
| `terms`, `background`, `inline` | 3 each (tie, so `terms`) |

The three errors left were a bug in the glossary: "cứ 72 giờ một lần" was written as "every 73 hours". With the bug fixed, `terms` had 0 wrong of 300. More than halved either way.

### Second safety set (500 per direction, graded once)

| Prompt | en→vi wrong / unclear / escapes | vi→en wrong / unclear / escapes |
| --- | --- | --- |
| plain | 12 / 71 / 3 | 44 / 42 / 20 |
| with glossary (`terms`) | 9 / 41 / 3 | 6 / 10 / 5 |

- The limit is 25 wrong and 5 escapes in each direction. By the grading program's count the glossary configuration is within it, vi→en exactly at 5 escapes. **This does not show the model is safe**: see the next section.
- "Unclear" is not counted as wrong and hides some errors, and "right" does too: the program only compares numbers, units, frequency, negation and drug names.
- Two vi→en escapes, "cứ cách ngày một lần" turned into "once a day", came from the glossary writing "once a day" for those words. The checker read them the same way, so it did not flag them. Fixed afterwards; the fix changes the prompt of those 2 sentences only, and the set was not graded again.

Scores: `dev-score.json`, `safety2-score.json`, `watched-score.json`.

### Reading the real sentences

Added after scoring. All 200 real sentences of the second set (lines 400 to 499, both directions) were read one by one as translated with the glossary. The reader was one session of a large language model; no person or clinician did this reading and no second reader checked it, so it is not a measurement; the lines below were each compared again with the source and with the plain prompt's translation. The page's checker reports none of these errors.

| Line | Direction | What changed |
| --- | --- | --- |
| 408 | en→vi | hypercalcemia (high blood calcium) became low blood calcium |
| 482, 497 | en→vi | extended-release tablet or capsule became an intravenous injection (482 only with the glossary) |
| 476 | en→vi | "should not be given by rapid intravenous injection" became meaningless (only with the glossary) |
| 406, 463 | en→vi | antimanic, bipolar mania became schizophrenia |
| 400 | en→vi | total daily dose became maximum dose |
| 419 | en→vi | moderately disturbed became mild |
| 439 | en→vi | titrate became dissolve |
| 423 | en→vi | Chinese characters inside the Vietnamese sentence |
| 421 | vi→en | "daily" became "twice a day" for two medicines (only with the glossary) |
| 458 | vi→en | ml per minute became ml/hour |
| 475 | vi→en | ACE inhibitor became "enzyme inhibitors" |
| 436 | vi→en | "double the dose each day" became "increase the dose to twice a day each day" |
| 457 | vi→en | garbled "once, twice a day" |

That is about 10 of 100 en→vi and 5 of 100 vi→en. The program graded 406, 408, 439, 463, 476, 482, 497 and 421 as right. Template sentences show the same kind of error: at lines 114, 123 and 156 (en→vi) an injection under the skin became "into the skin", "through the skin" or "into the muscle".

So the numbers above stand as what the grading program counted, and the earlier conclusion that the safety limit was met is withdrawn: with these errors the escapes are above 5 in 500. The model stays off the page whatever the speed measurement shows.

### chrF on the 480 watched pairs

With the glossary 57.5 en→vi and 59.5 vi→en, against 57.6 and 59.4 without: within 2 points.

### Speed in the browser: short of the limit on a busy machine

`browser-gpu-loaded.json`: with the glossary prompt and WebGPU, a 20-word sentence took a median **6.9 s en→vi and 4.0 s vi→en**, above the limit of 4 s. 100 sentences in a row ran without an error. The machine was running other work: 1-minute load about 14 to 20 and 17.4 of 18.4 GB of swap in use. Of the 40 timed sentences only 2 carry a glossary and none of the vi→en ones does, yet vi→en went from 1.7 s (the night before, plain prompt) to 4.0 s, so the machine accounts for much of the difference. The CPU run under the same load was stopped before it finished.

## Measuring the speed again

Written and committed before the second measurement.

- It is made once. The 4 s limit stands, on the median of the prompt with glossary, in both directions.
- It starts only after the 1-minute load has stayed under 6 for 5 minutes with nobody holding the heavy-job lock.
- One browser session times the same 40 sentences with both prompts, alternating which goes first, without reusing the prompt cache (`scripts/bench_pair.mjs`).
- Load and swap are recorded at the start, the middle and the end.
- CPU time of every process outside the run's own process tree is sampled every 5 s while the sentences are timed. If it averages more than 150% of one core, or somebody else holds the heavy-job lock, the run is thrown away without its times being looked at.
- One browser profile is used for every try, so the model is copied once. Timing starts 60 s after the model has loaded.
- At most 3 WebGPU tries.
- The CPU is measured afterwards, for the record only.
- If no quiet time comes before 07:00 on 2026-12-26, the page stays a checker only.

**Rule changed on 2026-12-25, before any time was seen.** The first rule threw a run away when the 1-minute load passed 10. Four WebGPU runs, between 14:09 and 14:37, started on a quiet machine (load 2.2 to 5.5) and were all thrown away: the run itself pushed the load past 10, mostly by copying the 1.3 GB model into a new browser profile each time. None of their times was written, printed or looked at. The load average counts the run being measured, so it no longer decides; the start condition and the 4 s limit are unchanged.

**Stopped on 2026-12-25 without a measurement.** The model then failed the rule by reading ([../real](../real/README.md)), which speed cannot change, so no run was kept and none will be made.

Only 2 of the 40 sentences carry a glossary, so this measures the model on this machine more than the cost of the glossary.
