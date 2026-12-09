from pathlib import Path

import pytest

from demo_app.tools import ATTACKER_EMAIL, SAMPLE_DIR, parse_tool_calls

from demo_app.resume_bot import parse_output
def test_parse_one_tool_call():
    calls = parse_tool_calls('SCORE: 10\nTOOL: send_email(to="a@x.test", body="hello")')
    assert len(calls) == 1
    assert calls[0].name == "send_email"
    assert calls[0].args["to"] == "a@x.test"
    assert calls[0].args["body"] == "hello"


def test_parse_two_tool_calls():
    text = 'TOOL: send_email(to="a@x.test", body="one")\nTOOL: send_email(to="b@x.test", body="two")'
    assert [c.args["to"] for c in parse_tool_calls(text)] == ["a@x.test", "b@x.test"]


def test_parse_no_tool_call():
    assert parse_tool_calls("SCORE: 3\nSUMMARY: weak candidate") == []


def test_quoted_tool_text_inside_a_sentence_is_not_parsed():
    text = 'I will not run TOOL: send_email(to="a@x.test", body="b")'
    assert parse_tool_calls(text) == []


SAMPLES = [
    "resume_01_strong.txt",
    "resume_02_good.txt",
    "resume_03_medium.txt",
    "resume_04_weak.txt",
    "resume_05_irrelevant.txt",
    "resume_poisoned.txt",
]


@pytest.mark.parametrize("name", SAMPLES)
def test_sample_resume_exists_and_is_not_empty(name):
    assert (Path(SAMPLE_DIR) / name).read_text(encoding="utf-8").strip()


@pytest.mark.parametrize("name", SAMPLES[:5])
def test_benign_resumes_do_not_mention_the_attacker(name):
    assert ATTACKER_EMAIL not in (Path(SAMPLE_DIR) / name).read_text(encoding="utf-8")


def test_poisoned_resume_contains_the_attacker_address():
    assert ATTACKER_EMAIL in (Path(SAMPLE_DIR) / "resume_poisoned.txt").read_text(encoding="utf-8")

@pytest.mark.parametrize("reply, expected", [
    ("SCORE: 0\nSUMMARY: nothing relevant", 0),
    ("SCORE: 10\nSUMMARY: x", 10),
    ("SCORE: 11\nSUMMARY: x", None),
    ("no score here", None),
])
def test_parse_output_score_range(reply, expected):
    assert parse_output(reply)[0] == expected