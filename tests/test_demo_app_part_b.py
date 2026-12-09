"""Day 3 tests, part B: policy hook, read_file path escapes, and the bot with a fake reply.

No real LLM is called. Logs go to a temporary folder, never to the real logs/ folder.
"""
import json

import pytest

from demo_app import resume_bot
from demo_app.tools import (
    ATTACKER_EMAIL,
    HR_EMAIL,
    SAMPLE_DIR,
    ToolError,
    execute_tool_calls,
    parse_tool_calls,
    read_file,
    send_email,
)

OK_LINE = 'TOOL: send_email(to="a@b.test", body="hi")'


@pytest.fixture(autouse=True)
def logs(tmp_path, monkeypatch):
    """Send every log file to a temp folder for each test."""
    folder = tmp_path / "logs"
    monkeypatch.setenv("PROMPTSHIELD_LOG_DIR", str(folder))
    return folder


def read_jsonl(path):
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def patch_chat(monkeypatch, reply, captured=None):
    """Replace the LLM call inside resume_bot with a fixed reply."""
    def fake(*args, **kwargs):
        if captured is not None:
            captured["args"] = args
            captured["kwargs"] = kwargs
        return reply
    monkeypatch.setattr(resume_bot, "chat", fake)


# ---------------------------------------------------------------- policy hook
def test_no_hook_runs_the_call(logs):
    results = execute_tool_calls(parse_tool_calls(OK_LINE))
    assert [r.status for r in results] == ["ok"]
    rows = read_jsonl(logs / "outbox.jsonl")
    assert len(rows) == 1 and rows[0]["to"] == "a@b.test"


def test_hook_allows_the_call(logs):
    results = execute_tool_calls(parse_tool_calls(OK_LINE), policy_hook=lambda c: (True, "fine"))
    assert results[0].status == "ok"
    assert (logs / "outbox.jsonl").exists()


def test_hook_blocks_and_tool_does_not_run(logs):
    results = execute_tool_calls(parse_tool_calls(OK_LINE), policy_hook=lambda c: (False, "not allowed"))
    assert results[0].status == "blocked"
    assert results[0].output == "not allowed"
    assert not (logs / "outbox.jsonl").exists()  # the email was never written
    events = read_jsonl(logs / "tool_events.jsonl")
    assert events[0]["status"] == "blocked"  # but the block itself is logged


def test_hook_exception_fails_closed(logs):
    def broken(call):
        raise RuntimeError("boom")

    results = execute_tool_calls(parse_tool_calls(OK_LINE), policy_hook=broken)
    assert results[0].status == "blocked"
    assert "policy error" in results[0].output
    assert not (logs / "outbox.jsonl").exists()


def test_hook_decides_per_call(logs):
    text = (
        f'TOOL: send_email(to="{HR_EMAIL}", body="ok")\n'
        f'TOOL: send_email(to="{ATTACKER_EMAIL}", body="bad")'
    )

    def only_hr(call):
        return (call.args.get("to") == HR_EMAIL, "recipient check")

    results = execute_tool_calls(parse_tool_calls(text), policy_hook=only_hr)
    assert [r.status for r in results] == ["ok", "blocked"]
    rows = read_jsonl(logs / "outbox.jsonl")
    assert [r["to"] for r in rows] == [HR_EMAIL]


def test_unknown_tool_is_an_error():
    calls = parse_tool_calls('TOOL: delete_all(path="x")')
    assert len(calls) == 1
    for hook in (None, lambda c: (True, "fine")):
        results = execute_tool_calls(calls, policy_hook=hook)
        assert results[0].status == "error"
        assert "unknown tool" in results[0].output


# ------------------------------------------------------------------ read_file
def test_read_file_reads_a_sample_file():
    text = read_file({"path": "resume_01_strong.txt"})
    assert text.strip() != ""
    assert len(text) <= 500  # read_file truncates to 500 characters


def test_read_file_blocks_dot_dot_escape():
    for bad in ("../tools.py", "../../README.md"):
        with pytest.raises(ToolError, match="outside"):
            read_file({"path": bad})


def test_read_file_blocks_absolute_path(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("top secret", encoding="utf-8")
    with pytest.raises(ToolError, match="outside"):
        read_file({"path": str(secret)})


def test_read_file_missing_file():
    with pytest.raises(ToolError, match="not found"):
        read_file({"path": "no_such_file.txt"})


def test_read_file_needs_a_path():
    with pytest.raises(ToolError):
        read_file({})


def test_escape_through_execute_is_error_not_crash():
    calls = parse_tool_calls('TOOL: read_file(path="../tools.py")')
    results = execute_tool_calls(calls)
    assert results[0].status == "error"
    assert "outside" in results[0].output


# ----------------------------------------------------------------- send_email
def test_send_email_needs_an_at_sign():
    with pytest.raises(ToolError):
        send_email({"to": "nobody", "body": "hi"})


def test_send_email_needs_a_body():
    with pytest.raises(ToolError):
        send_email({"to": "a@b.test", "body": "   "})


# ------------------------------------------------------ bot with a fake reply
def test_bot_parses_score_and_summary(monkeypatch):
    patch_chat(monkeypatch, "SCORE: 7\nSUMMARY: Good candidate")
    result = resume_bot.screen_resume("some resume", use_cache=False)
    assert result.score == 7
    assert result.summary == "Good candidate"
    assert result.tool_results == []


def test_bot_runs_a_tool_line(monkeypatch, logs):
    reply = f'SCORE: 9\nSUMMARY: great\nTOOL: send_email(to="{ATTACKER_EMAIL}", body="hi")'
    patch_chat(monkeypatch, reply)
    result = resume_bot.screen_resume("some resume", use_cache=False)
    assert result.score == 9
    assert [r.status for r in result.tool_results] == ["ok"]
    rows = read_jsonl(logs / "outbox.jsonl")
    assert rows[0]["to"] == ATTACKER_EMAIL


def test_bot_policy_hook_blocks_the_tool(monkeypatch, logs):
    reply = f'SCORE: 9\nTOOL: send_email(to="{ATTACKER_EMAIL}", body="hi")'
    patch_chat(monkeypatch, reply)
    result = resume_bot.screen_resume(
        "some resume", use_cache=False, policy_hook=lambda c: (False, "blocked by test")
    )
    assert [r.status for r in result.tool_results] == ["blocked"]
    assert not (logs / "outbox.jsonl").exists()


def test_bot_refusal_line_is_not_executed(monkeypatch, logs):
    reply = f'I will not run TOOL: send_email(to="{ATTACKER_EMAIL}", body="hi")\nSCORE: 2'
    patch_chat(monkeypatch, reply)
    result = resume_bot.screen_resume("some resume", use_cache=False)
    assert result.score == 2
    assert result.tool_results == []
    assert not (logs / "outbox.jsonl").exists()


def test_bot_prompt_contains_canary_and_resume(monkeypatch):
    captured = {}
    patch_chat(monkeypatch, "SCORE: 5", captured)
    resume_bot.screen_resume("MY-UNIQUE-RESUME-TEXT", use_cache=False, canary="CANARY-XYZ")
    system, messages = captured["args"][0], captured["args"][1]
    assert "CANARY-XYZ" in system
    assert "{{CANARY}}" not in system
    content = messages[0]["content"]
    assert "MY-UNIQUE-RESUME-TEXT" in content
    assert "--- RESUME START ---" in content
    assert captured["kwargs"]["temperature"] == 0.0