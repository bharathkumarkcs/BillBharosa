# BillBharosa: zero silent errors when reading GST bills with Patram 1.5

Patram Innovision, Track 3. Every number comes from `results/final_v4b/` (real Patram 1.5
answers, test split). Where to look: `docs/JUDGES.md`.

## 1. Problem

An accounts clerk checks every purchase bill: GST number, invoice number, date, taxable
value, CGST, SGST, IGST, items and total. A vision model can read the bill, but when it
misreads one digit, nothing on screen looks wrong and the bill is approved with a mistake.
Track 3 asks for zero such silent errors. BillBharosa reads the bill with Patram 1.5 7B and
lets code, not the model, decide which values may be accepted.

## 2. Approach

1. **Several reads.** Patram reads each page as JSON, as a Markdown copy, and as a zoomed
   header band; zoomed item and total bands only for values still below the pass mark.
   Patram may abstain: `null` (not printed) or `"UNREADABLE"`; code keeps both as signals.
2. **One label per value:** Accept, Review, Abstain or Not on bill. Points come from agreement
   between reads (up to 50), a rule that proves the value (30: GST number check digit and
   state code, CGST = SGST, intra- vs inter-state, rate slabs, dates, bill maths) and
   Patram's own token probability (20). Pass mark 80, the lowest with 99.5% right on the tune
   split (290 bills), chosen before any test result.
3. **Safe approval.** A bill is approved only when every needed value is accepted or settled
   by a person; every action is kept in a log that cannot be changed.
4. **Page text is data.** A bill that tries to instruct the software is flagged and never
   ready on its own.

Versions on the same saved answers: V0 Patram alone, V1 two reads must agree, V2 one read
plus all rules, V3 BillBharosa frozen before the test, V4 BillBharosa after the test audit.

## 3. Results

Test split: 1,138 bills, 39,443 values, every field counted (names, addresses and items too):
GST invoices 197, SROIE 361, CORD v2 100, InvoiceBenchmark 64, Hindi/Kannada 40, attack 24,
and our stress set of 342 damaged copies (blur, tilt, low resolution, photocopy, dark, fold).
Answers came from a free Kaggle notebook (2 x T4, fp16, temperature 0) and are saved, so
`python evaluate.py --mode full --backend cache_only --split test` repeats every number with
no GPU.

| Version | Accepted | Right when accepted | Recall | Silent errors | Sent to a person |
|---|---|---|---|---|---|
| V0 Patram alone | 82.1% | 91.6% | 90.4% | 2,704 | 0% |
| V1 two reads agree | 70.1% | 95.7% | 80.6% | 1,201 | 12.0% |
| V2 rules, one read | 37.3% | 95.6% | 42.8% | 645 | 44.8% |
| V3 frozen before the test | 36.7% | 99.45% | 43.9% | 79 | 47.4% |
| **V4 final** | **64.2%** | **99.84%** | **77.2%** | **41** | 19.1% |

- **Matched baseline.** Patram's own confidence, cut to accept as many values, lets through
  515 wrong values at V3's share and 1,276 at V4's.
- **GST bills:** V4 accepts 70.8% at 99.95% right (4 wrong of 8,774); photos 66.5%.
- **Fewer silent errors than Patram alone on every set**, for V3 and V4.
- **Bad scans (stress set):** silent errors 1,671 to 17 at 99.9% right; blur 718 to 10,
  tilt 304 to 5, low resolution 196 to 1, photocopy 155 to 1, dark and fold to 0.
- **Whole bills:** 13.4% of bills need no person, none with a mistake; 0 of 24 hidden
  instructions obeyed (23 flagged); 22 of 27 wrong totals flagged (1 false alarm); 9 of 10
  non-bills caught. 38 of 1,128 pages (3.4%) hold any wrong accepted value.

| Goal | Target | V3 | V4 |
|---|---|---|---|
| Right when accepted, GST | 99.5% | 99.98% | 99.95% |
| Accepted, clean and scanned GST | 80% | 41.1% **no** | 73.9% **no** |
| Accepted, phone photos | 60% | 38.3% **no** | 66.5% yes |
| Wrong totals flagged | 90% | 0% **no** | 81.5% **no** |

**Fresh held-out check.** 90 new GST bills, picked by hash before any read and scored once with the
rules frozen by hash: V4 accepts 70.2% at 99.97% right, **1 wrong of 3,982** (V3 2, Patram alone
247); recall 85.7%; a third of the bills need no person, none with a mistake (`results/fresh_gst/`).

**V4's test numbers are not a clean held-out result.** After the first test run an audit fixed scoring bugs
for every version (names compared with capitals, tax 0 vs not printed, dates with a time)
and added read repairs, a stricter pass mark on blurred pages and probabilities for Hindi and
Kannada letters that Patram writes over several tokens (DECISIONS D-087 to D-099). V3's
decisions did not change; the fresh GST check above is the clean result for V4.

## 4. Failures

The 41 V4 silent errors (`results/final_v4b/failures/`): damaged copies where all three
reads repeat the same smudged digit (17); SROIE receipts (15, mostly shop names where the
key holds the legal company name; 3 are key typos where Patram read the page right, still
counted wrong); buyer state codes worked out from "Place of Supply" that the key calls not
printed (6, inside the counts above and below); GST 4; Hindi/Kannada 3; InvoiceBenchmark 2
(gross vs net). Real photos stay hard: CORD receipts are 100% right when accepted but only
6% are accepted; thermal GST bills 41%.

## 5. Next steps

Run the fresh SROIE and CORD bills; flag the 5 wrong totals still missed; check Hindi and Kannada letters
against the page copy; try real, masked company bills with permission.

## Data and licences

Indian GST invoices (Divya52, CC BY 4.0), InvoiceBenchmark (jngb-labs, MIT), SROIE
(jsdnrs copy, CC BY 4.0), CORD v2 (naver-clova-ix, CC BY 4.0); stress, wrong-document and
sample bills are made by this repository. No real company bill, token or personal data is
used. Model: Patram 1.5 7B by BharatGen.
