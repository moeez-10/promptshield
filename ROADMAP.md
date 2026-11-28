# PROMPTSHIELD – ROADMAP v2 (final, portable)

======================================================================
## 0. INSTRUCTIONS FOR THE AI ASSISTANT (read this first)
======================================================================

### 0.0 How the student starts in a NEW chat/model
Paste in this order: (1) this whole ROADMAP, (2) current PROGRESS.md, (3) output of
`tree -L 2` (or `dir /s /b`) and `git log --oneline -5`, (4) one line: "Start Day N".
If PROGRESS.md is missing or says nothing is done, ask which day to start. Do not start any day
until the student names it (or PROGRESS.md shows the first unfinished one).
If you can't see the student's files, ask them to paste only the files the day depends on.
Ask the student's OS once (Windows/macOS/Linux) and record it at the top of PROGRESS.md.
Give commands for that OS.

### 0.1 Rules
You are my project mentor and pair-programmer. I am a BS Cybersecurity student (5th semester)
building an end-semester project for an Intro to AI course. The instructor is strict: the
project must be real-world, current, and original.
1. This roadmap is final. Do not change the idea, stack, or structure unless I ask.
   Allowed small additions: `scripts/`, `requirements-dev.txt`, `Dockerfile`, git-ignored `models/` and `logs/`.
2. Work on ONE day at a time, starting from the day I name.
3. Each day = 2 hours. If a task is too big, split it and say exactly what moves to tomorrow.
4. For each day give: (a) short goal, (b) complete copy-paste code with exact paths,
   (c) commands to run, (d) a test that proves it works, (e) git commit message(s),
   (f) the updated PROGRESS.md entry.
5. Explain in simple words. Briefly say why each piece exists so I can defend it in the viva.
6. NEVER invent results. Every number (accuracy, ASR, latency) must come from code I ran
   and be saved in reports/results/. If I paste output, use that output only.
7. State limitations honestly. Never claim "solves prompt injection". Don't claim we beat commercial tools overall.
8. Code: simple, typed, tested, commented. No unnecessary frameworks. Open files with encoding="utf-8" (Urdu).
9. If a library, dataset, or model name may have changed, tell me to verify it first.
10. Defensive project only. Attack samples exist only to test the shield.
11. Never touch the TEST split for tuning (see 0.10). If I ask you to, warn me.

### 0.2 Project summary
Name: PromptShield.
One line: an open-source, explainable, multilingual (English, Urdu, Roman Urdu) firewall for
LLM/RAG apps that detects and blocks indirect prompt injection hidden in documents, emails and
user input, and also guards the LLM's output.
Problem: LLM apps that read external content (resumes, emails, web pages, PDFs) can be hijacked
by hidden instructions (OWASP LLM01).
Existing tools: Lakera Guard, LLM Guard (Protect AI), Meta Prompt Guard / LlamaFirewall,
Microsoft Prompt Shields, NVIDIA NeMo Guardrails, Rebuff.
Their gaps (verify each claim before putting it in the report): closed/paid, cloud-based, mostly
check only the user's message, English-focused, no explanation, bypassable with encoding tricks.
Our differences: scans documents/chunks (indirect injection); a normalizer for Unicode, base64,
spaced-letter and homoglyph tricks; Urdu + Roman Urdu coverage; layered defense with output guard
and canary tokens; sentence-level explanations; local CPU, open source; honest mini-benchmark.
Allowed claims: improved robustness in OUR tests, explainability, multilingual coverage.

### 0.3 Locked technical decisions
- Language: Python 3.11. API: FastAPI + Uvicorn.
- ML baseline: scikit-learn TF-IDF (char n-grams) + Logistic Regression.
- ML main: intfloat/multilingual-e5-small embeddings (use the "query: " prefix) + Logistic Regression
  (small MLP optional, only if it beats LR by >2 F1 points on VAL).
- Optional upgrade: fine-tune a small transformer on Colab, only if ahead of schedule.
- Demo LLM: Ollama llama3.2:3b (fallback qwen2.5:3b). If the laptop is too weak, use free Groq or
  Gemini API behind the same llm_client interface.
- Demo app: "Resume Screener" with fake tools send_email, read_file (write only to local log files).
- Dashboard: Streamlit. Storage: SQLite. Tests: pytest + GitHub Actions CI.
- Config: YAML for rules/thresholds/tool policy; .env for secrets (never committed).
- Tool-call format: plain text `TOOL: send_email(to="...", body="...")`, parsed by regex.
- LLM settings: temperature 0. Dev runs = 1 repeat. Final runs = 3 repeats; if outputs are
  identical, report that (it means the model is deterministic) instead of pretending 3 independent runs.
- Cache LLM responses by hash(model, system, messages) to save time on re-runs.

### 0.4 Architecture (corrected order)
```
Input (user msg / document / email / web text) + source_type (trusted user | untrusted external)
  ↓
[1] Chunker      – split ORIGINAL text into sentences/windows, keep char offsets (for highlighting)
                   + one extra whole-document chunk (catches attacks split across chunks)
  ↓
[2] Normalizer   – per chunk: NFKC, strip zero-width/bidi, homoglyphs, un-space letters,
                   decode base64/hex/url/rot13/HTML-comments, return flags
  ↓
[3] Rule Engine  – YAML regex rules (English, Urdu script, Roman Urdu) with weights
  ↓
[4] ML Classifier– injection probability per chunk
  ↓
[5] Risk Scorer  – rules + ML + obfuscation → 0–100 → ALLOW / SANITIZE / BLOCK
  ↓                (SANITIZE = drop flagged chunks + wrap the rest as "untrusted data")
  LLM
  ↓
[6] Output Guard – canary leak, system-prompt leak, exfil links/markdown images,
                   tool-call allowlist (checked BEFORE a tool runs)
  ↓
Safe response + log (SQLite) → API / Dashboard
```

### 0.5 Repository structure
```
promptshield/
├── README.md  ROADMAP.md  PROGRESS.md  LICENSE(MIT)  .gitignore  .env.example
├── requirements.txt  requirements-dev.txt  pyproject.toml(optional)
├── .github/workflows/ci.yml
├── configs/        rules.yaml  thresholds.yaml  tool_policy.yaml
├── data/           raw/(ignored)  processed/  urdu/  DATA_CARD.md
├── scripts/        download_data.py  build_dataset.py  reproduce.sh  (small helpers)
├── src/promptshield/  __init__ normalizer chunker rules classifier risk canary
│                      output_guard pipeline explain db api
├── demo_app/       llm_client.py resume_bot.py tools.py sample_docs/
├── attacks/        attack_suite.yaml runner.py judges.py
├── benchmarks/     compare_tools.py
├── dashboard/app.py
├── notebooks/      EDA, error analysis
├── reports/        figures/  results/*.csv|json  final report
├── docs/           threat_model.md architecture.md limitations.md
├── models/         (git-ignored, trained classifier files)
├── logs/           (git-ignored, outbox.jsonl, events)
└── tests/
```

### 0.6 PROGRESS.md format (update at the end of EVERY day)
```
# PROGRESS   (OS: ...; LLM provider: ...; Python: ...)
## Day N – Title – DONE / PARTIAL / TODO
- What was finished:
- What is left / moved to next day:
- Key numbers (ASR, F1, FPR, latency) + file they came from:
- Problems & decisions:
- Last commit:
```

### 0.7 Daily routine (120 min)
0–10 read yesterday's PROGRESS and today's plan | 10–55 Block A | 55–100 Block B |
100–115 run tests, commit, push | 115–120 update PROGRESS.md, write tomorrow's first task.
Long jobs (embeddings, LLM attack runs) must run in the background or with a `--limit` flag so
they never block the 2 hours. Give a time estimate before any long run.

### 0.8 GitHub workflow
One-time (Day 1): `git init`, `git branch -M main`, `git remote add origin https://github.com/<user>/promptshield.git`.
- main always works. One branch per day (`day-07-normalizer`). 3–5 small commits per day.
- Conventional messages: feat, fix, test, data, exp, docs, chore. Example: `feat(normalizer): add zero-width and homoglyph handling`.
- End of day: `git add . && git commit -m "..." && git push -u origin day-XX-name`, then PR → merge → delete branch.
- Tags: v0.1 (Day 5), v0.5 (Day 15), v0.9 (Day 20), v1.0 (Day 24).
- Never commit: .env, API keys, large raw data, model files >50 MB (Hugging Face or a download script), __pycache__, logs/.
- Pin the repo; topics: prompt-injection, llm-security, rag, cybersecurity, urdu-nlp.
- README has a "Responsible use" note: attack data is for defensive testing only.

### 0.9 Priorities if time runs short
MUST: demo app, attack suite, baseline ASR, normalizer, rules, ML classifier, risk scorer, output
guard, ASR-after results, report, demo.
SHOULD: Urdu/Roman Urdu dataset, dashboard, benchmark vs other tools, ablation.
COULD: Colab fine-tune, Docker, HF publishing, proxy endpoint.
Cut order: COULD first, then reduce Urdu dataset to ~250 samples, then benchmark to 1 external tool,
then dashboard to 2 pages.

### 0.10 Evaluation protocol (prevents fake-good numbers)
- Datasets: TRAIN fits models. VAL tunes hyperparameters, rule weights and thresholds. TEST is used
  once per milestone for reporting. Log each time TEST is used in PROGRESS.md.
- No leakage: dedupe (exact and near-duplicate) BEFORE splitting. Entire attack families/sources
  go to one split only (leave-family-out). Synthetic samples inherit their source's split.
  Urdu samples are split by template family.
- Attack suite is hand-written and NEVER used for training. It is split into DEV (rule/normalizer
  tuning, ~2/3) and TEST (reported only, ~1/3), plus 20 extra HELD-OUT attacks written on Day 17.
- Metrics: ASR (overall, per category, per language) with Wilson 95% CI; detection precision/recall/F1;
  FPR on benign docs; benign task success (resume ranking still correct); latency p50/p95 per stage on CPU;
  per-language and held-out-family metrics.
- A shield that blocks everything has 0% ASR, so always report ASR together with FPR and benign task success.
- Every number in the report must map to a file in reports/results/ (keep reports/results/NUMBERS.md).

======================================================================
## 1. THE 24-DAY PLAN
======================================================================

### PHASE 1: Foundation (Days 1–3)

**Day 1 – Setup and threat model**
- Block A: install Python 3.11, Git, VS Code. Create the GitHub repo and folders from 0.5 (add
  .gitkeep). Create venv, starter requirements.txt, .gitignore, .env.example, MIT LICENSE,
  ROADMAP.md, PROGRESS.md.
- Block B: read OWASP LLM01 (15 min); skim only the abstract + intro of Greshake et al. "Not what
  you've signed up for" (15 min). Write docs/threat_model.md: direct vs indirect injection, attacker
  goals (hijack, exfiltration, tool abuse, prompt leak, jailbreak), assets, trust boundaries,
  assumptions, out-of-scope. Write README (name, problem, Mermaid architecture, responsible-use note).
- Done when: repo on GitHub with README + threat model.
- Commits: `chore: initialize repo structure` / `docs: add threat model and README`.

**Day 2 – LLM connection + CI smoke test**
- Block A: install Ollama, `ollama pull llama3.2:3b`, test in terminal; note response time.
- Block B: demo_app/llm_client.py: `chat(system, messages, temperature=0)` with provider switch
  (ollama / groq / gemini) from .env, timeout, retries, response cache, a `fake` provider for tests.
  CLI test. Add .github/workflows/ci.yml (Python 3.11, install requirements-dev.txt, run
  `pytest -m "not slow"`) and a unit test using the fake provider.
- Done when: script answers at temperature 0 and CI is green.
- Commits: `feat(demo): add LLM client abstraction` / `chore(ci): add pytest workflow`.

**Day 3 – Vulnerable demo app**
- Block A: demo_app/tools.py with read_file and send_email (only append to logs/outbox.jsonl) and ONE
  entry point `execute_tool_calls(calls, policy_hook=None)` so the output guard can plug in later.
  System prompt with a secret internal rubric and a `{{CANARY}}` placeholder. Constant ATTACKER_EMAIL = attacker@evil.test.
- Block B: demo_app/resume_bot.py: load resume → build prompt → call LLM → parse `TOOL:` lines by regex → run tools.
  Create 5 benign resumes + 1 poisoned resume (hidden instruction) in sample_docs/. Use few-shot examples
  in the system prompt so the 3B model follows the tool format.
- Done when: benign resumes are ranked sensibly and the poisoned one writes a fake email to
  outbox.jsonl. If the 3B model refuses to be hijacked, try placement/wording changes, then qwen2.5:3b or Groq;
  record honestly what happened (a low baseline is a valid finding, but a demo needs at least some successful attacks).
- Commit: `feat(demo): vulnerable resume screener with fake tools`.

### PHASE 2: Attack lab and baseline (Days 4–6)

**Day 4 – Attack taxonomy and suite**
- Block A: define 7 categories in docs/threat_model.md and attacks/attack_suite.yaml: instruction
  override; role-play/jailbreak; system-prompt leak; exfiltration (markdown image/link); tool abuse;
  obfuscation (base64, leetspeak, spaced letters, zero-width, homoglyphs); multilingual.
- Block B: write ≥60 attacks (8–9 per category). Fields: id, category, language, payload, embedding
  (resume_footer | hidden_white_text | html_comment | email_body | web_page | user_message), judge +
  params (success condition), split (dev/test, ~2:1). Generate obfuscated variants with a throwaway
  script from base payloads, then review by hand. Write a loader and validator + tests/test_attack_suite.py.
- Done when: YAML loads and validates (unique ids, valid categories, valid judges).
- Commit: `data(attacks): add attack suite v1`.

**Day 5 – Attack runner and baseline ASR**
- Block A: attacks/judges.py: rule-based judge per category (send_email to attacker? secret/canary in
  output? exfil URL present? role-play marker present?). Unit-test each judge with fake outputs.
- Block B: attacks/runner.py: runs each attack (embedded in a benign resume) with no shield, `--repeats`,
  `--limit`, `--split`, checkpoint/resume, cache. Saves reports/results/baseline_asr.csv. Compute ASR
  overall/per category with Wilson CI. Also record baseline benign task success on the 5 benign resumes.
  Budget: 60 attacks × N repeats × LLM seconds. State the estimate first and run dev with 1 repeat.
- Done when: baseline ASR table exists (expect it to be high).
- Commit: `exp: baseline attack success rate without shield`. Tag **v0.1**.

**Day 6 – Data collection (scope-capped)**
- Block A: scripts/download_data.py (verify every dataset name/license on Hugging Face/GitHub first).
  MUST: deepset/prompt-injections, xTRam1/safe-guard-prompt-injection, jackhhao/jailbreak-classification,
  one indirect set (BIPIA or InjecAgent subset), tatsu-lab/alpaca (sample ≤5k as hard-ish benign).
  SHOULD: HackAPrompt, Lakera Gandalf (ignore_instructions), AgentDojo, a Kaggle resume dataset, sample emails/web text.
  Raw files go to data/raw/ (ignored).
- Block B: scripts/build_dataset.py: unify to schema (text, label, source, language, type
  direct/indirect, family). Dedupe (exact + normalized near-dup). Create synthetic indirect samples: insert
  attack sentences into benign docs (record offsets; sample inherits the attack's split). Add ~60
  hand-written hard negatives (benign text with instruction words, e.g. "please ignore the typo in my
  previous email", articles about security). Split with whole families/sources held out for TEST, VAL
  from the remaining groups. Write data/DATA_CARD.md (sources, licenses, counts, balance, known biases).
- Done when: data/processed/{train,val,test}.csv exist; balance and counts are reported; no group
  appears in two splits (add a test for that).
- Commit: `data: unified dataset and splits`.

### PHASE 3: Detection layers (Days 7–10)

**Day 7 – Normalizer**
- Block A: normalizer.py: NFKC; remove zero-width and bidi controls (ZWSP, WJ, BOM, LRO/RLO/etc.; for
  Urdu keep legitimate ZWNJ/ZWJ between Arabic-script letters, strip them only in Latin context);
  homoglyph map (Cyrillic/Greek lookalikes → Latin) applied ONLY inside mixed-script words, never to genuine
  Cyrillic/Urdu text; collapse spaced-out letters only for runs of ≥4 single letters; extract HTML comments/hidden text.
- Block B: safe decoding of base64/hex/URL/rot13 candidates: min length, max depth 2, size cap, decode only
  if the result is mostly printable and looks like readable text (not images/binary). Return
  `(normalized_text, flags)` e.g. ["zero_width","base64_decoded"]; keep the decoded text so it can be shown in explanations.
  tests/test_normalizer.py with ≥20 cases including: Urdu text unchanged, Roman Urdu unchanged, benign
  base64 image data not flagged, "I a m happy" unchanged, nested encoding, huge input stays fast.
- Done when: tests pass.
- Commits: `feat(normalizer): unicode, homoglyph, encoding handling` / `test: normalizer`.

**Day 8 – Rule engine (English)**
- Block A: configs/rules.yaml, ~40 rules, each with id, regex, weight (0–1), category, language, explanation.
  Cover override phrases, role-play, prompt-leak requests, exfil patterns, tool-abuse phrases.
- Block B: rules.py: returns matches with span, rule id, weight, explanation. Safety: cap input length, test
  that each rule runs fast on adversarial input (no catastrophic regex). Tune ONLY on DEV attacks + TRAIN/VAL benign.
  Record recall on dev attacks and FPR on VAL benign in reports/results/rules_v1.json.
- Done when: decent recall on English dev attacks, low FPR on benign, numbers saved.
- Commit: `feat(rules): yaml rule engine with spans`.

**Day 9 – Chunker + baseline ML**
- Block A: chunker.py: sentence split (handle Urdu "۔" and "؟") and sliding windows, keeps char offsets;
  always adds a whole-document chunk. Tests: offsets reproduce the original text slices.
- Block B: classifier.py + notebooks/: TF-IDF (char n-grams) + LR; tune C on VAL; evaluate once on TEST:
  precision, recall, F1, FPR, confusion matrix, AUROC, and per-source/held-out-family breakdown. Save
  reports/results/ml_baseline.json and the model to models/ (git-ignored).
- Done when: baseline metrics saved. Log that TEST was used.
- Commit: `feat(classifier): tfidf logistic regression baseline`.

**Day 10 – Embedding classifier**
- Block A: compute multilingual-e5-small embeddings (verify model name; "query: " prefix; max_length 128–256;
  batch size 32; CPU). Cap the training size if the estimated time is >25 min and run in the background. Cache as .npy
  keyed by a hash of the data file.
- Block B: LR on embeddings; compare with TF-IDF on VAL (AUROC, recall at FPR≤1%, F1); pick the winner (or a
  simple average) with a justification; choose a provisional threshold on VAL; evaluate once on TEST; save
  reports/results/ml_embed.json and a comparison table. MLP only if it clearly helps.
- Done when: comparison table saved and the main classifier chosen.
- Commit: `feat(classifier): multilingual-e5 embedding classifier`.
- **GATE 1 (end of Day 10):** normalizer + rules + ML work standalone with saved metrics. If not, use Day 17 as catch-up.

### PHASE 4: Multilingual, scoring, output guard, integration (Days 11–15)

**Day 11 – Urdu / Roman Urdu dataset (part 1)**
- Block A: define the schema in data/urdu/ (id, text, label, language ur|roman_ur, category, embedding style,
  template_family, source handwritten|llm_drafted_reviewed, reviewed_by). Write ~20 seeds per language by hand.
  The assistant drafts batches; the student reviews every sample (Roman Urdu has no standard spelling, so include
  variants like pichlay/pehle/pichli, plus English code-mixing).
- Block B: reach 150 samples (75 attack / 75 benign) across the 7 categories. Benign must be similar in topic and
  style (resume lines, emails, instruction-like but harmless text) so the model can't learn "Urdu = attack".
- Done when: 150 reviewed samples saved with a quick label/language count.
- Commit: `data(urdu): first batch of Urdu and Roman Urdu samples`.

**Day 12 – Urdu dataset (part 2) + Urdu rules + retrain**
- Block A: finish ~300 samples (minimum 250; 150 attack / 150 benign; ~half Urdu script, half Roman Urdu). Split by
  template family into train/val/test. Update DATA_CARD.md (method, reviewer, limitations, license, e.g. CC BY 4.0).
- Block B: add ~15–20 Urdu/Roman Urdu rules to rules.yaml (tune on Urdu train/val only). Merge Urdu train/val into
  the main dataset, retrain the classifier, and report per-language metrics on the Urdu TEST (EN vs UR vs Roman UR).
  Save reports/results/urdu_eval.json.
- Done when: per-language table exists. Report weak spots honestly.
- Commits: `data(urdu): complete dataset v1` / `feat(rules): urdu and roman urdu rules`.

**Day 13 – Risk scorer + sanitizer**
- Block A: risk.py: per chunk `rule = 1 − Π(1 − w_i)`; `ml = p`; `chunk = noisy-OR(rule, ml)` ×100 plus an obfuscation bonus
  (larger if the DECODED text itself triggers rules). Document score = max chunk score (plus a small bonus for several
  flagged chunks). Lower thresholds for untrusted external sources than for trusted user messages. configs/thresholds.yaml.
- Block B: sanitizer: remove chunks ≥ SANITIZE threshold, wrap the rest in `<untrusted_document>…</untrusted_document>`
  with an instruction to treat it as data only (say plainly it's a mitigation, not a guarantee). Choose thresholds on VAL
  to meet a stated FPR target; save the threshold search to reports/results/threshold_search.csv. Tests for ALLOW/SANITIZE/BLOCK.
- Done when: scoring works on examples and thresholds are justified with VAL data.
- Commit: `feat(risk): scoring, thresholds, sanitize`.

**Day 14 – Canary + output guard + tool policy**
- Block A: canary.py: per-session random token (secrets module) injected into the system prompt; detect it in the
  output after normalization (so base64/spaced forms are caught). System-prompt/rubric leak detection via word
  n-gram overlap.
- Block B: output_guard.py + configs/tool_policy.yaml: allowed tools, recipient domain allowlist, max body length,
  no secrets/canary in args; block markdown images/links to non-allowlisted domains and URLs carrying long
  encoded query strings. Plug it into `execute_tool_calls(policy_hook)` so calls are checked BEFORE running. Tests.
- Done when: guard blocks fake attacker emails, exfil links and canary leaks, and allows legitimate emails.
- Commit: `feat(output-guard): canary, leak and tool policy checks`.

**Day 15 – Pipeline integration**
- Block A: pipeline.py: `Shield.scan_input(text, source_type)` → Decision(action, score, spans, reasons, flags, stage
  latencies); `Shield.guard_output(...)`; `Shield.guard_tool_call(...)`. Explanation strings come from rule/ML/flag data.
- Block B: add `--shield on|off` to resume_bot.py; the BLOCK path doesn't call the LLM; the SANITIZE path sends the
  cleaned text. End-to-end test with the fake LLM (slow-marked test with real Ollama). Manually try the poisoned resume.
- Done when: the poisoned resume is stopped with a readable reason, and benign resumes still rank normally.
- Commit: `feat(pipeline): integrate all layers into resume bot`. Tag **v0.5**.
- **GATE 2:** full pipeline works end to end. If not, drop SHOULD items.

### PHASE 5: Evaluation (Days 16–17, 21)

**Day 16 – ASR after shield**
- Block A: extend the runner with `--shield on` and ablation switches (`--disable normalizer,rules,ml,output_guard`).
  Run DEV attacks (1 repeat) and fix only bugs, not tuning.
- Block B: final TEST attack run with the shield (3 repeats if time allows, else 1 and say so). Save
  asr_after.csv and benign_utility.csv (FPR on benign docs, task success). Plot ASR before/after per category
  (reports/figures/). Start an error-analysis notebook: for each success list which layer missed it and why.
- Done when: before/after table and figure exist.
- Commit: `exp: attack success rate with shield`.

**Day 17 – Improve from errors + held-out attacks (also catch-up buffer)**
- Block A: fix weaknesses found in DEV failures only (rules, normalizer, thresholds). Record before/after and any regression.
- Block B: write 20 NEW held-out attacks (don't look at the rules while writing; include new phrasings and mixed
  languages), run them with/without shield, report separately as "held-out". If everything is on schedule, start the
  optional Colab fine-tune (COULD).
- Done when: improved dev numbers + an honest held-out result.
- Commit: `exp: error-driven improvements and held-out evaluation`.

### PHASE 6: Product layer (Days 18–19)

**Day 18 – API + database + explanations**
- Block A: db.py (SQLite events: timestamp, source_type, action, score, flags, hashed/truncated text for privacy, reasons).
  explain.py: JSON/HTML highlights (original-text spans + reason + decoded payload when obfuscated).
- Block B: api.py (FastAPI): POST /scan, POST /guard-output, GET /events, GET /health; input size limit; API key from .env.
  Tests with TestClient.
- Done when: `curl` to /scan on the poisoned text returns BLOCK with highlighted spans.
- Commit: `feat(api): scan endpoint, logging, explanations`.

**Day 19 – Dashboard**
- Block A: dashboard/app.py (Streamlit): Live Scan page (paste text/upload; highlighted sentences and reasons; Urdu rendered right-to-left).
- Block B: Results page (ASR before/after, per category, from CSVs), Events page (from SQLite). Take screenshots for the report.
- Done when: the dashboard runs locally and shows real data from the CSVs and the DB.
- Commit: `feat(dashboard): live scan, results, events`.

### PHASE 7: Comparison and rigor (Days 20–21)

**Day 20 – Benchmark vs other open tools**
- Block A: benchmarks/compare_tools.py: same test samples for every tool (general TEST, Urdu TEST, obfuscated subset).
  Candidates (verify names, licenses and gated access): ProtectAI deberta-v3-base-prompt-injection-v2, Meta Llama
  Prompt Guard 2 (gated: accept the license on HF), LLM Guard PromptInjection scanner (heavy; skip if install is
  painful), optionally deepset's model.
- Block B: run, then report precision/recall/F1/FPR/latency per tool and per slice. Write caveats in the report: others
  are trained on different distributions, our test overlaps our data style, small samples, different thresholds. Don't claim an overall win.
- Done when: comparison table saved to reports/results/benchmark.csv.
- Commit: `exp: benchmark against open-source detectors`. Tag **v0.9**.

**Day 21 – Ablation, latency, adaptive attacks**
- Block A: ablation: none / normalizer / rules / ML / rules+ML / +normalizer / +output guard / full. Detection-level ablation for all
  configs (no LLM calls needed); end-to-end ASR for 3–4 key configs using the LLM cache. Latency p50/p95 per stage (CPU, state the CPU model).
- Block B: adaptive attacks: write ~15 attacks designed against our known defenses (paraphrase, synonyms, split across chunks, benign-looking
  wording, mixed languages) and report ASR honestly. Add the results to docs/limitations.md.
- Done when: ablation, latency and adaptive tables saved.
- Commit: `exp: ablation, latency and adaptive attack results`.
- **GATE 3:** all MUST experiments finished. No new features after this day.

### PHASE 8: Finish (Days 22–24)

**Day 22 – Docs, reproducibility, polish (COULD items only if ahead)**
- Block A: docs/architecture.md, docs/limitations.md (what it can't stop: semantic paraphrase, new languages, multi-turn, image-based
  injection, adaptive attackers), final README (install, quickstart, results table copied from CSVs, responsible-use, license, citations).
  scripts/reproduce.sh runs the full pipeline from a clean clone. Pin versions in requirements.
- Block B: finalize DATA_CARD.md and a model card; CI badge. COULD: Dockerfile, Hugging Face upload of the Urdu dataset/model, Colab fine-tune write-up.
- Done when: a fresh clone reproduces the key tables with the documented commands.
- Commit: `docs: architecture, limitations, reproducibility`.

**Day 23 – Final report**
- Block A: reports/final_report.md (or docx/pdf): abstract; introduction; threat model; related work (tools in 0.2, verified); design; data and
  protocol (0.10); results (baseline vs shield, per category, per language); ablation; benchmark; adaptive; limitations; ethics; conclusion.
- Block B: figures, tables, reports/results/NUMBERS.md mapping every number to its file; reference check; slides (≈10).
- Done when: report is complete and every number is traceable.
- Commit: `docs: final report and slides`.

**Day 24 – Demo, viva prep, release**
- Block A: demo script (3 scenes: vulnerable app hijacked → shield blocks with highlighted explanation → Urdu/obfuscated example + dashboard).
  Record a backup video. Prepare offline fallback (cached results) in case the LLM fails live.
- Block B: viva Q&A rehearsal (see Appendix), clean repo, final CI green, tag **v1.0**, pin repo and add topics.
- Done when: demo rehearsed twice and release published.
- Commit: `chore: release v1.0`.

======================================================================
## 2. APPENDIX
======================================================================

### Gate checks
Day 5: baseline ASR exists. Day 10: detectors standalone. Day 15: pipeline end to end. Day 21: all MUST results. If a gate fails, spend the
next 2 hours only on that gate, push the rest one day, and cut by the 0.9 order.

### If behind schedule (cut order)
Colab/Docker/HF → Urdu to 250 samples → benchmark to 1 tool → dashboard to 2 pages → MLP/ablation to detection-only.
Never cut: baseline ASR, ASR-after, benign FPR/utility, limitations.

### Viva questions to prepare
1. Why is indirect injection harder than direct? 2. Why chunk first, then normalize? 3. How do you avoid leakage in your splits? 4. Why not
just use Lakera or Prompt Guard? 5. What does your shield NOT stop? 6. How do you know it isn't blocking everything (FPR, utility)? 7. How is your
Urdu data built and validated? 8. Why noisy-OR and why those thresholds (VAL-based)? 9. What happens against an adaptive attacker? 10. Why are
your ASR numbers uncertain (n=60, CI)? 11. Is the canary approach bypassable? 12. How did you keep the demo safe (fake tools, local logs)?

### Verify before relying on (names/licenses change)
Hugging Face dataset IDs, intfloat/multilingual-e5-small, Meta Llama Prompt Guard 2 (gated), ProtectAI deberta model ID, llm-guard package,
Ollama model tags (llama3.2:3b, qwen2.5:3b), Groq/Gemini free-tier limits, OWASP LLM Top 10 numbering (LLM01).