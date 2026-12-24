"""Read 2 as Patram 1.5 really writes it (first Kaggle run, 2026-12-24).

Patram returned Markdown pipe tables, not HTML tables, joined quantity and unit in one
cell ("80 MTR") and CGST and SGST in one column ("1021.20+1021.20"). See D-061.
"""

from __future__ import annotations

from core.markdown_match import match_read2, parse_page
from core.schema import FIELD_BY_NAME

VTYPES = {name: spec.vtype for name, spec in FIELD_BY_NAME.items()}

PATRAM_READ2 = """```markdown
# TAX INVOICE

| # | Description | HSN/SAC | Qty | Rate | Taxable | GST% | CGST+SGST | Total |
|---|---|---|---|---|---|---|---|---|
| 1 | Polyester blend fabric | 5407 | 80 MTR | 212.75 | 17020.00 | 12 | 1021.20+1021.20 | 1062.40 |
| 2 | Cotton thread cones | 5204 | 40 PCS | 96.25 | 3850.00 | 12 | 231.00+231.00 | 312.00 |

Taxable Value 20,870.00
**Grand Total Rs 23,374.00**
```"""

ITEM = "line_items[]."


def _ref(key: str, n: int = 1):
    return (ITEM + key, n)


def test_pipe_table_rows_are_parsed_without_the_separator_row():
    page = parse_page(PATRAM_READ2)
    assert page.rows[0][1] == "Description"
    assert page.rows[1][:2] == ("1", "Polyester blend fabric")
    assert len(page.rows) == 3


def test_item_values_are_found_in_a_pipe_table():
    cands = {_ref("description"): "polyester blend fabric", _ref("hsn_sac"): "5407",
             _ref("rate"): "212.75", _ref("taxable_value"): "17020.00",
             _ref("gst_rate"): "12", _ref("description", 2): "cotton thread cones",
             _ref("rate", 2): "96.25"}
    got = match_read2(PATRAM_READ2, cands, VTYPES)
    assert got == cands


def test_quantity_with_unit_in_one_cell_matches_the_quantity():
    got = match_read2(PATRAM_READ2, {_ref("quantity"): "80", _ref("quantity", 2): "40"},
                      VTYPES)
    assert got == {_ref("quantity"): "80", _ref("quantity", 2): "40"}


def test_joined_cgst_sgst_column_gives_both_amounts():
    cands = {_ref("cgst_amount"): "1021.20", _ref("sgst_amount"): "1021.20",
             _ref("sgst_amount", 2): "231.00"}
    assert match_read2(PATRAM_READ2, cands, VTYPES) == cands


def test_a_different_total_in_the_table_is_the_other_reading():
    got = match_read2(PATRAM_READ2, {_ref("total"): "19062.40"}, VTYPES)
    assert got[_ref("total")] == "1062.40"


def test_html_tables_still_work():
    html_page = ("<table><tr><th>Description</th><th>Qty</th><th>Rate</th></tr>"
                 "<tr><td>Pen</td><td>2</td><td>10.00</td></tr></table>")
    got = match_read2(html_page, {_ref("quantity"): "2", _ref("rate"): "10.00"}, VTYPES)
    assert got == {_ref("quantity"): "2", _ref("rate"): "10.00"}


def test_padded_totals_row_is_not_an_item():
    page = ("| Description | Qty | Rate | Amount |\n|:-:|---|---|---|\n"
            "| Cloth | 80 MTR | 10 | 800 |\n|  |  | Total | 800 |\n")
    got = match_read2(page, {_ref("quantity"): "80", _ref("taxable_value", 2): "800"}, VTYPES)
    assert got == {_ref("quantity"): "80", _ref("taxable_value", 2): None}


def test_one_dash_separator_and_escaped_pipe():
    rows = parse_page("| Item | Qty |\n|:-:|-|\n| A\\|B | 2 |\n").rows
    assert rows == (("Item", "Qty"), ("A|B", "2"))

