"""Sample bills must print every table cell apart (first Kaggle run, D-062).

The old layout put columns at fixed places, so "1021.20+1021.20" ran into the total
"19062.40" and Patram read the total as 1062.40.
"""

from __future__ import annotations

import json

import pytest
from PIL import Image

from scripts import make_samples as ms

NAMES = sorted(ms.SAMPLES)


def _tables(answer):
    if answer["document_type"] == "receipt":
        return [ms.receipt_table(answer)], ms.RECEIPT_WIDTH
    return [ms.invoice_table(answer)], ms.INVOICE_WIDTH


@pytest.mark.parametrize("name", NAMES)
def test_every_column_ends_before_the_next_starts_and_inside_the_page(name):
    font = ms.font(ms.FONT_SIZE)
    tables, width = _tables(ms.SAMPLES[name])
    for rows in tables:
        xs = ms.column_positions(rows, font, width)
        widths = [max(ms.text_width(r[i], font) for r in rows) for i in range(len(xs))]
        for i in range(len(xs) - 1):
            assert xs[i] + widths[i] + ms.MIN_GAP <= xs[i + 1], (name, rows[0][i])
        assert xs[-1] + widths[-1] <= width - ms.MARGIN, name


@pytest.mark.parametrize("name", NAMES)
def test_samples_on_disk_are_the_current_drawing_and_answers(name):
    answer = ms.SAMPLES[name]
    drawn = ms.draw(answer)
    with Image.open(ms.OUT / f"{name}.png") as on_disk:
        assert on_disk.size == drawn.size
        assert on_disk.convert("RGB").tobytes() == drawn.convert("RGB").tobytes()
    assert json.loads((ms.OUT / f"{name}.json").read_text(encoding="utf-8")) == answer


def test_too_wide_a_table_is_refused():
    font = ms.font(ms.FONT_SIZE)
    with pytest.raises(ValueError):
        ms.column_positions([["x" * 200, "y" * 200]], font, ms.INVOICE_WIDTH)
