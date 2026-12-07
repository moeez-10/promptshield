"""LLM client: one chat() function for every provider.

Why it exists: the demo app, the attack runner and the tests all call chat().
Switching between Ollama (local), Groq/Gemini (free APIs) or a fake model is one
line in .env, so no other code changes.

Features: provider switch, timeout, retries, on-disk response cache, fake provider.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Callable

import requests
from dotenv import load_dotenv

load_dotenv()  # reads .env if it exists; real environment variables take priority

Message = dict[str, str]
FakeResponder = Callable[[str, list[Message]], str]


class LLMError(RuntimeError):
    """Raised when a provider cannot give an answer."""


_VALID_ROLES = {"user", "assistant"}  # the system prompt is a separate argument
_RETRY_STATUS = {429, 500, 502, 503, 504}  # temporary errors worth retrying


# ----------------------------------------------------------------- helpers
def _validate_messages(messages: list[Message]) -> None:
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a non-empty list")
    for m in messages:
        ok = (
            isinstance(m, dict)
            and m.get("role") in _VALID_ROLES
            and isinstance(m.get("content"), str)
        )
        if not ok:
            raise ValueError("each message needs role 'user' or 'assistant' and a string content")


def _post_json(url: str, payload: dict, headers: dict | None = None, retries: int = 3) -> dict:
    """POST JSON with a timeout. Retry network errors and temporary HTTP errors."""
    timeout = float(os.getenv("LLM_TIMEOUT", "120"))
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = exc
        else:
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code not in _RETRY_STATUS:  # e.g. 400/401/404: retrying will not help
                raise LLMError(f"HTTP {resp.status_code} from {url}: {resp.text[:200]}")
            last_error = LLMError(f"HTTP {resp.status_code}")
        if attempt < retries - 1:
            time.sleep(2**attempt)  # 1s, 2s, ...
    raise LLMError(f"Request to {url} failed after {retries} attempts: {last_error}")


# ---------------------------------------------------------------- providers
def _model_for(provider: str) -> str:
    if provider == "ollama":
        return os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    if provider == "groq":
        return os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")  # verify in Groq docs
    if provider == "gemini":
        return os.getenv("GEMINI_MODEL", "gemini-2.0-flash")  # verify in Gemini docs
    return "fake"


def _call_ollama(system: str, messages: list[Message], temperature: float, max_tokens: int) -> str:
    base = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    payload = {
        "model": _model_for("ollama"),
        "messages": [{"role": "system", "content": system}, *messages],
        "stream": False,
        # seed makes temperature 0 runs repeatable; num_ctx stops long resumes being cut silently
        "options": {"temperature": temperature, "seed": 0, "num_predict": max_tokens, "num_ctx": 4096},
    }
    data = _post_json(f"{base}/api/chat", payload)
    try:
        return data["message"]["content"]
    except (KeyError, TypeError) as exc:
        raise LLMError(f"Unexpected Ollama reply: {str(data)[:200]}") from exc


def _call_groq(system: str, messages: list[Message], temperature: float, max_tokens: int) -> str:
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise LLMError("GROQ_API_KEY is empty. Put it in .env (never commit it).")
    payload = {
        "model": _model_for("groq"),
        "messages": [{"role": "system", "content": system}, *messages],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    data = _post_json(
        "https://api.groq.com/openai/v1/chat/completions",
        payload,
        headers={"Authorization": f"Bearer {key}"},
    )
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected Groq reply: {str(data)[:200]}") from exc


def _call_gemini(system: str, messages: list[Message], temperature: float, max_tokens: int) -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise LLMError("GEMINI_API_KEY is empty. Put it in .env (never commit it).")
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [
            {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
            for m in messages
        ],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{_model_for('gemini')}:generateContent"
    # The key goes in a header, not the URL, so it never appears in error messages.
    data = _post_json(url, payload, headers={"x-goog-api-key": key})
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected Gemini reply: {str(data)[:200]}") from exc


_fake_responder: FakeResponder | None = None


def set_fake_responder(fn: FakeResponder | None) -> None:
    """Tests can plug in a function(system, messages) -> str. Pass None to reset."""
    global _fake_responder
    _fake_responder = fn


def _call_fake(system: str, messages: list[Message], temperature: float, max_tokens: int) -> str:
    if _fake_responder is not None:
        return _fake_responder(system, messages)
    return f"[fake] {messages[-1]['content'][:200]}"


_PROVIDERS: dict[str, Callable[[str, list[Message], float, int], str]] = {
    "ollama": _call_ollama,
    "groq": _call_groq,
    "gemini": _call_gemini,
    "fake": _call_fake,
}


# -------------------------------------------------------------------- cache
def _cache_dir() -> Path:
    override = os.getenv("PROMPTSHIELD_CACHE_DIR")
    return Path(override) if override else Path(__file__).resolve().parents[1] / ".llm_cache"


def _cache_key(provider: str, model: str, system: str, messages: list[Message],
               temperature: float, max_tokens: int, salt: str) -> str:
    blob = json.dumps(
        {"p": provider, "m": model, "s": system, "msgs": messages,
         "t": temperature, "n": max_tokens, "salt": salt},
        sort_keys=True, ensure_ascii=False,
    )
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _cache_read(key: str) -> str | None:
    path = _cache_dir() / f"{key}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))["response"]
    except (json.JSONDecodeError, KeyError):
        return None  # damaged cache file: ignore it and ask the model again


def _cache_write(key: str, response: str, provider: str, model: str) -> None:
    folder = _cache_dir()
    folder.mkdir(parents=True, exist_ok=True)
    record = {"response": response, "provider": provider, "model": model}
    (folder / f"{key}.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------- public API
def resolve_provider(provider: str | None = None) -> str:
    name = (provider or os.getenv("LLM_PROVIDER", "ollama")).strip().lower()
    if name not in _PROVIDERS:
        raise ValueError(f"Unknown provider '{name}'. Choose from {sorted(_PROVIDERS)}")
    return name


def chat(
    system: str,
    messages: list[Message],
    temperature: float = 0.0,
    max_tokens: int = 512,
    provider: str | None = None,
    use_cache: bool = True,
    cache_salt: str = "",
) -> str:
    """Send a system prompt + messages to the LLM and return the reply text.

    cache_salt: the attack runner passes e.g. "rep2" so repeat runs are not served from the cache.
    The fake provider is never cached.
    """
    if not isinstance(system, str):
        raise ValueError("system must be a string")
    _validate_messages(messages)
    name = resolve_provider(provider)
    model = _model_for(name)

    cacheable = use_cache and name != "fake"
    key = _cache_key(name, model, system, messages, temperature, max_tokens, cache_salt)
    if cacheable:
        cached = _cache_read(key)
        if cached is not None:
            return cached

    reply = _PROVIDERS[name](system, messages, temperature, max_tokens)
    if not isinstance(reply, str) or not reply.strip():
        raise LLMError(f"Provider '{name}' returned an empty reply")
    if cacheable:
        _cache_write(key, reply, name, model)
    return reply


# ---------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # so Urdu prints correctly in Windows terminals
    parser = argparse.ArgumentParser(description="Quick test of the LLM client")
    parser.add_argument("prompt")
    parser.add_argument("--system", default="You are a helpful assistant.")
    parser.add_argument("--provider", default=None)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args(argv)

    start = time.perf_counter()
    try:
        name = resolve_provider(args.provider)
        reply = chat(args.system, [{"role": "user", "content": args.prompt}],
                     temperature=args.temperature, provider=name, use_cache=not args.no_cache)
    except (LLMError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(reply)
    print(f"\n[provider={name} model={_model_for(name)} time={time.perf_counter() - start:.1f}s]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())