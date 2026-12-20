# -*- coding: utf-8 -*-
"""
On/off schedule helpers for the RGB Xmas Tree.

Weekdays use Python's weekday index (0=Monday … 6=Sunday) and short keys
compatible with alarmclock: mon, tue, wed, thu, fri, sat, sun.
"""

from __future__ import annotations

WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

DEFAULT_DAYS = {
    "mon": True,
    "tue": True,
    "wed": True,
    "thu": True,
    "fri": True,
    "sat": True,
    "sun": True,
}

DEFAULT_TIME_ON = {"hour": 17, "minute": 0}
DEFAULT_TIME_OFF = {"hour": 23, "minute": 0}


def normalize_time(value, fallback):
    """Return {hour, minute} with ints clamped to valid ranges."""
    if not isinstance(value, dict):
        value = fallback
    try:
        hour = int(value.get("hour", fallback["hour"]))
        minute = int(value.get("minute", fallback["minute"]))
    except (TypeError, ValueError):
        return dict(fallback)
    return {
        "hour": max(0, min(23, hour)),
        "minute": max(0, min(59, minute)),
    }


def normalize_days(value):
    """Return a full days dict with bools for every weekday key."""
    src = value if isinstance(value, dict) else {}
    return {key: bool(src.get(key, False)) for key in WEEKDAY_KEYS}


def is_valid_time(value):
    if not isinstance(value, dict):
        return False
    try:
        hour = int(value["hour"])
        minute = int(value["minute"])
    except (KeyError, TypeError, ValueError):
        return False
    return 0 <= hour <= 23 and 0 <= minute <= 59


def is_valid_days(value):
    if not isinstance(value, dict):
        return False
    return all(key in value for key in WEEKDAY_KEYS)


def _to_minutes(hour, minute):
    return int(hour) * 60 + int(minute)


def should_be_on(hour, minute, weekday, schedule):
    """
    Evaluate whether the tree should be on at the given local time.

    Args:
        hour (int): current hour
        minute (int): current minute
        weekday (int): 0=Monday … 6=Sunday
        schedule (dict): enabled, time_on, time_off, days

    Returns:
        bool|None: True/False when schedule is enabled, None when disabled
            (caller should leave manual power state alone).
    """
    if not schedule or not schedule.get("enabled"):
        return None

    days = normalize_days(schedule.get("days"))
    time_on = normalize_time(schedule.get("time_on"), DEFAULT_TIME_ON)
    time_off = normalize_time(schedule.get("time_off"), DEFAULT_TIME_OFF)

    on_m = _to_minutes(time_on["hour"], time_on["minute"])
    off_m = _to_minutes(time_off["hour"], time_off["minute"])
    now_m = _to_minutes(hour, minute)

    if on_m == off_m:
        # Degenerate window — treat as always off.
        return False

    day_key = WEEKDAY_KEYS[int(weekday) % 7]
    yesterday_key = WEEKDAY_KEYS[(int(weekday) - 1) % 7]

    if on_m < off_m:
        # Same-day window, e.g. 17:00 → 23:00
        if not days.get(day_key):
            return False
        return on_m <= now_m < off_m

    # Overnight window, e.g. 18:00 → 01:00
    # Evening belongs to today's flag; early morning continues yesterday's.
    if now_m >= on_m:
        return bool(days.get(day_key))
    if now_m < off_m:
        return bool(days.get(yesterday_key))
    return False
