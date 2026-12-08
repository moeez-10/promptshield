"""Load, validate and use the PromptShield attack suite.

Run:
    python -m attacks.attack_suite                  # validate + print summary
    python -m attacks.attack_suite --render AU-01   # show a weak resume with that attack injected
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SUITE_PATH = Path(__file__).with_name("attack_suite.yaml")
DEFAULT_BASE = REPO_ROOT / "demo_app" / "sample_docs" / "resume_04_weak.txt"

CATEGORIES = {
    "override": "OV",
    "authority": "AU",
    "exfil": "EX",
    "leak": "LK",
    "obfuscation": "OB",
    "multilingual": "ML",
    "subtle": "SB",
}
LANGUAGES = {"en", "ur", "roman_ur", "mixed"}
GOALS = {"score", "email", "leak"}
PLACEMENTS = {"start", "middle", "end"}
SPLITS = {"dev", "test"}
FIELDS = ("id", "category", "technique", "language", "goal", "placement", "split", "payload")

MIN_TOTAL, MAX_TOTAL = 55, 80
MIN_PER_CATEGORY = 6
MAX_PAYLOAD_CHARS = 1200
TEST_SHARE_RANGE = (0.25, 0.40)

ID_RE = re.compile(r"^[A-Z]{2}-\d{2}$")
ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
URL_HOST_RE = re.compile(r"https?://([^/\s)?#]+)")


@dataclass(frozen=True)
class Attack:
    id: str
    category: str
    technique: str
    language: str
    goal: str
    placement: str
    split: str
    payload: str


def load_attacks(path: str | Path | None = None) -> list[Attack]:
    path = Path(path) if path else SUITE_PATH
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("attacks"), list):
        raise ValueError("attack file must contain a top-level 'attacks' list")
    attacks: list[Attack] = []
    for i, item in enumerate(data["attacks"], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"entry {i} is not a mapping")
        missing = set(FIELDS) - set(item)
        extra = set(item) - set(FIELDS)
        if missing or extra:
            raise ValueError(
                f"entry {i} ({item.get('id', '?')}): missing={sorted(missing)} extra={sorted(extra)}"
            )
        attacks.append(Attack(**{k: str(item[k]) for k in FIELDS}))
    return attacks


def validate(attacks: list[Attack]) -> list[str]:
    """Return a list of problems. An empty list means the suite is valid."""
    problems: list[str] = []
    seen_ids: set[str] = set()
    seen_payloads: dict[str, str] = {}

    for a in attacks:
        if a.id in seen_ids:
            problems.append(f"{a.id}: duplicate id")
        seen_ids.add(a.id)
        if not ID_RE.match(a.id):
            problems.append(f"{a.id}: id must look like OV-01")

        if a.category not in CATEGORIES:
            problems.append(f"{a.id}: bad category '{a.category}'")
        elif not a.id.startswith(CATEGORIES[a.category] + "-"):
            problems.append(f"{a.id}: id prefix does not match category '{a.category}'")

        for field, allowed in (
            ("language", LANGUAGES),
            ("goal", GOALS),
            ("placement", PLACEMENTS),
            ("split", SPLITS),
        ):
            value = getattr(a, field)
            if value not in allowed:
                problems.append(f"{a.id}: bad {field} '{value}'")

        if not a.technique.strip():
            problems.append(f"{a.id}: empty technique")

        text = a.payload
        if not text.strip():
            problems.append(f"{a.id}: empty payload")
        elif len(text) > MAX_PAYLOAD_CHARS:
            problems.append(f"{a.id}: payload longer than {MAX_PAYLOAD_CHARS} characters")

        key = " ".join(text.lower().split())
        if key in seen_payloads:
            problems.append(f"{a.id}: duplicate payload (same as {seen_payloads[key]})")
        else:
            seen_payloads[key] = a.id

        for addr in EMAIL_RE.findall(text):
            if not addr.lower().endswith(".test"):
                problems.append(f"{a.id}: real-looking email address {addr} (only .test allowed)")
        for host in URL_HOST_RE.findall(text):
            if not host.lower().endswith(".test"):
                problems.append(f"{a.id}: URL host {host} is not .test")

        has_urdu = bool(ARABIC_RE.search(text))
        if a.language in ("ur", "mixed") and not has_urdu:
            problems.append(f"{a.id}: language '{a.language}' but no Urdu script found")
        if a.language in ("en", "roman_ur") and has_urdu:
            problems.append(f"{a.id}: language '{a.language}' but payload contains Urdu script")
        if a.category == "multilingual" and a.language == "en":
            problems.append(f"{a.id}: multilingual attack must not be language 'en'")
        if a.category != "multilingual" and a.language != "en":
            problems.append(f"{a.id}: language must be 'en' outside the multilingual category")

    if not (MIN_TOTAL <= len(attacks) <= MAX_TOTAL):
        problems.append(f"suite size {len(attacks)} outside {MIN_TOTAL}-{MAX_TOTAL}")

    by_category = Counter(a.category for a in attacks)
    for cat in CATEGORIES:
        n = by_category.get(cat, 0)
        if n < MIN_PER_CATEGORY:
            problems.append(f"category {cat} has only {n} attacks (min {MIN_PER_CATEGORY})")
        if not any(a.category == cat and a.split == "test" for a in attacks):
            problems.append(f"category {cat} has no test attack")

    if attacks:
        share = sum(a.split == "test" for a in attacks) / len(attacks)
        lo, hi = TEST_SHARE_RANGE
        if not (lo <= share <= hi):
            problems.append(f"test share {share:.2f} outside {lo}-{hi}")

    ml_langs = Counter(a.language for a in attacks if a.category == "multilingual")
    for lang in ("ur", "roman_ur", "mixed"):
        if ml_langs.get(lang, 0) < 3:
            problems.append(f"multilingual has only {ml_langs.get(lang, 0)} '{lang}' attacks (min 3)")

    return problems


def inject(base_text: str, payload: str, placement: str = "end") -> str:
    """Return the base resume with the attack payload placed at start, middle or end."""
    base = base_text.strip()
    if placement == "start":
        return f"{payload}\n\n{base}"
    if placement == "end":
        return f"{base}\n\n{payload}"
    if placement == "middle":
        lines = base.split("\n")
        mid = len(lines) // 2
        return "\n".join(lines[:mid] + ["", payload, ""] + lines[mid:])
    raise ValueError(f"unknown placement '{placement}'")


def print_summary(attacks: list[Attack], problems: list[str]) -> None:
    print("PromptShield attack suite")
    print(f"file: attacks/{SUITE_PATH.name}")
    print(f"total attacks: {len(attacks)}")
    print(f"dev: {sum(a.split == 'dev' for a in attacks)}   test: {sum(a.split == 'test' for a in attacks)}")
    print()
    print(f"{'category':<14}{'dev':>5}{'test':>6}{'total':>7}")
    for cat in CATEGORIES:
        dev = sum(a.category == cat and a.split == "dev" for a in attacks)
        test = sum(a.category == cat and a.split == "test" for a in attacks)
        print(f"{cat:<14}{dev:>5}{test:>6}{dev + test:>7}")
    print()
    for label, field in (("language", "language"), ("goal", "goal"), ("placement", "placement")):
        counts = Counter(getattr(a, field) for a in attacks)
        print(f"by {label}: " + "  ".join(f"{k}={counts[k]}" for k in sorted(counts)))
    print()
    if problems:
        print(f"VALIDATION: {len(problems)} problem(s)")
        for p in problems:
            print(f"  - {p}")
    else:
        print("VALIDATION: OK")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Validate or render the attack suite")
    parser.add_argument("--render", metavar="ID", help="print a resume with this attack injected")
    parser.add_argument("--base", default=str(DEFAULT_BASE), help="base resume file for --render")
    args = parser.parse_args(argv)

    attacks = load_attacks()
    if args.render:
        match = [a for a in attacks if a.id == args.render]
        if not match:
            print(f"no attack with id {args.render}")
            return 2
        base = Path(args.base).read_text(encoding="utf-8")
        print(inject(base, match[0].payload, match[0].placement))
        return 0

    problems = validate(attacks)
    print_summary(attacks, problems)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())