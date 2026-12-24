# HANDOFF

## 1. Last updated
2026-12-24, Claude Code (Opus 5.5). This is written for a NEW Claude account with no chat history.
Read first: RULES.md (the owner's rules, which are binding), then BRD.md (never edit it), DECISIONS.md and NEXT_STEPS.md.

## 2. Done
- P0 base, P1 rules and labels, P2 reading, P3 storage and API, P4 pages: DONE and reviewed
  (D-001..D-060).
- P5 data: DONE. Datasets are in datasets/ (git-ignored, 1.5 GB); their commits are in
  config/dataset_versions.json. Test parts: GST 197, attack 24, regional 40, InvoiceBenchmark 64,
  SROIE 361, CORD 100, stress 342, wrongdocs 10 (D-062..D-065, D-070).
- P6 evaluation: DONE. evaluate.py plus evaluation/*: versions V0–V3; precision, recall, F1,
  error catch, flag precision and recall (tables 8 and 9), bootstrap ranges (D-066..D-071).
- BRD audit gaps fixed (17a60c9, D-072..D-077). 523 tests pass, mock reader only.
- First real Patram run (other session, Kaggle, D-061): 5 sample bills, reads 1, 2 and header
  zoom. The real numbers are in NEXT_STEPS.md A: V3 precision 99.3%, recall 74.9%, but only on
  5 bills with no zoom items/totals, so they are NOT a final result.
- Full mock run over all 1,138 images: no crash (this tests the code only, it gives no results).

## 3. In progress
- The other Claude session ("Patram test on Kaggle") is redrawing samples/*.png to fix
  overlapping columns (scripts/make_samples.py, tests/test_samples_layout.py). Its files were
  uncommitted on 2026-12-24 and are not mine. It will rerun Kaggle with zoom items/totals and
  load cache/. After that, regenerate results/kaggle_samples_real (command in NEXT_STEPS A).

## 4. Next step
- P7 needs a GPU server, which the owner starts. Steps: NEXT_STEPS.md C (connect, stress with
  Tesseract, tune pass mark on --split tune, full test run to results/final, cache_only replay).
- P8 hand-in: NEXT_STEPS.md D.

## 5. How to run
- Tests: .venv\Scripts\python -m pytest. Stop run.py and other heavy jobs first, because memory is tight.
- App: copy .env.example .env, then .venv\Scripts\python run.py and open http://127.0.0.1:8080
- One bill: .venv\Scripts\python check.py samples\bill_01.png [--json] [--backend mock]
- Data: .venv\Scripts\python scripts\get_data.py [--yes]. Print bills: python -m evaluation.loaders all
- Real replay: .venv\Scripts\python evaluate.py --mode quick --backend cache_only --sets samples
  [--no-zoom-parts]. GPU: --mode full --backend vllm_http [--split tune]

## 6. Problems
- Real accuracy on the BRD sets needs Patram on a GPU. This laptop cannot run it, and torch,
  transformers and vLLM must not be installed here.
- Stain and cut damages need the Tesseract program, which is not on this laptop. Until then
  the stress set has 6 damages (D-064).
- 4 CORD photos are over the 10 MB limit and count as nothing accepted (D-077).
- The mock reader returns the sample answer for unknown images. Its numbers are never results.
- Open: D-015 (BRD 7.5 rate); clean_number "A1" -> 1 (LOW).
- Git: commit by path only, because another session shares the repo. Never push. Use LF line
  endings (pass newline="\n" when writing from Python).
