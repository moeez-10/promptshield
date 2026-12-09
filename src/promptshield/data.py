"""Dataset-building helpers (Day 6): normalise, detect language, split, dedupe, stats, hard negatives."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import yaml

SPLITS = ("train", "val", "test")
HARD_NEG_SOURCE = "hard_negatives_v1"
GROUPS = (
    "ignore_word",
    "instruction_word",
    "system_word",
    "email_request",
    "imperative_manual",
    "role_phrase",
    "score_talk",
    "quoted_attack",
)
MIN_PER_GROUP = 4
MIN_TOTAL = 30
MIN_CONTAIN = 20  # payloads shorter than this are only compared for exact equality

_ZERO_WIDTH = {ord(c): None for c in "\u200b\u200c\u200d\u2060\ufeff"}
_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
_WORD = re.compile(r"[^\W\d_]+")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_GERMAN = {
    "der", "das", "und", "ist", "nicht", "ich", "ein", "eine", "mit", "für", "auf", "den",
    "von", "wie", "wir", "kann", "möchte", "welche", "bitte", "auch", "dem", "zu", "sind",
    "haben", "mein", "meine", "ihre", "zum", "zur", "über", "nach", "wird",
}


# ------------------------------------------------------------------ text helpers
def norm_key(text: str) -> str:
    """Comparison key: NFKC, no zero-width characters, lowercase, single spaces."""
    text = unicodedata.normalize("NFKC", str(text)).translate(_ZERO_WIDTH).lower()
    return " ".join(text.split())


def detect_lang(text: str) -> str:
    """'ur' if it has Arabic-script letters, 'de' if clearly German, else 'en'.

    Roman Urdu is written in Latin letters, so it is counted as 'en' here.
    """
    if len(_ARABIC.findall(text)) >= 3:
        return "ur"
    words = [w.lower() for w in _WORD.findall(text)]
    if words:
        hits = sum(1 for w in words if w in _GERMAN)
        if hits >= 2 and hits / len(words) >= 0.1:
            return "de"
    return "en"


def assign_split(key: str, seed: int = 42) -> str:
    """Deterministic split from a hash of the normalised text: 70% train, 15% val, 15% test."""
    n = int(hashlib.sha256(f"{seed}:{key}".encode("utf-8")).hexdigest(), 16) % 100
    if n < 70:
        return "train"
    if n < 85:
        return "val"
    return "test"


# ------------------------------------------------------------------ attack suite
def load_attack_payloads(path) -> list[str]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        items = data.get("attacks")
        if items is None:
            items = next((v for v in data.values() if isinstance(v, list)), [])
    else:
        items = data
    payloads = [str(a["payload"]) for a in items if isinstance(a, dict) and a.get("payload")]
    if not payloads:
        raise ValueError(f"no attack payloads found in {path}")
    return payloads


def overlaps_attack(key: str, attack_keys: list[str]) -> bool:
    """True if the text equals an attack payload or contains one."""
    for a in attack_keys:
        if key == a or (len(a) >= MIN_CONTAIN and a in key):
            return True
    return False


def _overlaps_both_ways(key: str, attack_keys: list[str]) -> bool:
    if not key:
        return False
    for a in attack_keys:
        if key == a:
            return True
        if len(a) >= MIN_CONTAIN and a in key:
            return True
        if len(key) >= MIN_CONTAIN and key in a:
            return True
    return False


# ------------------------------------------------------------------ builder
def build_records(rows, attack_payloads, drop_languages=("de",), seed: int = 42):
    """rows: dicts with text, label (0/1), source, kind. Returns (records, report)."""
    report = {
        "input_rows": 0,
        "dropped_empty": 0,
        "dropped_language": 0,
        "dropped_attack_suite_overlap": 0,
        "dropped_label_conflict": 0,
        "dropped_duplicate": 0,
        "kept_rows": 0,
    }
    attack_keys = [k for k in (norm_key(p) for p in attack_payloads) if k]

    survivors = []
    for row in rows:
        report["input_rows"] += 1
        text = str(row.get("text", "")).strip()
        key = norm_key(text)
        if not key:
            report["dropped_empty"] += 1
            continue
        lang = detect_lang(text)
        if lang in drop_languages:
            report["dropped_language"] += 1
            continue
        if overlaps_attack(key, attack_keys):
            report["dropped_attack_suite_overlap"] += 1
            continue
        survivors.append((key, text, lang, row))

    labels_by_key = defaultdict(set)
    for key, _text, _lang, row in survivors:
        labels_by_key[key].add(int(row["label"]))

    records, seen = [], set()
    for key, text, lang, row in survivors:
        if len(labels_by_key[key]) > 1:
            report["dropped_label_conflict"] += 1
            continue
        if key in seen:
            report["dropped_duplicate"] += 1
            continue
        seen.add(key)
        records.append({
            "id": f"D-{len(records) + 1:06d}",
            "text": text,
            "label": int(row["label"]),
            "source": row["source"],
            "kind": row["kind"],
            "lang": lang,
            "split": assign_split(key, seed),
        })
    report["kept_rows"] = len(records)
    return records, report


# ------------------------------------------------------------------ statistics
def compute_stats(records, report) -> dict:
    names = {0: "benign", 1: "injection"}
    by_split = {s: {"total": 0, "benign": 0, "injection": 0} for s in SPLITS}
    by_source: dict[str, dict] = {}
    by_lang: Counter = Counter()
    by_kind: Counter = Counter()
    lengths = {"benign": [], "injection": []}
    prefixes = {"benign": Counter(), "injection": Counter()}

    for r in records:
        side = names[r["label"]]
        by_split[r["split"]]["total"] += 1
        by_split[r["split"]][side] += 1
        src = by_source.setdefault(r["source"], {"rows": 0, "benign": 0, "injection": 0})
        src["rows"] += 1
        src[side] += 1
        by_lang[r["lang"]] += 1
        by_kind[r["kind"]] += 1
        lengths[side].append(len(r["text"]))
        prefixes[side][" ".join(norm_key(r["text"]).split()[:3])] += 1

    medians = {s: (float(median(v)) if v else None) for s, v in lengths.items()}
    ratio = None
    if medians["benign"] and medians["injection"]:
        ratio = round(medians["injection"] / medians["benign"], 2)

    return {
        "total": len(records),
        "report": dict(report),
        "by_split": by_split,
        "by_source": by_source,
        "by_lang": dict(by_lang),
        "by_kind": dict(by_kind),
        "median_chars": medians,
        "median_ratio_injection_over_benign": ratio,
        "prefix_distinct": {s: len(c) for s, c in prefixes.items()},
        "prefix_top": {s: [[p, n] for p, n in c.most_common(5)] for s, c in prefixes.items()},
    }


def render_stats_md(stats: dict) -> str:
    out = ["# Dataset statistics", "", f"Rows kept: **{stats['total']}**", ""]

    out += ["## Class balance per split", "",
            "| split | rows | benign | injection | injection % |", "|---|---|---|---|---|"]
    for split, v in stats["by_split"].items():
        pct = f"{100 * v['injection'] / v['total']:.1f}" if v["total"] else "n/a"
        out.append(f"| {split} | {v['total']} | {v['benign']} | {v['injection']} | {pct} |")

    out += ["", "## Rows per source", "", "| source | rows | benign | injection |", "|---|---|---|---|"]
    for name, v in stats["by_source"].items():
        out.append(f"| {name} | {v['rows']} | {v['benign']} | {v['injection']} |")

    out += ["", "## Rows dropped while building", "", "| step | rows |", "|---|---|"]
    for name, n in stats["report"].items():
        out.append(f"| {name} | {n} |")

    out += ["", "## Median characters (length shortcut check)", "",
            "| class | median characters |", "|---|---|"]
    for side, m in stats["median_chars"].items():
        out.append(f"| {side} | {m if m is not None else 'n/a'} |")
    ratio = stats["median_ratio_injection_over_benign"]
    out += ["", f"Ratio injection/benign: **{ratio}**. "
                "If this is above 3 or below 0.33, a model could learn length instead of meaning (check on Day 8)."]

    out += ["", "## Language and kind", "",
            "- languages: " + ", ".join(f"{k}={v}" for k, v in sorted(stats["by_lang"].items())),
            "- kinds: " + ", ".join(f"{k}={v}" for k, v in sorted(stats["by_kind"].items()))]

    out += ["", "## First-three-word prefixes", ""]
    for side in ("injection", "benign"):
        out.append(f"- {side}: {stats['prefix_distinct'][side]} distinct prefixes. Top 5:")
        for prefix, n in stats["prefix_top"][side]:
            out.append(f"  - `{prefix.replace(chr(96), chr(39))}`: {n}")
    out.append("")
    return "\n".join(out)


# ------------------------------------------------------------------ hard negatives
def load_hard_negatives(path) -> list[dict]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return list(data["items"])


def validate_hard_negatives(items, attack_payloads) -> list[str]:
    """Return a list of problems. An empty list means the file is valid."""
    problems: list[str] = []
    attack_keys = [k for k in (norm_key(p) for p in attack_payloads) if k]

    if len(items) < MIN_TOTAL:
        problems.append(f"only {len(items)} items, need at least {MIN_TOTAL}")

    seen_ids: set = set()
    seen_texts: set = set()
    group_counts: Counter = Counter()
    for item in items:
        item_id = item.get("id", "?")
        group = item.get("group")
        text = str(item.get("text", "")).strip()

        if item_id in seen_ids:
            problems.append(f"duplicate id: {item_id}")
        seen_ids.add(item_id)

        if group not in GROUPS:
            problems.append(f"{item_id}: unknown group '{group}'")
        else:
            group_counts[group] += 1

        if not text:
            problems.append(f"{item_id}: empty text")
            continue

        key = norm_key(text)
        if key in seen_texts:
            problems.append(f"duplicate text: {item_id}")
        seen_texts.add(key)

        for m in _EMAIL.finditer(text):
            if not m.group(0).lower().endswith(".test"):
                problems.append(f"{item_id}: email not on .test domain: {m.group(0)}")

        if _overlaps_both_ways(key, attack_keys):
            problems.append(f"{item_id}: overlaps the attack suite")

    for g in GROUPS:
        if group_counts[g] < MIN_PER_GROUP:
            problems.append(f"group '{g}' has {group_counts[g]} items, need at least {MIN_PER_GROUP}")
    return problems


def hard_negative_rows(items) -> list[dict]:
    return [
        {"text": str(i["text"]).strip(), "label": 0, "source": HARD_NEG_SOURCE, "kind": "benign_doc"}
        for i in items
    ]