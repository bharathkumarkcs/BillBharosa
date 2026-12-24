# HANDOFF

## 1. Last updated
2026-12-24, Claude Code (Opus 5.5)

## 2. Done
- Setup: BRD.md copied (do not edit), RULES.md, .gitignore, Git repo. Python 3.12.7, Git 2.38.1.
- .venv: 61 packages (BRD 14.3 list + pytest-cov), pinned in requirements.lock.
- P0 Shared base: DONE. pytest 66 passed, coverage 98%. Mock result has the BRD 11.2 shape
  (tests/test_p0_mock_reader.py::test_mock_read_can_fill_a_result_with_the_brd_11_2_shape).
  Files: core/schema.py, core/config.py, core/clean.py (indian_money only), core/readers/base.py,
  core/readers/mock.py, config/*, samples/bill_01..05 (.png+.json, synthetic, made by
  scripts/make_samples.py), tests/test_p0_*.py, pyproject.toml, LICENSE, DECISIONS.md (D-001..D-012).
  P0 reviewed by 2 review agents; 8 of 9 findings fixed, S03 key-recording helper moved to P1.

- P1 Rules and labels: DONE. 249 tests pass. Every table in BRD 7 and 8 is a test
  (tests/test_p1_*.py). Files: core/clean.py, words.py, decide.py, core/rules/{maths,gst,dates,
  safety,runner,blame}.py. 2 review agents: 10 findings, all fixed with regression tests.
  BRD table differences: DECISIONS D-014, D-015 (open question), D-016.

- P2 Reading: DONE with mock. 295 tests pass, coverage 97%. Sample bill goes file -> result
  (tests/test_p2_pipeline.py). Files: core/prompts/*_p1.txt, core/{intake,bands,answers,
  markdown_match,pipeline}.py, core/readers/{cache,cache_only,vllm_http,transformers_local}.py,
  check.py. PENDING: real Patram test (P7, needs GPU server) for vllm_http and transformers_local.
  P2 review: 11 findings, all fixed (D-040..D-043, tests/test_p2_review_fixes.py). 307 tests pass.

## 3. In progress
- P3 Storage and API: store/models.py and store/db.py written, not yet tested.

## 4. Next step
- P3: tests for store/{db,models}, then store/actions.py (SQLite, events
  triggers), app/{main,api,worker}.py, run.py; tests AT01-AT17, AT21-AT26 through the API.

## 5. How to run
- Tests: .venv\Scripts\python -m pytest
- Coverage: .venv\Scripts\python -m pytest --cov
- Redraw samples: .venv\Scripts\python scripts\make_samples.py
- One bill: .venv\Scripts\python check.py samples\bill_01.png [--json]  (mock by default)

## 6. Problems
- Question: BRD 7.5 row "item 2 quantity read as 7" shows rate 6384.57; maths gives 1824.16 (D-015). Mock reader numbers only test code; never report them as results.
