"""Build data/processed/dataset.jsonl from data/raw/*.jsonl plus the hand-written hard negatives.

Also writes reports/results/data_stats.json and data_stats.md.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from promptshield.data import (  # noqa: E402
    build_records,
    compute_stats,
    hard_negative_rows,
    load_attack_payloads,
    load_hard_negatives,
    render_stats_md,
    validate_hard_negatives,
)

CONFIG = ROOT / "configs" / "data_sources.yaml"
RAW = ROOT / "data" / "raw"
HARD_NEG = ROOT / "data" / "processed" / "hard_negatives.yaml"
ATTACKS = ROOT / "attacks" / "attack_suite.yaml"
OUT = ROOT / "data" / "processed" / "dataset.jsonl"
RESULTS = ROOT / "reports" / "results"


def usable(src: dict) -> bool:
    return bool(src.get("verified")) and bool(str(src.get("license_checked", "")).strip())


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    payloads = load_attack_payloads(ATTACKS)

    rows: list[dict] = []
    for src in cfg["sources"]:
        name = src["name"]
        path = RAW / f"{name}.jsonl"
        if not usable(src):
            print(f"SKIP  {name}: not verified or license_checked is empty")
            continue
        if not path.exists():
            print(f"SKIP  {name}: {path.name} not found (run scripts\\download_data.py first)")
            continue
        with path.open(encoding="utf-8") as f:
            part = [json.loads(line) for line in f if line.strip()]
        print(f"READ  {name}: {len(part)} raw rows")
        rows += part

    items = load_hard_negatives(HARD_NEG)
    problems = validate_hard_negatives(items, payloads)
    if problems:
        print("Hard negatives are invalid:")
        for p in problems:
            print("  -", p)
        return 1
    rows += hard_negative_rows(items)
    print(f"READ  hard_negatives_v1: {len(items)} rows")

    records, report = build_records(
        rows, payloads, drop_languages=tuple(cfg.get("drop_languages", [])), seed=cfg.get("seed", 42)
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = compute_stats(records, report)
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "data_stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    md = render_stats_md(stats)
    (RESULTS / "data_stats.md").write_text(md, encoding="utf-8")

    print()
    print(md)
    print(f"Wrote {OUT} ({len(records)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())