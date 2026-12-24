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
