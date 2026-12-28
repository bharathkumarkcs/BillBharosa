# Submission form text

Copy each part into the HackerEarth form.

## Title

BillBharosa: zero silent errors on Indian GST bills with Patram 1.5

## Theme

Track 3: Zero silent errors (Hugging Face model)

## Description

**BillBharosa reads Indian GST purchase bills with Patram 1.5 7B and stops every doubtful value before anyone approves the bill.**

An AI model can misread one digit of a bill and say nothing. In accounts work that silent error is paid, filed and claimed as tax credit. BillBharosa makes Patram's answers safe to trust without checking each one: every value comes back with a status, **accept**, **send for review** or **abstain**, and only proven values go through on their own.

**How it works**
1. **Read twice.** Patram reads the page as JSON and again as a Markdown copy of the page. The two reads must agree.
2. **Zoom on doubt.** The header, and any weak item or total, is read again on a zoomed crop of the page.
3. **Prove with code.** Totals must add up, CGST + SGST must match, the GSTIN check digit must pass, the state code must match, the dates must be real.
4. **Label every value.** Code, never Patram, decides: agreement + rules + Patram's token probability + its own abstention (`null`, `"UNREADABLE"`). Blurred pages need more points. Text on the page is data: a bill that tries to instruct the software is flagged and never approved on its own.

**Results (real Patram 1.5 answers, saved and replayable without a GPU)**

| | Patram alone (V0) | BillBharosa (V4) |
|---|---|---|
| Test split: 1,138 bills, 39,443 values | 91.6% right when accepted | **99.84% right** |
| Silent errors | 2,704 | **41** |
| Accepted with no person | 82.1% | 64.2% |
| Fresh GST bills, scored once with frozen rules (3,982 values) | 247 wrong | **1 wrong** (70.2% accepted) |
| Hidden instructions obeyed (24 attack bills) | 3 | **0** |

- Benchmarks: Indian GST invoices, SROIE, CORD v2, InvoiceBenchmark, plus our own stress set (342 bills: blur, tilt, low resolution, photocopy, dark, fold) and 10 wrong documents.
- Bad scans: blurred pages 718 → 10 silent errors, tilted 304 → 5, the other damages to 0 or 1.
- Fair baselines: Patram alone, and Patram's own confidence cut to accept the same number of values (1,276 wrong against our 41).
- Every version V0 → V4 is measured on the same bills; the trade-off chart and the failures are in the repository.

**The product:** a web app with no login. Upload bills, see each bill's journey (received, read by Patram, checked by code, settle values, approve), settle only the few values BillBharosa is unsure of, approve, reject or send back, keep a full history, and export approved bills to CSV or Excel for Tally.

Built on Patram 1.5 7B by BharatGen (Apache 2.0). Only public or synthetic documents are used.

## Repository URL

https://github.com/bharathkumarkcs/BillBharosa

## Demo Link

https://github.com/bharathkumarkcs/BillBharosa#quick-start-with-the-mock-reader-no-gpu

## Instructions to Run

1. Install Python 3.12, then in the project folder:
   - Windows: `python -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements.lock`
   - Linux/macOS: `python3 -m venv .venv` then `.venv/bin/python -m pip install -r requirements.lock`
2. Copy `.env.example` to `.env` (keeps `READER_BACKEND=mock`, no GPU needed).
3. Start the app: `.venv\Scripts\python run.py` (Linux/macOS: `.venv/bin/python run.py`).
4. Open http://127.0.0.1:8080 and click **Try BillBharosa**. No login; the five sample bills load at once. Open a bill, settle the flagged values, approve, then see History and Test results.
5. Without a Patram server the demo reads only the five sample bills; any other bill is marked "could not be read" with a clear message. To read your own bills, start Patram 1.5 on a GPU (README, "GPU setup") and set `READER_BACKEND=vllm_http`.
6. Repeat the published numbers without a GPU: unzip `patram_answers_all.zip` (GitHub release, or the Additional File) in the project folder, run `python scripts/get_data.py --yes`, then `python evaluate.py --mode full --backend cache_only --split test --run-name final_v4b`.
7. Tests: `python -m pytest` (645 tests).

## Snapshots

Upload the PNG files in `snapshots/` (each under 3 MB).

## Source Code

`release/BillBharosa_source.zip`

## Additional File

`release/patram_answers_all.zip` (22 MB: the saved Patram answers behind every number, for re-running without a GPU)
