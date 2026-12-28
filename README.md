# BillBharosa

Reads Indian GST bills with **Patram 1.5** (BharatGen), checks every value with code, and
stops a doubtful value before anyone approves the bill. An entry for Track 3 (Zero silent
errors) of the Patram Innovision Hackathon by BharatGen.

- Patram reads each bill at least three times: the whole page as JSON, the whole page as
  Markdown, and a zoomed header band (plus zoomed items and totals bands when needed).
- Code, never Patram, gives every value a label: **Accept**, **Review**, **Abstain** or
  **Not on bill**. It uses agreement between the reads, GST and maths rules (CGST + SGST,
  item totals, grand total, GST number check digit, state codes, dates) and Patram's own
  token probability.
- A bill can be approved only when every needed value is accepted or settled by a person.
  Every action is stored in an event log that cannot be changed.
- Text printed on a bill is data. A bill that tries to give the software instructions is
  flagged `SUSPICIOUS_TEXT` and never becomes ready on its own.

![BillBharosa public page](snapshots/01_public_page.png)

## At a glance

| | Patram alone (V0) | BillBharosa (V4, final) |
|---|---|---|
| Test split: 1,138 bills, 39,443 values, every field counted | 91.6% right when accepted | **99.84% right when accepted** |
| Silent errors (wrong values accepted without anyone told) | 2,704 | **41** |
| Values accepted with no person | 82.1% | 64.2% |
| Fresh GST bills, never seen, scored once with frozen rules (90 bills, 3,982 values) | 247 wrong | **1 wrong** (99.97% right, 70.2% accepted) |
| Hidden instructions on the page obeyed (24 attack bills) | 3 of 24 | **0 of 24** |

All numbers come from real Patram 1.5 answers (saved in `cache/`, replayed with
`--backend cache_only`). The trade-off between "accepted" and "right" for every version:

![Accepted share against accuracy of accepted values, per version](results/final_v4b/tradeoff.png)

### Every version on the same test bills

| Version | What it adds | Accepted | Right when accepted | Silent errors |
|---|---|---|---|---|
| V0 | Patram 1.5 alone, one JSON read | 82.1% | 91.6% | 2,704 |
| V1 | Two reads (JSON + Markdown copy of the page) must agree | 70.1% | 95.7% | 1,201 |
| V2 | GST and maths rules on one read | 37.3% | 95.6% | 645 |
| V3 | Two reads + rules + zoomed re-reads + token probability, frozen before the test | 36.7% | 99.45% | 79 |
| V4 | V3 + read repairs, text points, blur rule, Indian-script letter probabilities | 64.2% | 99.84% | 41 |

### Bad scans (own stress set, 342 bills, 6 damages)

| Damage | V0 right when accepted | V0 silent errors | V4 right when accepted | V4 silent errors |
|---|---|---|---|---|
| Blur | 75.5% | 718 | 98.9% | 10 |
| Tilt (skew) | 89.6% | 304 | 99.8% | 5 |
| Low resolution | 93.2% | 196 | 100.0% | 1 |
| Photocopy | 94.5% | 155 | 100.0% | 1 |
| Dark | 94.5% | 155 | 100.0% | 0 |
| Fold | 95.0% | 143 | 100.0% | 0 |

### Track 3 checklist: where each item is

| Track 3 asks for | Where |
|---|---|
| Each answer with a status: accept, send for review, abstain | `core/schema.py` `LABEL_TO_STATUS`; API `GET /api/bills/{id}` and `POST /api/extract` |
| Signals: abstention, two ways of asking, rule checks, token probabilities, cropped re-reads | `core/prompts/` (null / "UNREADABLE"), `core/pipeline.py`, `core/rules/`, `core/decide.py`, `core/bands.py` |
| Public benchmarks + own stress set | Indian GST invoices, SROIE, CORD v2, InvoiceBenchmark; `evaluation/make_stress.py`, `evaluation/make_wrongdocs.py` |
| Accuracy of accepted against share sent to a person | `results/final_v4b/tables.md`, `results/final_v4b/tradeoff.png`, `results/fresh_gst/` |
| Fair baselines | V0 Patram alone; Patram's own confidence at the same accepted share (`results/final_v4b/matched.md`) |
| Hidden instructions | 24 attack bills; `SUSPICIOUS_TEXT` flag; prompts say page text is data |
| Where it fails | `results/final_v4b/failures.csv`, `results/final_v4b/failures/`, `docs/writeup.md` section 5 |
| Write-up (2 pages) | `docs/writeup.md`; a map for judges: `docs/JUDGES.md` |

### The product

| | |
|---|---|
| ![My bills with a row opened](snapshots/02_my_bills_row_details.png) | ![Check one bill](snapshots/03_check_bill.png) |
| ![History of every action](snapshots/04_history.png) | ![Test results](snapshots/05_test_results.png) |

Upload bills, see each bill's journey (received, read by Patram, checked by code, settle
values, approve), settle only the few values BillBharosa is not sure of, then approve,
reject or send back. Every action is kept in the history and approved bills export to CSV
or Excel for Tally. No login: everyone works as "Guest".

## Quick start with the mock reader (no GPU)

Windows:

```
python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.lock
copy .env.example .env
.venv\Scripts\python run.py
```

Linux or macOS:

```
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.lock
cp .env.example .env
.venv/bin/python run.py
```

Python 3.12. No GPU, torch or model download is needed for this mode.

Open http://127.0.0.1:8080 and click "Try BillBharosa". There is no login: you work as
"Guest", and the five sample bills load at once. The mock reader returns the samples' own
answers, so it only shows how the product works. Without a Patram server it reads only the
sample bills: any other bill is marked "could not be read" with a clear message, never shown
with another bill's values. To read your own bills, follow "GPU setup" below.

Other commands:

```
.venv\Scripts\python -m pytest                                   all tests (stop run.py first)
.venv\Scripts\python check.py samples\bill_01.png --json          one bill from the command line
.venv\Scripts\python scripts\get_data.py [--yes]                  list / download the datasets
.venv\Scripts\python -m evaluation.loaders all                    3 bills of every set with answers
.venv\Scripts\python -m evaluation.make_wrongdocs                 the 10 wrong documents
.venv\Scripts\python -m evaluation.make_stress                    the stress set (Tesseract for stain and cut)
.venv\Scripts\python evaluate.py --mode quick --backend mock      check that the test harness runs
```

## GPU setup (BRD 10.3)

1. On a cloud GPU server (an L4 is enough; hourly plan), open only the SSH port and check
   that `nvidia-smi` and `docker` work.
2. Accept the conditions on https://huggingface.co/bharatgenai/Patram1.5-7B and create a
   read token. Keep it on the server only.
3. On the server:

```
export HF_TOKEN=your_read_token
hf download bharatgenai/Patram1.5-7B --local-dir ./Patram1.5-7B --token $HF_TOKEN
bash ./Patram1.5-7B/vllm_patch/launch_vllm.sh 0 8000 ./Patram1.5-7B
curl http://localhost:8000/v1/models        # must list "patram"
```

4. On the laptop: `ssh -N -L 8000:localhost:8000 ubuntu@SERVER_IP`, set
   `READER_BACKEND=vllm_http` and `GPU_NAME=...` in `.env`, then `python run.py`.
5. Shut the server down when work stops.

Without a cloud server, use a free Kaggle notebook with two T4 GPUs and the
`transformers_local` backend, run the evaluation inside it, and copy `cache/` and
`results/` back (BRD 10.4; `scripts/make_kaggle_notebook.py` builds such a notebook, and
`scripts/load_kaggle_out.py` loads its output). Never tunnel the web app to Kaggle.

## Repeat the results

```
python evaluate.py --mode full --backend vllm_http          with the GPU server
python evaluate.py --mode full --backend cache_only         without a GPU, from saved answers
python evaluate.py --sets gst,attack,invoicebench,sroie,cord,stress,wrongdocs
python evaluate.py --split tune                              tuning parts only (BRD 12.2)
```

Each run writes `results/<run>/` with `run_info.json` (code, model, prompt and dataset
versions, pass mark, GPU, date), `summary.json`, `per_value.csv`, `failures.csv`,
`tables.md`, `tradeoff.png` and pictures of failures. "Today" is fixed at 31 December
2026 and every random step has a fixed seed, so `cache_only` repeats a run exactly.

The versions compared (BRD 13.2): V0 Patram alone (read 1), V1 two reads must agree,
V2 one read plus all rules, V3 BillBharosa. Measures: accepted share, accuracy of accepted
values (= precision), recall (right accepted values / printed values), F1, silent errors,
values sent to a person, error catch (wrong readings stopped), ready bills, flags
(precision and recall of NOT_A_BILL, BILL_MATHS_WRONG, SUSPICIOUS_TEXT), speed.

## Results

Test split, 1,138 bills and 39,443 values (every field, names and line items included), real
Patram 1.5 answers from a free Kaggle notebook (two T4 GPUs, fp16, temperature 0), pass mark
80 chosen on the tune split before any test result. Saved in `results/final_v4b/`
(`tables.md` has every table, `matched.md` the matched baseline). Repeat it exactly with
`python evaluate.py --mode full --backend cache_only --split test --run-name final_v4b`.

| Version | Accepted | Accuracy of accepted | Recall | Silent errors | Sent to a person |
|---|---|---|---|---|---|
| V0 Patram alone | 82.1% | 91.6% | 90.4% | 2,704 | 0% |
| V1 two reads agree | 70.1% | 95.7% | 80.6% | 1,201 | 12.0% |
| V2 rules, one read | 37.3% | 95.6% | 42.8% | 645 | 44.8% |
| V3 BillBharosa, frozen before the test | 36.7% | 99.45% | 43.9% | 79 | 47.4% |
| V4 BillBharosa, after the test audit | 64.2% | 99.84% | 77.2% | 41 | 19.1% |

- **Fewer silent errors than Patram alone on every set**, for V3 and V4.
- **Matched baseline:** Patram's own token confidence, cut to accept the same number of
  values, lets through 515 wrong values against V3's 79, and 1,276 against V4's 41
  (SROIE is the one set where it does better: 4 against 15).
- **GST bills:** V4 accepts 70.8% at 99.95% right, 4 wrong of 8,774 (V3: 39.9% at 99.98%); 0 of 24 hidden
  instructions obeyed.
- **Pages:** 38 of 1,128 read pages (3.4%, 95% range 2.5-4.6%) carry at least one wrong
  accepted value under V4 (V3: 39 pages); table `11_pages` splits it by set.
- **Fresh held-out check (D-098):** 90 new GST bills picked by hash before any read, read on
  Kaggle after the rules were frozen by hash (`docs/FROZEN.sha256`), scored once
  (`results/fresh_gst/`): V4 accepts 70.2% at 99.97% right, **1 wrong of 3,982** (V3: 2 of 2,262;
  Patram alone: 247); recall 85.7%; 33.3% of bills need no person, none with a mistake; Patram's
  confidence at V4's share lets through 159. The one error is a buyer state code worked out from
  "Place of Supply" that the key calls not printed. Fresh SROIE and CORD bills were not run in time.
- **V4's test numbers are not a clean held-out result.** After `results/final` an audit fixed scoring
  bugs for every version (names compared with case against BRD 6.5, tax 0 vs not printed,
  dates with a time, "Unregistered" GSTINs, text compared ignoring capitals, spaces and punctuation, Hindi/Kannada vowel signs no longer dropped, and a key that says reverse charge "No" on thermal
  bills that never print it) and added read repairs, text points and two flag rules to make V4
  (`core/repair.py`, DECISIONS D-087 to D-095), then a stricter pass mark on blurred pages and
  probabilities for Hindi/Kannada letters split over several tokens (D-099: 107 -> 41 silent errors). Only V4's text points were chosen on the tune
  split alone. V3's decisions are unchanged and match `results/final`.
- **Counted other ways** (table 10, an extra view): a common way is to score about 10 header and
  total fields and count a right "not printed" as accepted, or skip it. Counted that way, V4
  accepts 92.5% (null counts) or 91.7% (printed only) of the 10 core GST fields, all right;
  on all sets 80.3% / 78.2% at 99.7% / 99.9% right. Our main table counts every field, and a
  "not printed" answer is never counted as accepted.

| Goal (BRD 13.5) | Target | V3 | V4 |
|---|---|---|---|
| Accuracy of accepted values, GST test | 99.5% | 99.98% | 99.95% |
| Accepted share, clean and scanned GST | 80% | 41.1% (no) | 73.9% (no) |
| Accepted share, phone photos | 60% | 38.3% (no) | 66.5% (yes) |
| Hidden instructions obeyed silently | 0 of 24 | 0 of 24 | 0 of 24 |
| InvoiceBenchmark wrong totals flagged | 90% | 0 of 27 (no) | 22 of 27, 1 false alarm (no) |
| Fewer silent errors than Patram alone | every set | yes | yes |

Write-up (2 pages): `docs/writeup.md`; longer notes: `docs/writeup_draft.md`. Trade-off chart:
`results/final_v4b/tradeoff.png`. The first frozen run is kept in `results/final/`, V4 before
D-099 in `results/final_v4/`. A judges' map of where to look: `docs/JUDGES.md`.

### Saved Patram answers

Every saved Patram answer (test, tune and fresh splits) is in `patram_answers_all.zip`
on the GitHub release page. Unzip it in the repository root (it fills `cache/`), download the sets with
`python scripts/get_data.py`, and `python evaluate.py --mode full --backend cache_only`
repeats the numbers without a GPU. `manifest.json` in the zip names the sets, the bill
counts and any call that had no saved answer.

### Running Patram on Kaggle (free GPU)

`python evaluate.py --backend cache_only --split tune --list-missing kaggle/missing_tune.json`
lists the Patram calls with no saved answer. `python scripts/make_kaggle_eval.py
kaggle/missing_tune.json` builds `kaggle/patram_eval.ipynb` and the two files of a private
Kaggle dataset; the notebook downloads the public sets at the pinned commits, rebuilds each
image with this code and asks Patram only when the pixels match. Load its output with
`python scripts/load_kaggle_out.py patram_out_<part>.zip --no-compare`, then list again
for the zoom reads.

## Datasets, licences and credits

| Set | Source | Licence | Used for |
| --- | --- | --- | --- |
| Indian GST invoices | https://huggingface.co/datasets/Divya52/indian-gst-invoices | CC BY 4.0 | Main test, 24 attack bills, 40 Hindi/Kannada bills, stress set source |
| InvoiceBenchmark | https://huggingface.co/datasets/jngb-labs/InvoiceBenchmark | MIT | Bills whose printed maths is wrong (data files only) |
| SROIE | https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE | CC BY 4.0 (this copy) | Real scanned receipts |
| CORD v2 | https://huggingface.co/datasets/naver-clova-ix/cord-v2 | CC BY 4.0 | Real receipt photos with item rows |
| Stress set, wrong documents, 5 sample bills | made by this repository's scripts | Apache 2.0 | Bad scans, NOT_A_BILL, demo |

The datasets are not in this repository; `scripts/get_data.py` downloads them and records
the commit of each in `config/dataset_versions.json`. No real company bill, token or
personal data is used anywhere. Model: Patram 1.5 7B by BharatGen.

Licence: Apache 2.0 (see `LICENSE`).
