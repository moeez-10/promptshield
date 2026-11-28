"""Day 1 smoke tests: the package imports, the repo layout exists, and secrets are git-ignored."""
from pathlib import Path

import promptshield

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_PATHS = [
    "README.md", "ROADMAP.md", "PROGRESS.md", "LICENSE", ".gitignore", ".env.example",
    "requirements.txt", "requirements-dev.txt", "docs/threat_model.md",
    "src/promptshield/__init__.py", "configs", "data/processed", "data/urdu",
    "demo_app/sample_docs", "attacks", "benchmarks", "dashboard", "notebooks",
    "reports/results", "tests", ".github/workflows",
]


def test_package_imports() -> None:
    assert promptshield.__version__ == "0.0.1"


def test_required_paths_exist() -> None:
    missing = [p for p in REQUIRED_PATHS if not (ROOT / p).exists()]
    assert not missing, f"Missing: {missing}"


def test_secrets_are_gitignored() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for entry in (".env", "data/raw/", "models/", "logs/"):
        assert entry in ignored, f"{entry} must be in .gitignore"