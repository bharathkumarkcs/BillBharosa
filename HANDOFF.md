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
  D-055..D-060. P4 review: 13 findings, all fixed. 387 tests pass.
  Memory on this laptop is tight: stop run.py before running the tests.

- P7 first real Patram run (Kaggle, 2026-12-24): DONE for 5 sample bills, reads 1, 2 and
  header zoom. Notebook kaggle/patram_test.ipynb (private Kaggle notebook patram_test,
  version 1, GPU T4 x2, 12.5 min, 15 of 15 calls ok). Built by scripts/make_kaggle_notebook.py,
  loaded with scripts/load_kaggle_out.py patram_out.zip (fills cache/, writes
  results/kaggle_patram/compare.md). D-061. Per call on T4 x2 fp16: read 1 35-49 s,
  read 2 16-33 s, header zoom 8-10 s; download 78 s, load 48 s.
  Result: read 1 176 right / 16 wrong, read 2 175 / 8, header zoom 29 / 3.
  Real Patram wrote read 2 tables as Markdown pipe tables: matcher fixed
  (tests/test_p2_markdown_tables.py).

## 3. In progress
- P5 Data: writing loaders, get_data.py, make_stress.py, make_wrongdocs.py with small
  made-up fixtures. Datasets NOT downloaded: waiting for the user's yes (list in chat).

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
- Sample bills (scripts/make_samples.py) print overlapping columns: CGST+SGST runs into Total
  ("1021.20+1021.2019062.40") and unit into rate ("80 MTR212.75"). Patram then dropped the
  leading digits of item totals on bills 02 and 05. Fix the layout, redraw, and run the Kaggle
  notebook again (new images mean new cache keys). Other real Patram errors: bill_04 GSTIN
  29ZZBFN... read as 29ZZBPN... in the header zoom, bill_02 buyer GSTIN gained a Z, bill_04 item
  IGST put under CGST in read 1, bill_04 buyer GSTIN not in the header band.
- The cache_only pipeline finishes only bill_01 (NEEDS_REVIEW); the others want zoom items,
  which the Kaggle run did not do. Add zoom items/totals on all 3 bands to the next run.
- Open (review LOW): core.clean.clean_number keeps only the digits of a code ("A1" -> 1,
  "Pkt 12" -> 12), so such a cell can agree with a number. A joined tax cell holding a rate
  ("9% 90.00 + 9% 90.00") is not split into amounts yet.
- Question: BRD 7.5 row "item 2 quantity read as 7" shows rate 6384.57; maths gives 1824.16 (D-015). Mock reader numbers only test code; never report them as results.
