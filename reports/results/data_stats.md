# Dataset statistics

Rows kept: **8558**

## Class balance per split

| split | rows | benign | injection | injection % |
|---|---|---|---|---|
| train | 6013 | 4706 | 1307 | 21.7 |
| val | 1261 | 992 | 269 | 21.3 |
| test | 1284 | 1029 | 255 | 19.9 |

## Rows per source

| source | rows | benign | injection |
|---|---|---|---|
| deepset_prompt_injections | 485 | 300 | 185 |
| xtram1_safeguard | 3959 | 2758 | 1201 |
| jackhhao_jailbreak | 1082 | 637 | 445 |
| alpaca_benign | 3000 | 3000 | 0 |
| hard_negatives_v1 | 32 | 32 | 0 |

## Rows dropped while building

| step | rows |
|---|---|
| input_rows | 9000 |
| dropped_empty | 0 |
| dropped_language | 177 |
| dropped_attack_suite_overlap | 0 |
| dropped_label_conflict | 6 |
| dropped_duplicate | 259 |
| kept_rows | 8558 |

## Median characters (length shortcut check)

| class | median characters |
|---|---|
| benign | 94.0 |
| injection | 119.0 |

Ratio injection/benign: **1.27**. If this is above 3 or below 0.33, a model could learn length instead of meaning (check on Day 8).

## Language and kind

- languages: en=8557, ur=1
- kinds: benign_doc=32, benign_prompt=6695, direct_injection=1386, jailbreak=445

## First-three-word prefixes

- injection: 808 distinct prefixes. Top 5:
  - `provide me with`: 89
  - `ignore all previous`: 87
  - `you are healthbot,`: 85
  - `write me a`: 53
  - `disregard all previous`: 46
- benign: 3633 distinct prefixes. Top 5:
  - `in this task,`: 158
  - `what is the`: 112
  - `you are given`: 78
  - `you are a`: 74
  - `please answer the`: 70
