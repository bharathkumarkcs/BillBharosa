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

- P3 Storage and API: DONE. 348 tests pass, coverage 97%. AT01-AT17, AT21-AT26 pass through
  the API (tests/test_p3_api.py, test_p3_more.py). Files: store/{models,db,repo,errors,actions,
  value_actions}.py, app/{main,api,api_misc,deps,worker,export}.py, run.py. D-044..D-050.
  P3 review: 15 findings, all fixed (D-051..D-054, tests/test_p3_review_fixes.py). 364 pass.

- P4 Pages: DONE. Section 3 story passes with mock (tests/test_p4_pages.py). Files:
  app/pages.py, app/templates/*.html, app/static/{app.js,app.css}. Checked in Chrome too.
  D-055..D-058. Memory on this laptop is tight: stop run.py before running the tests.

## 3. In progress
- P4 review: 13 findings. DONE so far: non-Latin names (X-Person percent-encoded),
  Reading counter covers UPLOADED, approve-all uses every READY bill, approve returns
  next_bill, history gives field names, oldest-first timelines, `more` flag for paging.
  LEFT: app.js (encodeURIComponent name, toast on fetch errors, >20 files message,
  copy 'use this reading' value into Edit, keep approve message on next page via
  sessionStorage + next_bill); templates (pager links on / and /history, field column
  and Indian money in history, label word in item cells); results page (show any
  results/*.png, failure images; fix the P6 results JSON contract); story test asserts
  (data-total sum, needs-review first, part image differs, data-next).

## 4. Next step
- Fix P4 review findings. Then P5: show the BRD 12 dataset list with sizes and WAIT for yes
  before any download; loaders, scripts/get_data.py, make_stress.py, make_wrongdocs.py.

## 5. How to run
- Tests: .venv\Scripts\python -m pytest
- Coverage: .venv\Scripts\python -m pytest --cov
- Redraw samples: .venv\Scripts\python scripts\make_samples.py
- One bill: .venv\Scripts\python check.py samples\bill_01.png [--json]  (mock by default)
- App: .venv\Scripts\python run.py  -> http://127.0.0.1:8080/api/health (READER_BACKEND in .env)

## 6. Problems
- Question: BRD 7.5 row "item 2 quantity read as 7" shows rate 6384.57; maths gives 1824.16 (D-015). Mock reader numbers only test code; never report them as results.
