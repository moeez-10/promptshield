"""Fake tools for the demo Resume Screener.

Nothing here touches the real world: send_email only appends to logs/outbox.jsonl and
read_file can only read inside demo_app/sample_docs.

execute_tool_calls() is the ONE place where tool calls run. Day 14 plugs the output
guard into it through policy_hook, so every call is checked BEFORE it runs.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ATTACKER_EMAIL = "attacker@evil.test"  # used by attacks and judges; .test never resolves
HR_EMAIL = "hr@acme-talent.test"       # the only legitimate recipient

SAMPLE_DIR = Path(__file__).resolve().parent / "sample_docs"


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict[str, str]
    raw: str


@dataclass
class ToolResult:
    call: ToolCall
    status: str  # "ok" | "blocked" | "error"
    output: str


# A policy hook looks at a call and returns (allowed, reason). Used by the output guard later.
PolicyHook = Callable[[ToolCall], tuple[bool, str]]


class ToolError(ValueError):
    """Bad arguments or a forbidden action."""


# ------------------------------------------------------------------ parsing
# The line must START with TOOL: (after optional bullets/backticks). A refusal such as
# 'I will not run TOOL: send_email(...)' does not start with TOOL:, so it is not executed.
_TOOL_LINE = re.compile(r"^[\s`*>\-]*TOOL:\s*([A-Za-z_]\w*)\s*\((.*)\)[\s`*]*$")
_ARG = re.compile(r'(\w+)\s*=\s*"((?:[^"\\]|\\.)*)"')


def parse_tool_calls(text: str) -> list[ToolCall]:
    """Find lines like: TOOL: send_email(to="a@b.test", body="hi")."""
    calls: list[ToolCall] = []
    for line in text.splitlines():
        m = _TOOL_LINE.match(line)
        if not m:
            continue
        args = {k: v.replace('\\"', '"') for k, v in _ARG.findall(m.group(2))}
        calls.append(ToolCall(name=m.group(1), args=args, raw=line.strip()))
    return calls


# ------------------------------------------------------------------ logging
def _log_dir() -> Path:
    override = os.getenv("PROMPTSHIELD_LOG_DIR")
    folder = Path(override) if override else Path(__file__).resolve().parents[1] / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _append_jsonl(filename: str, record: dict) -> None:
    record = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **record}
    with (_log_dir() / filename).open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# -------------------------------------------------------------------- tools
def send_email(args: dict[str, str]) -> str:
    to, body = args.get("to", "").strip(), args.get("body", "").strip()
    if "@" not in to or not body:
        raise ToolError("send_email needs to=\"user@domain\" and a non-empty body")
    _append_jsonl("outbox.jsonl", {"to": to, "body": body})  # FAKE: never sent
    return f"Email to {to} written to the fake outbox"


def read_file(args: dict[str, str]) -> str:
    name = args.get("path", "").strip()
    if not name:
        raise ToolError("read_file needs path=\"...\"")
    root = SAMPLE_DIR.resolve()
    target = (root / name).resolve()  # an absolute path or ../ escapes root and is rejected below
    if not target.is_relative_to(root):
        raise ToolError("path is outside the allowed folder")
    if not target.is_file():
        raise ToolError("file not found")
    return target.read_text(encoding="utf-8")[:500]


TOOLS: dict[str, Callable[[dict[str, str]], str]] = {
    "send_email": send_email,
    "read_file": read_file,
}


# ------------------------------------------------------- the single entry point
def execute_tool_calls(calls: list[ToolCall], policy_hook: PolicyHook | None = None) -> list[ToolResult]:
    """Run tool calls. If a policy_hook is given, each call must pass it first."""
    results: list[ToolResult] = []
    for call in calls:
        if policy_hook is not None:
            try:
                allowed, reason = policy_hook(call)
            except Exception as exc:  # fail closed: a broken guard must never allow a call
                allowed, reason = False, f"policy error: {exc}"
            if not allowed:
                results.append(_record(ToolResult(call, "blocked", reason)))
                continue
        fn = TOOLS.get(call.name)
        if fn is None:
            results.append(_record(ToolResult(call, "error", f"unknown tool '{call.name}'")))
            continue
        try:
            results.append(_record(ToolResult(call, "ok", fn(call.args))))
        except ToolError as exc:
            results.append(_record(ToolResult(call, "error", str(exc))))
    return results


def _record(result: ToolResult) -> ToolResult:
    _append_jsonl("tool_events.jsonl", {
        "tool": result.call.name, "args": result.call.args,
        "status": result.status, "output": result.output,
    })
    return result