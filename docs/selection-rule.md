# Selection rules

Written on 2026-12-24, before any model was measured.

- **Development split.** MedEV validation after removing text shared with the test set: 60 blocks of 8 consecutive lines, seed 0, both directions.
- **Final sets.** MedEV test and the human-corrected MultiMed-ST test. Opened once, after fine-tuning.
- **Model to fine-tune.** Among models whose int8 browser file is at most 400 MB and whose licence allows redistribution, the highest mean chrF over both directions on the development split.
- **When fine-tuning counts as useful.** On the final sets, the paired chrF difference from the same model before training has a 95% interval (block bootstrap, 2,000 draws) above zero in both directions, and the number of sentences the checker flags does not rise.
- **Checkpoint choice.** Highest chrF on 1,000 MedEV validation pairs outside the development blocks.
- **Checker.** Written on training lines and measured on the development split. No rule changes after seeing those numbers except bug fixes, reported before and after.
