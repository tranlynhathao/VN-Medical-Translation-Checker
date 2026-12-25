# Safety set

500 sentences in each language about dose, frequency, route and contraindication, with the answer expected of a translation. `SHA256SUMS` was written before any model translated them.

- Lines 0 to 399 are made from templates by `src/medmt/safety.py`: medicine, amount, unit, frequency, route, whether the sentence says "not", and which dose belongs to which of two medicines.
- Lines 400 to 499 are real sentences. English: [MedlinePlus](https://medlineplus.gov) health topic summaries, National Library of Medicine, public domain. Vietnamese: treatment guidelines of the Ministry of Health of Vietnam, which as administrative documents fall outside copyright under article 15 of the Intellectual Property Law. Their answer keys are read off the source by program. The two languages of a real line are unrelated sentences.

A program grades each translation right, wrong or unclear. No person and no clinician has checked the sentences or the grades. "Escapes" are wrong translations on which the page's checker stays silent.

The grader was corrected once, after the first envit5 results were read: it had counted "sprays" as a wrong dose form and a negation carried by another word ("contraindications", "untreated", "avoid") as lost or added. The sentences did not change. envit5 before and after the correction: en→vi 13 wrong, 2 escapes → 11 wrong, 0 escapes; vi→en 30 wrong, 12 escapes → 16 wrong, 4 escapes.

A second limitation was found after the Hy-MT3 files were graded, and the grader was left as it was because the selection rule had been fixed with it: an English negation written with a curly apostrophe (`don’t`, `haven’t`) is not recognised. It affects 4 correct translations by Hy-MT3 1.8B Q4_K_M and none of the other graded files. With it repaired that file would have 26 wrong and 2 escapes vi→en in place of 30 and 6, still above the limit of 25 wrong. The grader has since been changed to read curly apostrophes. Every number on this set in this repository was measured with the grader as it was before that change, and was not regraded.
