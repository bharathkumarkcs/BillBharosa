"""F2: scripts/choose_pass_mark.py picks the pass mark as BRD 8.4 says."""

from __future__ import annotations

from datetime import date

from core import config
from scripts import choose_pass_mark as cp


def _pts(*pairs):
    return [{"pass_mark": m, "accepted_share": 0.5, "accuracy": a} for m, a in pairs]


def test_lowest_mark_that_reaches_the_target():
    points = _pts((80, 0.996), (0, 0.97), (50, 0.995), (90, 1.0))
    assert cp.choose(points) == 50


def test_none_accuracy_is_skipped_and_no_mark_gives_none():
    assert cp.choose(_pts((0, None), (10, 0.999))) == 10
    assert cp.choose(_pts((0, 0.9), (100, None))) is None


def test_every_mark_from_0_to_100_is_tried():
    assert cp.MARKS[0] == 0 and cp.MARKS[-1] == 100 and len(cp.MARKS) == 101


def test_tune_sets_are_the_tune_split_only():
    assert set(cp.TUNE_SETS.split(",")) == {"gst", "sroie", "cord"}


def test_written_thresholds_load(tmp_path):
    for name in ("settings.yaml", "gst_rates.yaml", "state_codes.yaml", "safety_patterns.txt"):
        (tmp_path / name).write_bytes((config.ROOT / "config" / name).read_bytes())
    text = cp.thresholds_text(82.0, date(2026, 12, 25), "0.1.0+abc", "tune split")
    (tmp_path / "thresholds.yaml").write_text(text, encoding="utf-8", newline="\n")
    assert config.load_pass_mark(tmp_path) == 82.0
    assert "chosen_on: 2026-12-25" in text and "code_version: 0.1.0+abc" in text


def test_exact_mark_replays_each_candidate_and_steps_up(monkeypatch):
    from evaluation import runner

    replayed = []
    accuracy = {60: 0.990, 61: 0.996, 75: 1.0}

    class Run:
        error = None

    def fake_read_all(bills, reader, settings, mark, today):
        replayed.append(mark)
        return [Run()]

    def fake_tradeoff(runs, settings, today, marks, names):
        (m,) = marks
        return {"V3": [{"pass_mark": m, "accepted_share": 0.5, "accuracy": accuracy.get(m, 0.9)}]}

    monkeypatch.setattr(runner, "read_all", fake_read_all)
    monkeypatch.setattr(runner, "tradeoff", fake_tradeoff)
    mark, point = cp.exact_mark(60, 75, [Run()], [], None)
    assert mark == 61 and point["accuracy"] == 0.996
    assert replayed == [60.0, 61.0]


def test_exact_mark_uses_the_zoom_run_at_the_zoom_mark(monkeypatch):
    from evaluation import runner

    monkeypatch.setattr(runner, "read_all", lambda *a: (_ for _ in ()).throw(AssertionError))
    monkeypatch.setattr(runner, "tradeoff", lambda r, s, t, marks, n: {
        "V3": [{"pass_mark": marks[0], "accepted_share": 0.4, "accuracy": 0.999}]})
    assert cp.exact_mark(75, 75, [], [], None)[0] == 75


def test_intake_refusals_are_not_missing_answers():
    from types import SimpleNamespace as NS
    runs = [NS(error=None), NS(error="FileNotAllowed: the file is larger than 10 MB"),
            NS(error="CacheMiss: no saved answer")]
    assert cp.missing_answers(runs) == 1
