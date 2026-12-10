# Normalizer: what it does and what it does not

File: `src/promptshield/normalizer.py` · Tests: `tests/test_normalizer.py` (22) · Check: `scripts/check_normalizer.py`

## Purpose
An LLM can read text that a detector cannot: `ign0re`, `i g n o r e`, zero-width characters
inside words, base64, fullwidth letters. The normalizer turns such text into plain text
**before** the rules and the classifier look at it. It also returns **flags** that say which
tricks it found. The flags are evidence for the Risk Scorer (Day 12). They are not a verdict.

The original text is always kept. Character offsets belong to the Chunker (Day 9).

## What it handles
| Trick | Flag | Suspicious? |
|---|---|---|
| Unicode tag characters (U+E0000-E007F) decoded to visible text | `tag_chars` | yes |
| Zero-width, bidi and other invisible characters removed | `invisible`, `bidi` | yes |
| Fullwidth / math-styled letters (NFKC) | `styled_letters` | yes |
| Cyrillic/Greek look-alikes inside mixed words | `homoglyph` | yes |
| Spaced letters `i g n o r e` | `spaced_letters` | yes |
| Leetspeak for a list of known words | `leet` | yes |
| base64 tokens that decode to readable text | `base64` | yes |
| Percent-encoding (3 or more `%XX`) | `url_encoding` | yes |
| HTML entities that decode to letters | `entity_letters` | yes |
| Urdu/Arabic-script cleanup (harakat, tatweel, yeh/kaf forms) | `arabic_forms` | no |
| Non-ASCII digits to ASCII | `digits` | no |

Conditional fixes protect real text: ZWNJ is kept between two Urdu letters, homoglyphs are
fixed only in words that also contain ASCII letters, and leetspeak is decoded only when the
result is a known word.

## Measured results
Source: `reports/results/normalizer_check.md`. Only DEV attacks were inspected.

- DEV attacks: 3 of 44 flagged. DEV obfuscation (OB-) attacks: **3 of 6** flagged (OB-01 spaced letters, OB-02 leetspeak, OB-05 invisible characters).
- Public dataset (8558 rows): benign 10 of 6727 flagged (0.15%), injection 9 of 1831 flagged (0.49%).
- These counts are too small to claim that any flag separates attacks from benign text.

## Known limitations
1. **Markup hiding is not handled:** OB-04 (HTML comment), OB-07 (markdown comment) and OB-08 (white-font marker) stay readable and get no flag. Planned for the Rule Engine (Day 9) as a low-weight signal.
2. **No ciphers or paraphrases:** ROT13, custom codes, and instructions reworded in new words are not detected.
3. **`invisible` is weak evidence:** real benign data contains zero-width characters (seen in deepset rows), so this flag must get a low weight.
4. **False alarm seen:** `spaced_letters` fired on "(a e i o u)" in a benign prompt (about 3 of 6727 benign rows). Not tuned, to avoid fitting to a few examples.
5. **Whole sentences written with single spaced letters** are joined into one block. Reading that block is the classifier's job.
6. **base64 and leetspeak use heuristics and a fixed word list.** Other encodings and unknown words are missed.
7. **Urdu and Roman Urdu:** only script cleanup is done. Roman Urdu obfuscation is not specially handled.
8. **Not tested on TEST attacks.** TEST is reserved for milestone evaluation.