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

## 3. In progress
- P1 Rules and labels: code + tests written, 216 tests pass, core coverage 97%.
  Review agents running; fix findings, then commit P1.

## 4. Next step
- P1: tests first for every table in BRD sections 7 and 8, then core/clean.py (complete),
  core/words.py, core/rules/{maths,gst,dates,safety,blame}.py, core/decide.py.
  Add S03 helper split_known_keys(raw, read) in core/rules/safety.py (review finding).

## 5. How to run
- Tests: .venv\Scripts\python -m pytest
- Coverage: .venv\Scripts\python -m pytest --cov
- Redraw samples: .venv\Scripts\python scripts\make_samples.py

## 6. Problems
- None open. Mock reader numbers only test code; never report them as results.
