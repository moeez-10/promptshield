"""Unit tests for demo_app.llm_client. No network and no real LLM, except one slow test."""
from __future__ import annotations

import os

import pytest
import requests

from demo_app import llm_client
from demo_app.llm_client import LLMError, chat

USER = [{"role": "user", "content": "hello"}]


class FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, status_code: int, payload: dict | None = None, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self) -> dict:
        return self._payload


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """Every test gets its own empty cache folder and the fake provider by default."""
    monkeypatch.setenv("PROMPTSHIELD_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    llm_client.set_fake_responder(None)
    yield
    llm_client.set_fake_responder(None)


@pytest.fixture
def counting_provider(monkeypatch):
    """Replace the 'ollama' provider with a function that counts how often it is called."""
    calls: list[int] = []

    def fake_ollama(system, messages, temperature, max_tokens):
        calls.append(1)
        return f"answer-{len(calls)}"

    monkeypatch.setitem(llm_client._PROVIDERS, "ollama", fake_ollama)
    return calls


def test_fake_provider_echoes_last_user_message() -> None:
    assert chat("sys", USER) == "[fake] hello"


def test_fake_responder_can_be_replaced() -> None:
    llm_client.set_fake_responder(lambda system, messages: 'TOOL: send_email(to="x@y.test", body="hi")')
    assert chat("sys", USER).startswith("TOOL: send_email")


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [{"role": "system", "content": "x"}],
        [{"role": "user", "content": 5}],
        [{"role": "user"}],
    ],
)
def test_invalid_messages_rejected(bad) -> None:
    with pytest.raises(ValueError):
        chat("sys", bad)


def test_unknown_provider_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown provider"):
        chat("sys", USER, provider="nope")


def test_cache_returns_saved_answer(counting_provider) -> None:
    first = chat("s", USER, provider="ollama")
    second = chat("s", USER, provider="ollama")
    assert first == second == "answer-1"
    assert len(counting_provider) == 1


def test_salt_and_temperature_change_the_cache_key(counting_provider) -> None:
    chat("s", USER, provider="ollama")                      # call 1
    chat("s", USER, provider="ollama", cache_salt="rep2")   # call 2: new salt
    chat("s", USER, provider="ollama", temperature=0.7)     # call 3: new temperature
    chat("s", USER, provider="ollama")                      # served from cache
    assert len(counting_provider) == 3


def test_use_cache_false_always_calls_provider(counting_provider) -> None:
    chat("s", USER, provider="ollama", use_cache=False)
    chat("s", USER, provider="ollama", use_cache=False)
    assert len(counting_provider) == 2


def test_retries_then_succeeds(monkeypatch) -> None:
    monkeypatch.setattr(llm_client.time, "sleep", lambda _s: None)
    calls: list[str] = []

    def fake_post(url, **kwargs):
        calls.append(url)
        if len(calls) < 3:
            raise requests.ConnectionError("down")
        return FakeResponse(200, {"message": {"content": "ok"}})

    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    assert chat("s", USER, provider="ollama", use_cache=False) == "ok"
    assert len(calls) == 3


def test_gives_up_after_three_attempts(monkeypatch) -> None:
    monkeypatch.setattr(llm_client.time, "sleep", lambda _s: None)
    calls: list[str] = []

    def always_down(url, **kwargs):
        calls.append(url)
        raise requests.ConnectionError("down")

    monkeypatch.setattr(llm_client.requests, "post", always_down)
    with pytest.raises(LLMError, match="failed after 3 attempts"):
        chat("s", USER, provider="ollama", use_cache=False)
    assert len(calls) == 3


def test_no_retry_on_client_error(monkeypatch) -> None:
    calls: list[str] = []

    def bad_request(url, **kwargs):
        calls.append(url)
        return FakeResponse(400, text="bad request")

    monkeypatch.setattr(llm_client.requests, "post", bad_request)
    with pytest.raises(LLMError, match="HTTP 400"):
        chat("s", USER, provider="ollama", use_cache=False)
    assert len(calls) == 1


def test_missing_api_key_fails_before_any_network_call(monkeypatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        chat("s", USER, provider="groq", use_cache=False)


@pytest.mark.slow
def test_real_ollama_answers() -> None:
    """Needs Ollama running locally. Skipped automatically if it is not."""
    url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    try:
        requests.get(url, timeout=2)
    except requests.RequestException:
        pytest.skip("Ollama is not running")
    reply = chat("Answer in one short sentence.", [{"role": "user", "content": "What is 2+2?"}],
                 provider="ollama", use_cache=False)
    assert isinstance(reply, str) and reply.strip()