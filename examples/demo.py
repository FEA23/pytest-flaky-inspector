"""Run with python -m pytest examples/demo.py --reruns 1 --flaky-ci."""

import pytest

attempts = 0


def test_retries_once():
    global attempts
    attempts += 1
    assert attempts > 1, "Synthetic first-attempt failure"


def test_stable():
    assert sum([1, 2]) == 3


@pytest.mark.skip(reason="Synthetic skip")
def test_skipped():
    pass
