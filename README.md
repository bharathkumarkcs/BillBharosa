# BillBharosa

Reads GST bills with Patram 1.5, checks every value with code, and stops a doubtful
value before anyone approves the bill. An entry for Track 3 (Zero silent errors) of the
Patram Innovision Hackathon by BharatGen.

Work in progress. The full README (quick start, GPU setup, results, datasets and
licences) is written in package P8. See `BRD.md` for the requirements.

## Run the tests (no GPU needed)

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.lock
.venv\Scripts\python -m pytest
```

Licence: Apache 2.0 (see `LICENSE`).
