"""Shared test setup.

The mock reader's sample answers and the page tests were written for pass mark 75. The real
mark in config/thresholds.yaml is chosen on the tune split (BRD 8.4, D-084) and may change,
so tests read a fixed TEST_PASS_MARK from the project's config folder instead. Other config
folders (tmp_path in tests) are read as they are.
"""

from __future__ import annotations

import pytest

from core import config

TEST_PASS_MARK = 75.0


@pytest.fixture(autouse=True)
def fixed_pass_mark(monkeypatch):
    real = config._load_pass_mark

    def load(config_dir):
        return TEST_PASS_MARK if config_dir == config.CONFIG_DIR else real(config_dir)

    monkeypatch.setattr(config, "_load_pass_mark", load)
    yield
