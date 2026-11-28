# PROGRESS   (OS: Windows (cmd); LLM provider: not set yet; Python: 3.11.9)

## Day 1 – Setup and threat model – DONE
- What was finished: repo created and pushed; folder structure; .gitignore, .env.example, requirements, LICENSE (MIT); smoke tests (3 passing); docs/threat_model.md v1 with plain-words summary; README with Mermaid architecture; ROADMAP.md saved; venv created.
- What is left / moved to next day: Ollama install and LLM client (Day 2). Attack categories are finalized on Day 4.
- Key numbers: none yet (no experiments run).
- Problems & decisions: __init__.py was first created inside __pycache__ (wrong folder), so tests failed; moved it to src/promptshield/. Commands were first run in cmd instead of PowerShell, so I use cmd syntax. The virtual environment was created after the first test run. Starter requirements are minimal on purpose; libraries are added on the day we need them and pinned on Day 22.
- Last commit: docs: add threat model summary and Day 1 progress