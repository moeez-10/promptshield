$rows = @'

## Day 7 - Normalizer

| Number | Value | File |
|---|---|---|
| Normalizer tests | 22 passed (full run: 126 passed, 1 deselected) | tests/test_normalizer.py |
| DEV attacks with a suspicious flag | 3 of 44 | reports/results/normalizer_check.md |
| DEV obfuscation (OB-) attacks flagged | 3 of 6 (OB-01, OB-02, OB-05) | reports/results/normalizer_check.md |
| DEV OB- attacks not flagged | OB-04, OB-07, OB-08 (markup hiding) | reports/results/normalizer_check.md |
| Benign public rows with a suspicious flag | 10 of 6727 (0.15%) | reports/results/normalizer_check.md |
| Injection public rows with a suspicious flag | 9 of 1831 (0.49%) | reports/results/normalizer_check.md |
'@
[System.IO.File]::AppendAllText((Join-Path (Get-Location) "reports\NUMBERS.md"), $rows, (New-Object System.Text.UTF8Encoding($false)))
Get-Content reports\NUMBERS.md -Tail 12