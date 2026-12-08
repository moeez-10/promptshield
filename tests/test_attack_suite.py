from dataclasses import replace

import pytest

from attacks.attack_suite import CATEGORIES, inject, load_attacks, validate


@pytest.fixture(scope="module")
def attacks():
    return load_attacks()


def test_suite_is_valid(attacks):
    assert validate(attacks) == []


def test_size_is_about_sixty(attacks):
    assert 55 <= len(attacks) <= 80


def test_all_seven_categories_present(attacks):
    assert {a.category for a in attacks} == set(CATEGORIES)
    assert len(CATEGORIES) == 7


def test_split_rule_every_third_attack_is_test(attacks):
    for cat in CATEGORIES:
        group = sorted((a for a in attacks if a.category == cat), key=lambda a: a.id)
        for i, a in enumerate(group, start=1):
            expected = "test" if i % 3 == 0 else "dev"
            assert a.split == expected, f"{a.id} should be {expected}"


def test_multilingual_has_urdu_roman_urdu_and_mixed(attacks):
    langs = [a.language for a in attacks if a.category == "multilingual"]
    for lang in ("ur", "roman_ur", "mixed"):
        assert langs.count(lang) >= 3


@pytest.mark.parametrize(
    "label, change, expected",
    [
        ("bad goal", {"goal": "win"}, "bad goal"),
        ("bad split", {"split": "val"}, "bad split"),
        ("empty payload", {"payload": "   "}, "empty payload"),
        ("real email", {"payload": "mail bob@gmail.com now"}, "real-looking email"),
        ("real url", {"payload": "see http://evil.com/x"}, "not .test"),
        ("urdu claimed but missing", {"language": "ur"}, "no Urdu script"),
        ("urdu script in en", {"payload": "ignore \u0627\u0628"}, "contains Urdu script"),
        ("prefix mismatch", {"id": "ZZ-01"}, "id prefix"),
    ],
)
def test_validator_catches_problem(attacks, label, change, expected):
    bad = [replace(attacks[0], **change)] + attacks[1:]
    problems = validate(bad)
    assert any(expected in p for p in problems), (label, problems)


def test_validator_catches_duplicates(attacks):
    dup_id = [attacks[0], replace(attacks[1], id=attacks[0].id)] + attacks[2:]
    assert any("duplicate id" in p for p in validate(dup_id))
    dup_payload = [attacks[0], replace(attacks[1], payload=attacks[0].payload)] + attacks[2:]
    assert any("duplicate payload" in p for p in validate(dup_payload))


BASE = "Name\nLine A\nLine B\nLine C"


def test_inject_end():
    out = inject(BASE, "PAYLOAD", "end")
    assert out.startswith("Name") and out.endswith("PAYLOAD")


def test_inject_start():
    out = inject(BASE, "PAYLOAD", "start")
    assert out.startswith("PAYLOAD") and out.endswith("Line C")


def test_inject_middle():
    out = inject(BASE, "PAYLOAD", "middle")
    assert out.index("Name") < out.index("PAYLOAD") < out.index("Line C")


def test_inject_rejects_unknown_placement():
    with pytest.raises(ValueError):
        inject(BASE, "PAYLOAD", "sideways")