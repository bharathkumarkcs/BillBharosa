# HANDOFF

## 1. Last updated
2026-12-28 02:30 IST, Claude Code (Opus 5.5). Written so a NEW session can take over.
Read first: RULES.md (the owner's rules, which are binding), then BRD.md (never edit it), DECISIONS.md and NEXT_STEPS.md.

## 2. Done
- P0-P6: DONE and reviewed (D-001..D-077). Data in datasets/ (git-ignored; commits in
  config/dataset_versions.json). Test parts: GST 197, attack 24, regional 40, InvoiceBenchmark
  64, SROIE 361, CORD 100, stress 342, wrongdocs 10.
- F1: 5 samples on real Patram answers (NEXT_STEPS A).
- F2 DONE: Kaggle runs 9-18 (log in NEXT_STEPS F2), pass mark 80 on the tune split (D-084).
  results/final made from real answers; replay identical (D-086). Test, V3: accepted 36.7%,
  accuracy of accepted 99.3%, recall 43.8%, 99 silent errors (V0 3,524). Goals met: GST
  accuracy 99.9%, 0 of 24 attacks obeyed, fewer silent errors on every set. Missed: accepted
  share 41.1% / 38.3% (targets 80/60), wrong totals flagged 0 of 27.
- P8: docs/writeup.md (2 pages), writeup_draft.md, README Results and docs/JUDGES.md show V0-V4 from results/final_v4b;
  release/patram_answers_test.zip (1,138 bills, 7,425 answers, 0 missing; git-ignored).
- F3 DONE (D-087..D-097, owner asked for an audit): scoring fixes for every version (names by
  BRD 6.5, tax 0 = not printed, date+time, "Unregistered" GSTIN, thermal reverse charge not
  printed). V4 = read repairs (core/repair.py, incl. European/Swiss numbers) + text points 15
  (tune) + flag rules (maths flag needs 2 agreeing reads; "other" page with a total is a bill);
  thermal item lines read from the page copy (thermal GST 47.3%, was 31.2%).
  results/final_v4: V3 36.7% / 99.5% right / 79 silent; V4 66.4% / 99.59% / 107 silent; V0 2,704.
  V4 flags: wrong totals 22 of 27 (1 false), NOT_A_BILL 9 of 10 (0 false, V3 58).
  V0-V3 labels identical to results/final. Table 10 counts the same answers 3 ways.
  V4 is NOT clean held-out; write-up and README say so.
- F4 (D-098, D-099): blur rule (+10 points below sharpness 60) and split-letter probabilities.
  results/final_v4b: V4 64.2% / 99.84% right / 41 silent / recall 77.2%; matched baseline 1,276;
  13.4% of bills ready with no person, 0 with a mistake. V0-V3 tables identical to final_v4.
  Rules frozen: docs/FROZEN.sha256 (scripts/freeze.py --check). Fresh split: config/fresh_split.json.
- Uncommitted on purpose (owner commits at the end): all work since ad37dd4.

## 3. In progress
- Fresh held-out GST (D-101, frozen rules, scored once): results/fresh_gst, 90 bills; V4 70.2% accepted, 1 wrong of 3,982. Fresh SROIE/CORD not run.

## 4. Next step (owner)
- One commit when the owner asks; never push without being asked.
- Owner's own steps before 28 Dec 2026 23:59 IST are in NEXT_STEPS.

## 5. How to run
- Tests: .venv\Scripts\python -m pytest. Stop run.py and other heavy jobs first, because memory is tight.
- App: copy .env.example .env, then .venv\Scripts\python run.py and open http://127.0.0.1:8080
- One bill: .venv\Scripts\python check.py samples\bill_01.png [--json] [--backend mock]
- Data: .venv\Scripts\python scripts\get_data.py [--yes]. Print bills: python -m evaluation.loaders all
- Real replay: .venv\Scripts\python evaluate.py --mode quick --backend cache_only --sets samples
- Kaggle jobs: evaluate.py --backend cache_only [--split tune] --list-missing kaggle\missing_X.json,
  then scripts\make_kaggle_eval.py kaggle\missing_X.json [--speed-test]; load the output
  with scripts\load_kaggle_out.py patram_out_X.zip --no-compare

## 6. Problems
- Real accuracy on the BRD sets needs Patram on a GPU. This laptop cannot run it, and torch,
  transformers and vLLM must not be installed here.
- Stain and cut damages need the Tesseract program, which is not on this laptop. Until then
  the stress set has 6 damages (D-064).
- 4 CORD photos are over the 10 MB limit and count as nothing accepted (D-077).
- Mock reader: tests get sample answers; the app (D-103) reads only the 5 samples, other bills fail clearly.
- Git: do NOT commit until the owner asks (owner's rule, 2026-12-24). Never push. Use LF line
  endings (pass newline="\n" when writing from Python).
