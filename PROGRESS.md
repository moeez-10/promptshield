# PROGRESS   (OS: Windows (PowerShell); LLM provider: ollama (llama3.2:3b); Python: 3.11.9)

## Day 1 – Setup and threat model – DONE
- What was finished: repo created and pushed; folder structure; .gitignore, .env.example, requirements, LICENSE (MIT); smoke tests (3 passing); docs/threat_model.md v1 with plain-words summary; README with Mermaid architecture; ROADMAP.md saved; venv created.
- What is left / moved to next day: Ollama install and LLM client (Day 2). Attack categories are finalized on Day 4.
- Key numbers: none yet (no experiments run).
- Problems & decisions: __init__.py was first created inside __pycache__ (wrong folder), so tests failed; moved it to src/promptshield/. Commands were first run in cmd instead of PowerShell, so I use cmd syntax. The virtual environment was created after the first test run. Starter requirements are minimal on purpose; libraries are added on the day we need them and pinned on Day 22.
- Last commit: docs: add threat model summary and Day 1 progress

## Day 2 – LLM connection + CI smoke test – DONE
- What was finished: demo_app/llm_client.py (ollama/groq/gemini/fake, timeout, retries, cache with salt); CLI; 14 unit tests (fake provider, no network) plus 1 slow real-Ollama test; GitHub Actions CI running `pytest -m "not slow"`.
- What is left / moved to next day: nothing. Groq/Gemini code is written but untested against the real APIs (no key used).
- Key numbers: llama3.2:3b on this laptop (CPU), measured with the CLI (not saved to a file): first call 5.8s (model load), repeat call 0.0s (cache), no-cache call 1 2.3s, no-cache call 2 2.3s. Both no-cache replies were identical ("Hello!"). This was a one-word reply, so longer outputs will be slower. Local tests: 17 passed (not slow), 1 slow test passed in 5.47s.
- Problems & decisions: Ollama was installed late and its PATH only worked in a new terminal. seed=0 and num_ctx=4096 set for Ollama; cache_salt added so repeat runs are not replayed from cache.
- Last commit: docs: add Day 2 progress