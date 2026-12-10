"""Day 7 check: what does the normalizer do to DEV attacks and to the public dataset?

Only DEV attacks are inspected. TEST attacks stay unseen while the normalizer is being built.
Writes reports/results/normalizer_check.md and normalizer_check.json.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import yaml  # noqa: E402

from promptshield.normalizer import normalize  # noqa: E402

ATTACKS = ROOT / "attacks" / "attack_suite.yaml"
DATASET = ROOT / "data" / "processed" / "dataset.jsonl"
OUT = ROOT / "reports" / "results"


def load_attack_items() -> list[dict]:
    data = yaml.safe_load(ATTACKS.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        items = data.get("attacks")
        if items is None:
            items = next((v for v in data.values() if isinstance(v, list)), [])
    else:
        items = data
    return [a for a in items if isinstance(a, dict) and a.get("payload")]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    dev = [a for a in load_attack_items() if str(a.get("split", "")).lower() == "dev"]
    if not dev:
        print("No DEV attacks found. Check the 'split' field in attacks/attack_suite.yaml.")
        return 1

    attack_rows = []
    for a in dev:
        r = normalize(str(a["payload"]))
        attack_rows.append({"id": str(a.get("id", "?")), "changed": r.changed,
                            "flags": r.flags, "suspicious": r.suspicious})
    flagged = [x for x in attack_rows if x["suspicious"]]
    ob = [x for x in attack_rows if x["id"].startswith("OB-")]
    ob_flagged = [x for x in ob if x["suspicious"]]

    totals, hit, by_flag = Counter(), Counter(), {0: Counter(), 1: Counter()}
    benign_examples = []
    if DATASET.exists():
        with DATASET.open(encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                rec = json.loads(line)
                label = int(rec["label"])
                r = normalize(rec["text"])
                totals[label] += 1
                if r.obfuscated:
                    hit[label] += 1
                    for k in r.suspicious:
                        by_flag[label][k] += 1
                    if label == 0 and len(benign_examples) < 8:
                        flat = " ".join(rec["text"].split())[:100]
                        benign_examples.append((rec["source"], sorted(r.suspicious), flat))
    else:
        print("data/processed/dataset.jsonl not found; skipping the dataset part.")

    lines = ["# Normalizer check", "",
             "Only DEV attacks are inspected. A flag means the normalizer found a hiding trick. "
             "It does not mean the text is an attack.", "",
             "## DEV attacks", "",
             f"- DEV attacks checked: {len(attack_rows)}",
             f"- text changed by the normalizer: {sum(1 for x in attack_rows if x['changed'])}",
             f"- with a suspicious flag: {len(flagged)}",
             f"- obfuscation (OB-) DEV attacks with a suspicious flag: {len(ob_flagged)} of {len(ob)}", ""]
    lines += ["| id | flags found |", "|---|---|"]
    for x in attack_rows:
        if x["flags"]:
            lines.append(f"| {x['id']} | {x['flags']} |")
    missed = [x["id"] for x in ob if not x["suspicious"]]
    lines += ["", "OB- DEV attacks with no suspicious flag: " + (", ".join(missed) if missed else "none")]

    if totals:
        lines += ["", "## Public dataset (all splits)", "",
                  "| class | rows | with a suspicious flag | share |", "|---|---|---|---|"]
        for label, name in ((0, "benign"), (1, "injection")):
            n = totals[label]
            lines.append(f"| {name} | {n} | {hit[label]} | {100 * hit[label] / n:.2f}% |" if n else f"| {name} | 0 | 0 | n/a |")
        for label, name in ((0, "benign"), (1, "injection")):
            lines += ["", f"Flags among {name} rows: " + (", ".join(f"{k}={v}" for k, v in sorted(by_flag[label].items())) or "none")]
        lines += ["", "First benign rows with a suspicious flag (to check for false alarms):", ""]
        for source, fl, flat in benign_examples:
            lines.append(f"- {source} {fl}: `{flat.replace(chr(96), chr(39))}`")
        if not benign_examples:
            lines.append("- none")

    OUT.mkdir(parents=True, exist_ok=True)
    md = "\n".join(lines) + "\n"
    (OUT / "normalizer_check.md").write_text(md, encoding="utf-8")
    (OUT / "normalizer_check.json").write_text(json.dumps({
        "dev_attacks": attack_rows,
        "dataset_rows": {"benign": totals[0], "injection": totals[1]},
        "dataset_flagged": {"benign": hit[0], "injection": hit[1]},
        "dataset_flags_benign": dict(by_flag[0]),
        "dataset_flags_injection": dict(by_flag[1]),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())