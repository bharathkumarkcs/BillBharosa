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

Picture: `samples/bill_01.png` is one of the five made-up sample bills; the check page
shows each value with its label, its reason and the readings that disagree.

## Quick start with the mock reader (no GPU)

```
python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.lock
copy .env.example .env
.venv\Scripts\python run.py
```

Open http://127.0.0.1:8080, type your name, and click "Load the sample bills". The mock
reader returns the samples' own answers, so it only shows how the product works.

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

The final results come from the full run on a GPU (package P7) and will be copied to
`results/final/`. They are not in this version yet.

An early check on real Patram answers exists for the 5 sample bills only (Kaggle, two T4
GPUs, no zoom items or totals reads, so V3 is partial). It is far too small to be a result;
see `HANDOFF.md`. Known failures on those bills: digits dropped from item totals where the
sample bill's columns overlap, one letter changed in a GST number, and a receipt "Amt"
column that the sample answer stores as taxable value.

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
