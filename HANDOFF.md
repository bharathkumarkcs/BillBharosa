# HANDOFF

## 1. Last updated
2026-12-24, Claude Code (Opus 5.5)

## 2. Done
- Setup: BRD.md (do not edit), RULES.md, Git. Python 3.12.7. .venv 61 packages (requirements.lock).
- P0 base, P1 rules and labels, P2 reading (mock), P3 storage and API, P4 pages: DONE, each
  reviewed, all findings fixed (DECISIONS D-001..D-060). Details: git log, tests/test_p0..p4_*.
  PENDING from P2: real Patram test of vllm_http and transformers_local (P7, GPU).
- P7 first real Patram run (Kaggle, other session, D-061): 5 sample bills, reads 1, 2 and header
  zoom; kaggle/patram_test.ipynb, scripts/{make_kaggle_notebook,load_kaggle_out}.py; answers in
  cache/. T4 x2 fp16: read 1 35-49 s, read 2 16-33 s, header zoom 8-10 s per call.
- P5 Data: DONE. Datasets downloaded 2026-12-24 (commits in config/dataset_versions.json):
  test parts GST 197, attack 24, regional 40, InvoiceBenchmark 64 (no discount), SROIE 361,
  CORD 100; stress 342 (57 clean bills x 6), wrongdocs 10. `python -m evaluation.loaders all`
  prints 3 bills of every set. Foreign money formats compared per set (D-070).
  evaluation/loaders/{gst,invoicebench,sroie,cord,stress,wrongdocs,samples}.py, scripts/get_data.py
  (lists sizes; downloads only with --yes), evaluation/make_stress.py, make_wrongdocs.py.
  Tests on made-up fixtures: tests/test_p5_*.py. Review: 5 real findings fixed. D-062..D-065.
- P6 Evaluation: DONE (3807f8b, fixes 2072d9b, 11e64b8). evaluate.py, evaluation/{versions,
  measures,runner,tables,charts,output}.py. Quick mode runs on saved answers (samples set,
  cache_only) and prints all tables. Review: 11 real findings fixed, then 4 more from a check
  of the fixes. D-066..D-069. 484 tests pass, coverage 97%.

## 3. In progress
- Nothing. P0-P6 are done. Stopped before P7 as asked.

## 4. Next step
- P7 (user starts it): GPU server; run make_stress.py where Tesseract exists for stain and cut;
  tune on --split tune, fix the pass mark, then python evaluate.py --mode full on the GPU and
  copy the run to results/final/; check that --backend cache_only repeats it.

## 5. How to run
- Tests: .venv\Scripts\python -m pytest   (stop run.py first: memory is tight)
- One bill: .venv\Scripts\python check.py samples\bill_01.png [--json]  (mock by default)
- App: .venv\Scripts\python run.py  -> http://127.0.0.1:8080 (READER_BACKEND in .env)
- Data: .venv\Scripts\python scripts\get_data.py [--sets gst cord] [--yes]
- Print 3 bills: .venv\Scripts\python -m evaluation.loaders gst   (or: all)
- Tests of BRD 13: .venv\Scripts\python evaluate.py --mode quick --backend cache_only --sets samples

## 6. Problems
- Stain and cut page need the Tesseract program, which is not on this laptop (must not be
  installed outside E:\Bill). make_stress.py makes the other 6 damages and says so. Run it where
  Tesseract exists to get all 8 (D-064).
- cache_only finishes only bill_01 of the samples; the Kaggle run had no zoom items/totals reads.
  The other 4 count as failed bills in evaluate.py. Add zoom items/totals to the next GPU run.
- Sample bills print overlapping columns (CGST+SGST into Total, unit into rate); Patram dropped
  digits on bills 02 and 05. Fix scripts/make_samples.py layout and re-run Patram (new cache keys).
- Open (review LOW): clean_number keeps only the digits of a code ("A1" -> 1).
- Question: BRD 7.5 rate 6384.57 vs maths 1824.16 (D-015). Mock numbers only test code.
