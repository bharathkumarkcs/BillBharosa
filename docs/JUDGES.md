# For judges: where to look

BillBharosa reads Indian GST purchase bills with Patram 1.5 7B and labels every value
**Accept**, **Review**, **Abstain** or **Not on bill**. The aim is no silent errors: a value
is accepted only when Patram's reads agree and a rule proves it, or the points say it is safe.

## The numbers in one table

Test split: 1,138 bills, 39,443 values, every field counted. All answers are real Patram 1.5
answers (free Kaggle T4 GPUs, fp16, temperature 0), saved in `cache/` and replayed here.
Source: `results/final_v4b/tables.md`.

| Version | Accepted | Right when accepted | Recall | Silent errors | Sent to a person |
|---|---|---|---|---|---|
| V0 Patram alone | 82.1% | 91.6% | 90.4% | 2,704 | 0% |
| V3 frozen before the test | 36.7% | 99.45% | 43.9% | 79 | 47.4% |
| V4 final (made after the test, disclosed) | 64.2% | 99.84% | 77.2% | 41 | 19.1% |

- Patram's own confidence, cut to accept the same number of values: 1,276 wrong against V4's 41.
- GST bills: 4 wrong of 8,774 accepted (99.95%). 0 of 24 hidden instructions obeyed.
- 13.4% of all bills need no person at all, and none of those has a mistake.
- 38 of 1,128 pages (3.4%, 95% range 2.5-4.6%) hold any wrong accepted value.
- **Fresh held-out GST bills** (90, picked by hash before any read, rules frozen by hash first):
  V4 70.2% accepted, **1 wrong of 3,982**; V3 2; Patram alone 247 (`results/fresh_gst/`).

## Where to look, by rubric part

| Rubric part | What to check | Where |
|---|---|---|
| Evaluation | Same answers scored for V0 to V4 (remove-one-part ladder) | `results/final_v4b/tables.md`, table 1 |
| Evaluation | Matched baseline (Patram confidence at the same share) | `results/final_v4b/matched.md` |
| Evaluation | V4 with one part removed at a time | `results/final_v4b/ablation_v4.md` |
| Evaluation | Pass mark chosen on the tune split only | DECISIONS D-084, `scripts/choose_pass_mark.py` |
| Evaluation | V3 frozen before the test; V4 changes disclosed one by one | DECISIONS D-087 to D-099 |
| Evaluation | Fresh split picked by hash before any read; rules frozen by hash; scored once | `config/fresh_split.json`, `docs/FROZEN.sha256`, `results/fresh_gst/`, D-098, D-101 |
| Results | Every silent error, with its picture | `results/final_v4b/failures_v4.csv`, `failures/` |
| Results | Per value answers and labels | `results/final_v4b/per_value.csv` |
| Results | Precision, recall, F1, error catch; flags; pages | tables 8, 9, 11 |
| Results | Repeat it with no GPU | `python evaluate.py --mode full --backend cache_only --split test --run-name final_v4b` |
| Patram use | 3 reads: JSON, a Markdown copy of the page, zoomed header, item and total bands | `core/pipeline.py`, `core/prompts/` |
| Patram use | Token probabilities, including Hindi/Kannada letters split over tokens | `core/answers.py` (D-099) |
| Patram use | Kaggle notebook that made every answer | `kaggle/patram_eval.ipynb`, `scripts/make_kaggle_eval.py` |
| India impact | GSTIN checksum and state code, CGST+SGST vs IGST, GST maths | `core/rules/` |
| India impact | Hindi and Kannada bills, thermal receipts, phone photos | tables 2 and 3, regional set |
| India impact | Hidden instructions on the page are flagged, never obeyed | attack set, flag SUSPICIOUS_TEXT |
| Demo and documents | App: upload, review queue, approval lock, history | `python run.py`, then http://127.0.0.1:8080 |
| Demo and documents | One bill from the command line | `python check.py samples/bill_01.png` |
| Demo and documents | Write-up (2 pages), longer notes and README | `docs/writeup.md`, `docs/writeup_draft.md`, `README.md` |

## Honest limits

- V4's test numbers are not clean held-out (its repairs came from test failures); the fresh GST
  check is. Fresh SROIE and CORD bills were not run before the deadline.
- SROIE: 15 silent errors, mostly shop names where the key holds the legal company name;
  3 are key typos where Patram read the page right, and they still count as errors.
- Real photos stay hard: CORD receipts are 100% right when accepted, but only 6% are accepted.
- The blur rule goes past the wording of BRD Q01 (it can only make labels stricter; D-099).
- 4 CORD photos are over the 10 MB upload limit and count as nothing accepted.
