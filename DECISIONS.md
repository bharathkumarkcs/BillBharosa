# Decisions

Choices made where the BRD is silent (BRD section 1, rule 5). Newest last.

| ID | Package | Decision | Why |
|---|---|---|---|
| D-001 | P0 | The 5 sample bills in `samples/` are synthetic: `scripts/make_samples.py` draws them from answers written in the script. Bill 1 is the BRD sample bill (sections 6.1 and 7.5). Invented GST numbers have `ZZ` after the state code and pass the check digit. | P0 needs samples before any dataset is downloaded (P5). No real bill is used. They can be swapped for 5 public GST-set bills later. |
| D-002 | P0 | `ReaderBackend.ask(image, prompt, max_tokens)` takes a `Prompt(name, version, text)`, not a bare string. | The cache key needs the prompt version (BRD 10.2), and the mock needs to know which read is asked. |
| D-003 | P0 | Added `core/config.py` (not in the 14.1 list) to load `config/*` and the environment settings. | One place to read config, so lists stay in `config/` and not in code (BRD 7.2). |
| D-004 | P0 | Label `NOT_ON_BILL` is sent as status `abstain`. | The hackathon has only three statuses. A value that is not on the bill is counted as a "right abstain" in BRD 13.3. |
| D-005 | P0 | In the API, `flags` is a list of objects `{flag, settled, detail}`. | BRD 11.2 shows only an empty list. The page needs the exact suspicious text (5.2) and whether a flag is settled (lock rule). |
| D-006 | P0 | Item values use the BRD 6.1 field names, such as `line_items[].quantity`, with `item_no` counted from 1. | Keeps the BRD names unchanged (rule 4). |
| D-007 | P0 | `totals.tax_total`, `totals.discount` and `totals.other_charges` are needed "if printed", like the other totals. | BRD 6.1 says to read them when printed but gives no "Needed" value. |
| D-008 | P0 | Reason order (BRD 8.5) does not list `NOT_FOUND` or `BILL_MATHS_WRONG`. `NOT_FOUND` goes right after "cannot be read", and `BILL_MATHS_WRONG` right after "maths". | Both belong next to the closest reason in the list. |
| D-009 | P0 | For bills before 22 September 2025 the allowed GST rates are the new list plus 6, 12 and 28, as BRD 7.2 says. | Followed the BRD wording literally. |
| D-010 | P0 | State codes 25 (Daman and Diu) and 28 (Andhra Pradesh, old) count as real codes for G03. | Older GST numbers still carry them. |
| D-011 | P0 | `pytest-cov` was added for the 80% coverage check. Exact versions are pinned with `pip freeze` in `requirements.lock`. | BRD 14.3 rule 7 asks for a lock file. |
| D-012 | P0 | The mock reader answers by SHA-256 of a sample image. Any other image gets bill 1's answer. | Pages and tests then work with any uploaded file, without a GPU. |
| D-013 | P1 | `document_type` and `supply_type` are bill attributes, not scored values. | Read 2 is Markdown and there is no zoom read or proof rule for the type, so it could reach 75 points only at probability 1.0 and would lock nearly every bill. D03 still raises `NOT_A_BILL`. |
| D-014 | P1 | BRD 7.5 row "Grand total read as 220387": the test expects M05 **and M07** to fail. The blamed value and "maths says 220337.00" match the BRD. | The sample bill prints the amount in words, so M07 fails too. |
| D-015 | P1 | BRD 7.5 row "Item 2 quantity read as 7": quantity and rate are both blamed, as in the BRD. The maths gives quantity 2, and rate 12769.14 ÷ 7 = 1824.16. The BRD shows 6384.57 for the rate. | 6384.57 is the true rate, but no maths on the misread bill gives it. **Open question for the owner.** |
| D-016 | P1 | BRD 7.5 step 3: "a passing check of its own" means a passing proof rule (M01 to M07, G02). A value "explains all" failed checks only if its corrected number clears every failed maths check without making another check fail. | Without this, "IGST read as 0" would also blame CGST and SGST, which solve to the same number but break G04. |
| D-017 | P1 | A value starts as the reading most reads agree on. On a tie, read 1 wins (step 1). | Needed for "reads differ, zoom settles it" (BRD 8.2). |
| D-018 | P1 | On a receipt, values that are "Always" needed on a GST bill become "if printed", except supplier name, date and grand total. | BRD 6.1 names only those three for receipts. |
| D-019 | P1 | Item totals (`line_items[].total`) have no proving rule, so reads 1 and 2 alone give 74.6 points at probability 0.98. The zoom items read then runs for most bills. | Follows the BRD as written. Can be revisited when the pass mark is tuned in P7. |
| D-020 | P1 | M02 uses the item tax amounts that are printed (a missing one counts as 0, and at least one must be printed). M04 and M05 use CGST + SGST + IGST if any is printed, else `tax_total`. | Receipts and foreign bills print one tax number (BRD 6.1). |
| D-021 | P1 | G04 uses the CGST, SGST and IGST totals. Supplier state comes from the first two digits of the GST number, else the printed state code. With no place of supply, G04 is `not_applicable`. | A rule runs only when all its values are present (BRD 7). |
| D-022 | P1 | Two missing readings agree. Other text values (addresses, descriptions) are compared like names (90% similar). | BRD 6.6 covers only money, numbers, IDs, dates and names. |
| D-023 | P1 | When one read has no value, `READS_DIFFER` shows "nothing" as the other reading. | The reason text needs two readings. |
| D-024 | P1 | Blame from M08 and S04 shows reason `MATHS_MISMATCH`. Blame from G06 and G09 shows `GST_NUMBER_WRONG`. | Closest reason in BRD 8.5. |
| D-025 | P1 | On a bill with `SUSPICIOUS_TEXT`, every value that is not accepted shows that reason first. | It comes first in the BRD 8.5 order. |
| D-026 | P1 | Empty text, "null", "none" and "n/a" count as "not printed". | Models write these for missing values. |
| D-027 | P1 | A GST invoice from which no item rows were read is never `READY` (`no_items`). It stays `NEEDS_REVIEW` so a person looks, but it can still be approved. | Otherwise M01 to M04 cannot run and the bill could pass with no items (P1 review). |
| D-028 | P1 | Refines D-022: other text (addresses, descriptions) agrees only if its digits are the same and it is 90% similar. Amounts in words agree when they give the same number. Names keep the plain BRD rule (90% similar). | "12mm" against "16mm" must not count as agreeing (P1 review). |
| D-029 | P1 | Amounts that are malformed (bad digit groups, unbalanced brackets, non-ASCII digits, 1e15 or more) are not numbers. They stay as text and are compared exactly. Words that are not a proper number, or that mix digits and words, give no amount, so M07 is `not_applicable`. | A misread must never turn into a confident number (P1 review). |
| D-030 | P2 | Only the first page of a PDF is read in this version. Every page is still checked (S05). | Simplest option. Most bills fit on one page. Multi-page reading can come later. |
| D-031 | P2 | Added `core/answers.py` (JSON repair, S03, value spans and `min_prob`) and `core/markdown_match.py` (read-2 matching). Neither is in the 14.1 list. | Keeps `pipeline.py` small, and both can be tested on their own. |
| D-032 | P2 | A value's `min_prob` is the lowest token probability inside that value in read 1. If read 1 lacks the value, the zoom read's is used. With no probabilities, 0.8 is used (BRD 8.1). | BRD 6.4 gives one `min_prob` per value but does not say which read. |
| D-033 | P2 | Read 2 for names, GST numbers, dates and bill numbers: if the value is found in the page it is the same reading, otherwise read 2 has no reading. Only totals rows and item cells give an "other reading". | BRD 6.6 defines "other reading" only for totals rows. |
| D-034 | P2 | The cache key also hashes the prompt text, so the "Return only valid JSON" retry is cached on its own. | Otherwise a replay would return the broken first answer twice. |
| D-035 | P2 | The mock reader also recognises the page and band images that the pipeline makes from each sample. | The pipeline sends resized pages and bands, not the original file. |
| D-036 | P2 | `check.py` exits with 0 when done, 2 for a file problem, and 3 when Patram cannot be reached or does not answer. | Scripts can then tell the cases apart. |
| D-037 | P2 | Q01 thresholds: variance of the Laplacian below 60 is "blurred", and mean brightness below 70 (of 255) is "dark". | Starting values, to be checked on the validation split in P7. |
| D-038 | P2 | In `checks` output, item values are written like `line_items[2].quantity`. | Names the item without a separate column. |
| D-039 | P2 | When Patram is unreachable, the call is not retried and the bill becomes `FAILED` at once ("Try again" re-reads it). Other failed calls are tried twice more (BRD 10.5). | No point waiting 3 × 120 s for a tunnel that is down. |
| D-040 | P2 review | Patram text with NaN/Infinity, numbers too long or nesting too deep, or over 100,000 characters, counts as "not valid JSON": the read is asked once more, then has no values. | Text from Patram is untrusted. One bad answer must not stop the bill. |
| D-041 | P2 review | Every backend uses the model name `patram-1.5-7b` in the cache key. | Answers saved on Kaggle by `transformers_local` must replay with `cache_only` (BRD 10.4). |
| D-042 | P2 review | Images: EXIF turn applied; transparent pixels put on white; 16-bit grey scaled to 8-bit. Bands are cut from the full-size page and stop at 8,000 px high. | Phone photos and odd PNGs must look as a person sees them. A thin strip must not become a huge image. |
| D-043 | P2 review | In read 2, a "total amount" row with "before", "excl", "without", "taxable" or "sub total" is not the grand total. "Grand total" rows are tried first. "Unclear." with punctuation counts as an abstain word. The first answer of a JSON retry is stored as well. | A pre-tax total must not confirm a wrong grand total. Raw text is always kept (BRD 9.1). |
