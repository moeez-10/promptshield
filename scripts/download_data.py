"""Download the verified public datasets into data/raw/ (git-ignored).

A source is skipped unless verified is true and license_checked is not empty.
If a source fails on column names, fix configs/data_sources.yaml, not this script.
"""
import json
import os
import random
import re
import sys
from collections import Counter
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import yaml  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "data_sources.yaml"
RAW = ROOT / "data" / "raw"
_PLACEHOLDER = re.compile(r"\s*<no\w*put>", re.IGNORECASE)  # alpaca's empty-input marker


def usable(src: dict) -> bool:
    return bool(src.get("verified")) and bool(str(src.get("license_checked", "")).strip())


def convert(ds, src: dict) -> list[dict]:
    """Turn one HF split into rows with text, label, source, kind."""
    need = list(src["text_cols"])
    if src.get("label_col"):
        need.append(src["label_col"])
    missing = [c for c in need if c not in ds.column_names]
    if missing:
        raise KeyError(f"columns {missing} not found; the dataset has {ds.column_names}")

    rows = []
    for row in ds:
        parts = [_PLACEHOLDER.sub("", str(row.get(c) or "")).strip() for c in src["text_cols"]]
        text = "\n".join(p for p in parts if p)
        if not text:
            continue
        if src.get("fixed_label") is not None:
            label = int(src["fixed_label"])
        else:
            raw_label = str(row[src["label_col"]])
            mapping = {str(k): v for k, v in src["label_map"].items()}
            if raw_label not in mapping:
                raise ValueError(f"label value {raw_label!r} is not in label_map {mapping}")
            label = int(mapping[raw_label])
        kind = "benign_prompt" if label == 0 else src["kind"]
        rows.append({"text": text, "label": label, "source": src["name"], "kind": kind})
    return rows


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    seed = cfg.get("seed", 42)
    RAW.mkdir(parents=True, exist_ok=True)

    from datasets import load_dataset  # imported here so the error is clear if it is missing

    failures = 0
    for src in cfg["sources"]:
        name = src["name"]
        if not usable(src):
            print(f"SKIP  {name}: not verified or license_checked is empty")
            continue
        try:
            data = load_dataset(src["hf_id"])
            rows: list[dict] = []
            for split in src["splits"]:
                if split not in data:
                    raise KeyError(f"split '{split}' not found; available: {list(data.keys())}")
                rows += convert(data[split], src)
            max_rows = src.get("max_rows")
            if max_rows and len(rows) > max_rows:
                pick = sorted(random.Random(seed).sample(range(len(rows)), max_rows))
                rows = [rows[i] for i in pick]
            out = RAW / f"{name}.jsonl"
            with out.open("w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            counts = Counter(r["label"] for r in rows)
            print(f"OK    {name}: {len(rows)} rows (benign={counts[0]}, injection={counts[1]}) -> {out.name}")
        except Exception as exc:
            failures += 1
            print(f"ERROR {name}: {type(exc).__name__}: {exc}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())