# NEXT STEPS: what is left after P0–P6 (written 2026-12-24)

This file goes with HANDOFF.md, which stays short. BRD.md decides what to build and RULES.md
holds the owner's rules. Read both before you change anything.

## A. Real numbers so far (tiny and partial, NOT a final result)

These come from real Patram 1.5 answers saved on Kaggle (T4 x2, fp16), replayed with:
`python evaluate.py --mode quick --backend cache_only --sets samples --no-zoom-parts --run-name kaggle_samples_real`

| Version | Accepted | Accuracy (precision) | Recall | F1 | Silent errors | Error catch |
|---|---|---|---|---|---|---|
| V0 read 1 only | 74.2% | 95.4% (95% range 91.0–98.0) | 93.3% | 94.4% | 8 | 0% |
| V1 reads 1+2 agree | 72.9% | 97.1% | 93.3% | 95.2% | 5 | 37.5% |
| V2 rules, one read | 49.6% | 98.3% | 64.2% | 77.7% | 2 | 75% |
| V3 full (no zoom items/totals) | 57.2% | 99.3% (97.2–100) | 74.9% | 85.4% | 1 | 87.5% |

The counts are 5 bills and 236 values, so the ranges are wide. The one V3 silent error
(bill_03 item 2 total) comes from the sample answer, which stores "Amt" as taxable_value.
That is a dataset-answer issue (BRD 13.7). Speed was 78.65 s a bill on T4 x2 with 3 calls.
Of the bills that were "ready", V0 had a mistake in 75% of them, and V3 marked none ready.
These numbers were made from the OLD sample PNGs. The other session redrew the samples
(column overlap fix), so the old cache keys no longer match. After the new Kaggle answers
are loaded into cache/, run the command again.

The flag scores (NOT_A_BILL, BILL_MATHS_WRONG, SUSPICIOUS_TEXT) and every dataset number need
the full GPU run (section C). The mock reader cannot give them, because it returns the sample
answer for any unknown image. Mock numbers only test the code. Never show them as results.

## B. In-depth checks done on the laptop (code only)

- 523 tests pass (`python -m pytest`). The last coverage check was 97%.
- Full mock run over all 1,138 test images of all 8 sets: no crash, exit 0. 4 CORD photos
  (test_31, 38, 59, 74) are over the 10 MB upload limit and count as nothing accepted (D-077).
- The BRD completeness audit is fixed (D-072..D-076): export tax columns, .env loading, AT20 page
  actions, the Q01 message, the D02 race at save, bills_at_once, limits.files, PATRAM_REVISION.

## C. P7: GPU run (owner starts the server)

1. Follow README "GPU setup". Keep HF_TOKEN on the server only. On the laptop's .env set
   READER_BACKEND=vllm_http, PATRAM_BASE_URL (SSH tunnel), GPU_NAME and PATRAM_REVISION.
2. Check: `python check.py samples\bill_01.png --backend vllm_http`.
3. Stress set, where Tesseract exists: `python -m evaluation.make_stress` gives 8 damages, not 6.
4. Tune: `python evaluate.py --mode full --backend vllm_http --split tune`. Read the trade-off
   chart, set pass_mark in config/settings.yaml, and record it in DECISIONS.
5. Test: `python evaluate.py --mode full --backend vllm_http --run-name final`. Copy the run to
   results/final/. Then check that `--backend cache_only --run-name final_replay` gives the
   same tables (AT29).
6. Also test the transformers_local backend once (pending from P2).

## D. P8: hand-in

Public repo (Apache 2.0, no .env, datasets or bills), the saved-answers release (cache/),
the write-up from results/final tables (BRD 15), the video, and the submission.

## E. Open items

- D-015: BRD 7.5 rate 6384.57 vs maths 1824.16 needs the owner's answer.
- Review LOW: clean_number keeps only the digits of a code ("A1" -> 1).
- One page test failed once in a combined run and passed in 3 reruns. Watch for flakiness.
