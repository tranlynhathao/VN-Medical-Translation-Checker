# Selection rules

Written on 2026-12-24, before any model was measured.

- **Development split.** MedEV validation after removing text shared with the test set: 60 blocks of 8 consecutive lines, seed 0, both directions.
- **Final sets.** MedEV test and the human-corrected MultiMed-ST test. Opened once, after fine-tuning.
- **Model to fine-tune.** Among models whose int8 browser file is at most 400 MB and whose licence allows redistribution, the highest mean chrF over both directions on the development split.
- **When fine-tuning counts as useful.** On the final sets, the paired chrF difference from the same model before training has a 95% interval (block bootstrap, 2,000 draws) above zero in both directions, and the number of sentences the checker flags does not rise.
- **Checkpoint choice.** Highest chrF on 1,000 MedEV validation pairs outside the development blocks.
- **Checker.** Written on training lines and measured on the development split. No rule changes after seeing those numbers except bug fixes, reported before and after.

## Change of 2026-12-25: a different base model

The rule above picked envit5. It was not trained: the weights could not be published (an `openrail` tag with no licence file, and MedEV is for research). envit5 stays as a baseline.

The rule for the page's model, written before any compressed file of Hy-MT3 1.8B was measured: the smallest file with at most 25 wrong and 5 escapes of 500 in each direction on the safety set, chrF within 2 points of the Q4_K_M file in both directions, running 100 sentences without error in a released wllama, and a median of at most 4 s for a 20-word sentence with WebGPU. If none passes, the page only checks a pasted translation. Outcome: [none passed](../eval/hy-mt3/README.md).

A second rule, for the same Q4_K_M file with a glossary in the prompt, was fixed before its sets were translated: [eval/gloss](../eval/gloss/README.md). The grading program's counts were within the safety limit, but reading the real sentences showed dangerous errors it does not count, so that conclusion is withdrawn and the page only checks.
