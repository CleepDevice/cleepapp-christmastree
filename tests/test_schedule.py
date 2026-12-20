#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging

import pytest

from backend.schedule import (
    DEFAULT_DAYS,
    normalize_days,
    should_be_on,
)
from cleep.libs.tests.common import get_log_level

LOG_LEVEL = get_log_level()


@pytest.fixture(autouse=True)
def configure_logging():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
    )


def _schedule(**overrides):
    data = {
        "enabled": True,
        "time_on": {"hour": 17, "minute": 0},
        "time_off": {"hour": 23, "minute": 0},
        "days": dict(DEFAULT_DAYS),
    }
    data.update(overrides)
    return data


def test_disabled_returns_none():
    assert should_be_on(18, 0, 0, _schedule(enabled=False)) is None


def test_same_day_window():
    sched = _schedule()
    # Monday 17:00–23:00
    assert should_be_on(16, 59, 0, sched) is False
    assert should_be_on(17, 0, 0, sched) is True
    assert should_be_on(22, 59, 0, sched) is True
    assert should_be_on(23, 0, 0, sched) is False


def test_inactive_weekday():
    days = normalize_days({"mon": False, "tue": True})
    sched = _schedule(days=days)
    assert should_be_on(18, 0, 0, sched) is False  # Monday
    assert should_be_on(18, 0, 1, sched) is True  # Tuesday


def test_overnight_window():
    sched = _schedule(
        time_on={"hour": 18, "minute": 0},
        time_off={"hour": 1, "minute": 0},
        days=normalize_days({"mon": True, "tue": False}),
    )
    # Monday evening → on
    assert should_be_on(18, 0, 0, sched) is True
    assert should_be_on(23, 30, 0, sched) is True
    # Tuesday early morning continues Monday's window
    assert should_be_on(0, 30, 1, sched) is True
    assert should_be_on(1, 0, 1, sched) is False
    # Tuesday evening → off (tue not selected)
    assert should_be_on(18, 0, 1, sched) is False


def test_degenerate_window_always_off():
    sched = _schedule(
        time_on={"hour": 12, "minute": 0},
        time_off={"hour": 12, "minute": 0},
    )
    assert should_be_on(12, 0, 0, sched) is False
    assert should_be_on(15, 0, 0, sched) is False
