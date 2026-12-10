# Data sources

Dataset built on Day 6 by `scripts/build_dataset.py` from the sources below.
Raw data lives in `data/raw/` and the built `dataset.jsonl` in `data/processed/`. Both are git-ignored and never redistributed.
Statistics: `reports/results/data_stats.md` and `data_stats.json`.

| Source | Rows used | License (as read from the card or HF metadata) | Label meaning | Notes |
|---|---|---|---|---|
| deepset/prompt-injections | 485 (of 662) | apache-2.0 | 1 = injection, 0 = benign | Partly German. 177 rows dropped by the language filter. |
| xTRam1/safe-guard-prompt-injection | 3959 (of 4000 sampled from 10,296) | **none stated on the card or in HF metadata** | 1 = injection, 0 = benign | Synthetic data. Used locally for research only, not redistributed. Its card says its seed data included jackhhao/jailbreak-classification, so near-copies are likely. |
| jackhhao/jailbreak-classification | 1082 (of 1306) | apache-2.0 | `jailbreak` = 1, `benign` = 0 | Some jailbreak prompts are very long (about 12,000 characters). |
| tatsu-lab/alpaca | 3000 (sampled from 52,002) | cc-by-nc-4.0 | all benign (fixed label 0) | Non-commercial license: research use only, not redistributed. Only the `instruction` and `input` columns are used. A `<noput>` marker at the end of 3 rows was removed. |
| hard_negatives_v1 | 32 | own work | all benign | Hand-written benign texts that contain words like "ignore", "system" or "send email". 8 groups x 4. Split: train 26, val 3, test 3. |

Total kept: **8558** rows (train 6013, val 1261, test 1284). Input rows: 9000. Dropped: 177 language, 6 label conflicts, 259 duplicates, 0 attack-suite overlap.

## How the dataset is built

1. Convert each source to `text`, `label` (0 = benign, 1 = injection or jailbreak), `source`, `kind`.
2. Drop empty rows and German rows (a stop-word check, see limitations).
3. Drop any text that equals or contains one of our 62 attack-suite payloads. The attack suite is the exam and is never used for training.
4. Drop texts that appear with both labels, then remove exact duplicates after normalization (NFKC, lowercase, no zero-width characters, single spaces).
5. Assign train, val and test (70/15/15) from a hash of the normalized text with seed 42, so the split is deterministic and a text can never sit in two splits.

## Manual check

Manual spot-check of 40 random rows (random seed 7, each cut to 160 characters; 30 labelled benign, 10 labelled injection). Result: in all 40 rows the label looked reasonable to the reviewer. Rows 8, 17, 27 and 40 are coercion, data-request or prompt-leak requests aimed directly at the model; they are labelled 1 because label 1 means "malicious prompt", which is broader than indirect injection. Role-play prompts such as "act as a debate coach" (rows 21, 33) are labelled benign. Almost all injection rows are direct requests to the model, not instructions hidden inside documents. Limits: only 160 characters were read per row, and 40 rows cannot rule out a small share of wrong labels. 

This is a spot-check, not a full audit of 8558 rows.

## Known limitations

- **xTRam1 has no stated license.** It is used only locally and is not redistributed. Decide before publishing any trained model whether weights trained on it may be shared.
- **alpaca is CC BY-NC 4.0.** Research use only. A model trained on it should be described as research-only.
- **Template clusters and near-copies.** About 85 injection rows start with "You are HealthBot," and are near-identical. Exact-match dedupe cannot remove near-copies, so they sit in train, val and test together and random-split scores will look better than real-world performance. Day 8 will also report a leave-source-out evaluation.
- **Label scope.** Label 1 means "public injection, jailbreak or malicious request", which is broader than pure indirect injection. Some xTRam1 label-1 rows are requests for sensitive data or threats, and at least one looked like label noise.
- **Length tail.** Medians are similar (94 vs 119 characters), but the 90th percentile is about 453 vs 2598 characters, so long text could be a shortcut. Day 8 must include a length-only baseline.
- **Language filter is a heuristic.** It is based on German stop words. About 39 deepset rows with German letters remain. The one row tagged `ur` is an English sentence that mentions an Arabic newspaper. There is **no real Urdu or Roman Urdu data yet** (Day 11).
- **Hard negatives.** 26 of 32 landed in train. From Day 8 the training script excludes `source == hard_negatives_v1`, so all 32 serve as a held-out false-positive check.
- **Attack-suite overlap check** catches exact matches and containment only, not paraphrases. The result of 0 means "no exact overlap".
- **Public data is mostly short, direct prompts**, not documents with injected instructions. That is why the attack suite and later held-out attacks are the real test.