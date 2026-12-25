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

The same author wrote the sets and the glossary code. The code that finds the phrases ([web/lib/gloss.js](../../web/lib/gloss.js)) was committed before the sets were written.

## Glossary and wordings

The page's own code finds, in the source sentence only: how often (the checker's patterns), a medicine name of the page's list, and "units" after a number. A sentence with none of these gets the publisher's plain request. Three wordings, no more (`prompt` in `gloss.js`):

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
