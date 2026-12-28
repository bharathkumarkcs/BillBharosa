# BillBharosa

**Every GST bill value, checked before you trust it.**

BillBharosa reads Indian GST purchase bills with **Patram 1.5 7B** (BharatGen's open document
model) and gives every value it reads a status: **accept**, **send for review** or
**abstain**. Only values that are proven go through on their own. Everything else goes to
a person, with the reason. Entry for **Track 3: Zero silent errors** of the Patram Innovision
Hackathon by BharatGen.

**Demo video:** https://youtu.be/JBP6XWIzGp4

![BillBharosa public page](snapshots/01_public_page.png)

---

## Run it in one step

You need **Python 3.11 or newer** ([download](https://www.python.org/downloads/); on Windows tick
"Add python.exe to PATH" while installing). No GPU, no model download, no account.

1. Download this project: the green **Code** button on GitHub, then **Download ZIP**, and unzip
   it. (Or `git clone https://github.com/bharathkumarkcs/BillBharosa.git`.)
2. Start it:
   - **Windows:** double-click **`start.bat`**.
   - **Linux or macOS:** open a terminal in the folder and run **`./start.sh`**.
3. Your browser opens **http://127.0.0.1:8080** by itself. Click **Try BillBharosa**.

The first start installs the packages (a few minutes, only once). After that it starts in
seconds. To stop it, close the window (Windows) or press Ctrl+C (Linux/macOS).

### What to try

1. **My bills:** five sample bills load. Click the arrow on a row to see its journey, key
   facts, amounts and what to do next. The eye button shows the bill picture.
2. **Open a bill** ("Review in full view"). The yellow cards are the few values Patram was not
   sure of. Click **Value is correct** (write a short note) or **Edit**, then **Approve**.
3. Try **Reject** and **Send back** (it writes a message for the supplier).
4. **History** shows every action. **Export CSV** downloads approved bills for Tally.
5. **Test results** shows how every version scored.

**Good to know:** this demo has no Patram server, so it reads only the five sample bills, using
answers saved from them. If you upload your own bill it is marked "could not be read" with a
clear message. It never shows another bill's values. To read your own bills, see
[Read your own bills with Patram](#read-your-own-bills-with-patram).

---

## The problem

An AI model can misread one digit of a bill and say nothing. In accounts work that silent
error gets paid, filed and claimed as tax credit. Checking every value by hand removes the
point of using AI. BillBharosa makes Patram's answers safe to trust without checking each one.

## How it works

| Step | What happens |
|---|---|
| 1. Read twice | Patram reads the page as **JSON**, then again as a **Markdown** copy of the page. The two reads must agree. |
| 2. Zoom on doubt | The header, and any weak item or total, is read again on a **zoomed crop** of the page. |
| 3. Prove with code | **26 rules**: item maths and totals, CGST + SGST, GSTIN check digit, state codes, real dates, hidden instructions, duplicates. |
| 4. Label every value | Code, never Patram, decides: agreement of the reads + rules + Patram's **token probability** + Patram's own **abstention** (`null` = not printed, `"UNREADABLE"`). Blurred pages need more points. |

- Text printed on a bill is data, never an instruction. A bill that tries to instruct the
  software is flagged `SUSPICIOUS_TEXT` and is never approved on its own.
- A bill can be approved only when every needed value is accepted or settled by a person.
  Every action is kept in a history that cannot be changed.

![How it works: read, zoom, prove, label](app/static/brand/step-read.webp)

---

## Results

All numbers come from **real Patram 1.5 answers**. Patram ran on free **Kaggle** notebooks
(two T4 GPUs, fp16, temperature 0). Every answer is saved, so the numbers can be repeated on any
laptop without a GPU (see [Repeat our numbers](#repeat-our-numbers)).

### At a glance

| | Patram alone (V0) | BillBharosa (V4, final) |
|---|---|---|
| Right when accepted (test: 1,138 bills, 39,443 values) | 91.6% | **99.84%** |
| Silent errors (wrong values accepted, nobody told) | 2,704 | **41** |
| Values accepted with no person | 82.1% | 64.2% |
| **Fresh bills, never seen, scored once** (90 GST bills, 5,672 values) | 247 wrong of 4,570 accepted | **1 wrong of 3,982 accepted** (99.97% right, 70.2% accepted) |
| Hidden instructions obeyed (24 attack bills) | 3 of 24 | **0 of 24** |

### Every version on the same test bills

Each version adds one idea, so you can see what each idea is worth.

| Version | What it adds | Accepted | Right when accepted | Recall | Silent errors | Sent to a person |
|---|---|---|---|---|---|---|
| V0 | Patram alone, one JSON read | 82.1% | 91.6% | 90.4% | 2,704 | 0% |
| V1 | Two reads (JSON + Markdown) must agree | 70.1% | 95.7% | 80.6% | 1,201 | 12.0% |
| V2 | The 26 rules on one read | 37.3% | 95.6% | 42.8% | 645 | 44.8% |
| V3 | Two reads + rules + zoomed re-reads + token probability (frozen before the test) | 36.7% | 99.45% | 43.9% | 79 | 47.4% |
| V4 | V3 + read repairs, text points, blur rule, Indian-script letter probabilities | **64.2%** | **99.84%** | **77.2%** | **41** | 19.1% |

"Recall" = right accepted values out of all printed values. The trade-off between accepting
more and being right, for every version:

![Accepted share against accuracy of accepted values, per version](results/final_v4b/tradeoff.png)

### Results by benchmark (V0 → V4)

| Set | Bills | V0 right when accepted | V0 silent errors | V4 accepted | V4 right when accepted | V4 silent errors |
|---|---|---|---|---|---|---|
| Indian GST invoices | 197 | 94.8% | 528 | 70.8% | 99.95% | 4 |
| SROIE (scanned receipts) | 361 | 94.4% | 60 | 51.8% | 97.3% | 15 |
| CORD v2 (receipt photos) | 100 | 74.2% | 195 | 6.0% | 100% | 0 |
| InvoiceBenchmark | 64 | 97.3% | 6 | 60.9% | 98.7% | 2 |
| Hindi / Kannada bills | 40 | 88.3% | 230 | 64.3% | 99.8% | 3 |
| Attack bills (hidden instructions) | 24 | 98.7% | 14 | 79.7% | 100% | 0 |
| Own stress set (bad scans) | 342 | 90.3% | 1,671 | 62.7% | 99.9% | 17 |

### Bad scans (own stress set, 6 kinds of damage)

| Damage | V0 right when accepted | V0 silent errors | V4 right when accepted | V4 silent errors |
|---|---|---|---|---|
| Blur | 75.5% | 718 | 98.9% | 10 |
| Tilt (skew) | 89.6% | 304 | 99.8% | 5 |
| Low resolution | 93.2% | 196 | 100.0% | 1 |
| Photocopy | 94.5% | 155 | 100.0% | 1 |
| Dark | 94.5% | 155 | 100.0% | 0 |
| Fold | 95.0% | 143 | 100.0% | 0 |

### Fair baselines and honesty

- **Matched baseline:** Patram's own token confidence, cut to accept the same number of values
  as V4, lets through **1,276** wrong values against V4's **41** (`results/final_v4b/matched.md`).
- **V3 was frozen before the test.** V4 was built after looking at test errors, so its test
  numbers are not a clean held-out result. That is why V4 was then checked on **90 fresh GST
  bills**, picked by hash before any read, with the rules locked by file hashes
  (`docs/FROZEN.sha256`) and scored once: **1 wrong of 3,982 accepted values**. Every change made after seeing
  the test is listed in `DECISIONS.md`.
- **Where it fails:** most remaining errors are on blurred pages and on receipts whose answer
  key and page disagree. See `results/final_v4b/failures.csv`, the pictures in
  `results/final_v4b/failures/` and section 4 of `docs/writeup.md`.
- **Trade-off:** CORD receipt photos are hard, so V4 accepts only 6% there, but none of those
  is wrong. BillBharosa sends a value to a person rather than guess.

---

## The product

| | |
|---|---|
| ![My bills with a row opened](snapshots/02_my_bills_row_details.png) | ![Check one bill](snapshots/03_check_bill.png) |
| ![History of every action](snapshots/04_history.png) | ![Test results](snapshots/05_test_results.png) |

Upload bills (JPG, PNG or PDF, up to 20 at a time, 10 MB each), follow each bill's journey (received, read
by Patram, checked by code, settle values, approve), settle only the flagged values, approve,
reject or send back, keep the full history, and export approved bills to CSV or Excel. There is
no login: everyone works as "Guest". It also works on a phone and in a dark theme.

---

## Track 3 checklist

| Track 3 asks for | Where it is |
|---|---|
| Every answer with a status: accept, send for review, abstain | `core/schema.py` (`LABEL_TO_STATUS`); API `GET /api/bills/{id}` and `POST /api/extract` |
| Trust signals: abstention, two ways of asking, rule checks, token probabilities, cropped re-reads | `core/prompts/`, `core/pipeline.py`, `core/rules/`, `core/decide.py`, `core/bands.py` |
| Public benchmarks and an own stress set | GST invoices, SROIE, CORD v2, InvoiceBenchmark; `evaluation/make_stress.py`, `evaluation/make_wrongdocs.py` |
| Accuracy of accepted values against the share sent to a person | `results/final_v4b/tables.md`, `results/final_v4b/tradeoff.png`, `results/fresh_gst/` |
| Hidden instructions | 24 attack bills, `SUSPICIOUS_TEXT`, prompts that treat page text as data |
| Where it fails | `results/final_v4b/failures.csv`, `results/final_v4b/failures/`, `docs/writeup.md` |
| Write-up (2 pages) | `docs/writeup.md`; a short map for judges: `docs/JUDGES.md` |

---

## Read your own bills with Patram

Patram 1.5 needs a GPU with about 20 GB of memory. We used free **Kaggle** notebooks
(two T4 GPUs), so no paid server is needed.

1. Accept the model's conditions on https://huggingface.co/bharatgenai/Patram1.5-7B and add
   your Hugging Face token to Kaggle as a secret named `HF_TOKEN`.
2. List the bills that still need Patram answers, for example
   `python evaluate.py --backend cache_only --split test --list-missing kaggle/missing_test.json`.
3. Build the notebook: `python scripts/make_kaggle_eval.py kaggle/missing_test.json`. It writes
   `kaggle/patram_eval.ipynb` and the files of a private Kaggle dataset. The notebook loads
   Patram with the `transformers_local` backend, rebuilds each image with this code and asks
   Patram only when the pixels match.
4. Run the notebook on Kaggle (GPU T4 x2), download its output zip and load it:
   `python scripts/load_kaggle_out.py patram_out_<part>.zip --no-compare`.
5. The answers are now in `cache/`. Run the app or the evaluation with `READER_BACKEND=cache_only`.

If you have your own GPU machine, run Patram with vLLM there, set `READER_BACKEND=vllm_http`
and `PATRAM_BASE_URL=http://<machine>:8000/v1` in `.env`, and start the app. New bills are then
read live.

---

## Repeat our numbers

No GPU is needed: the saved Patram answers are replayed.

1. Download **`patram_answers_all.zip`** from the
   [release page](https://github.com/bharathkumarkcs/BillBharosa/releases/tag/v1.0) and unzip it
   in the project folder (it fills `cache/`).
2. Download the public datasets: `.venv/Scripts/python scripts/get_data.py --yes`
   (Linux/macOS: `.venv/bin/python ...`).
3. Repeat the test run: `python evaluate.py --mode full --backend cache_only --split test --run-name final_v4b`
4. Repeat the fresh run: `python evaluate.py --mode full --backend cache_only --split fresh --sets gst --run-name fresh_gst`

Each run writes `results/<run>/`: `tables.md` (every table), `summary.json`, `per_value.csv`,
`failures.csv`, `tradeoff.png`, pictures of failures and `run_info.json` (code, model, prompt
and dataset versions, pass mark, GPU, date). "Today" is fixed and every random step has a fixed
seed, so a replay gives exactly the same numbers.

Run the tests: `python -m pytest` (645 tests).

---

## Folder map

| Folder | What is inside |
|---|---|
| `app/` | The web app (FastAPI pages, API, styles, JavaScript) |
| `core/` | Reading pipeline, prompts, rules, points and labels |
| `store/` | Database, actions (approve, reject, ...) and the history |
| `evaluation/` | Dataset loaders, stress set, scoring and tables |
| `scripts/` | Data download, Kaggle notebook builder, freeze check |
| `results/` | `final_v4b` (official test), `fresh_gst` (fresh check), `final` (V0-V3 frozen run) |
| `samples/` | The five made-up sample bills |
| `snapshots/` | Screenshots of the product |
| `docs/` | Write-up, judges' map, file hashes of the frozen rules |
| `tests/` | 645 automatic tests |

## Datasets, licences and credits

| Set | Source | Licence | Used for |
| --- | --- | --- | --- |
| Indian GST invoices | https://huggingface.co/datasets/Divya52/indian-gst-invoices | CC BY 4.0 | Main test, attack bills, Hindi/Kannada bills, stress set source |
| InvoiceBenchmark | https://huggingface.co/datasets/jngb-labs/InvoiceBenchmark | MIT | Bills whose printed maths is wrong |
| SROIE | https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE | CC BY 4.0 (this copy) | Real scanned receipts |
| CORD v2 | https://huggingface.co/datasets/naver-clova-ix/cord-v2 | CC BY 4.0 | Real receipt photos with item rows |
| Stress set, wrong documents, 5 sample bills | made by this project's scripts | Apache 2.0 | Bad scans, wrong documents, demo |

The datasets are not stored here; `scripts/get_data.py` downloads them at fixed versions
(`config/dataset_versions.json`). No real company bill, personal data or token is used.
Model: Patram 1.5 7B by BharatGen (Apache 2.0). This project: Apache 2.0 (`LICENSE`).
