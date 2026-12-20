#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
import random

import pytest

from backend.modes import (
    MODE_CHASE,
    MODE_CHRISTMAS,
    MODE_RAINBOW,
    MODE_SOLID,
    MODE_TWINKLE,
    MODES,
    _CHRISTMAS_GREEN,
    _CHRISTMAS_RED,
    build_frame,
    is_animated,
    normalize_mode,
    reset_christmas_state,
    reset_rainbow_state,
)
from cleep.libs.tests.common import get_log_level

LOG_LEVEL = get_log_level()
PIXELS = 25


@pytest.fixture(autouse=True)
def configure_logging():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
    )


@pytest.mark.parametrize("mode", MODES)
def test_build_frame_length_and_range(mode):
    frame = build_frame(mode, step=3, pixels=PIXELS, color=(0.5, 0.25, 0.1))
    assert len(frame) == PIXELS
    for r, g, b in frame:
        assert 0.0 <= r <= 1.0
        assert 0.0 <= g <= 1.0
        assert 0.0 <= b <= 1.0


def test_solid_uses_color():
    frame = build_frame(MODE_SOLID, 0, PIXELS, (1.0, 0.0, 0.0))
    assert frame == [(1.0, 0.0, 0.0)] * PIXELS


def test_is_animated():
    assert is_animated(MODE_SOLID) is False
    assert is_animated(MODE_TWINKLE) is True
    assert is_animated(MODE_RAINBOW) is True
    assert is_animated(MODE_CHASE) is True
    assert is_animated(MODE_CHRISTMAS) is True
    assert is_animated("redgreen") is True


def test_unknown_mode_falls_back_to_solid():
    frame = build_frame("unknown", 0, PIXELS, (0.0, 1.0, 0.0))
    assert frame == [(0.0, 1.0, 0.0)] * PIXELS


def test_rainbow_init_colours_all_leds():
    reset_rainbow_state(PIXELS, rng=random.Random(1))
    frame = build_frame(MODE_RAINBOW, 0, PIXELS, (1, 1, 1))
    assert len(frame) == PIXELS
    assert all(sum(rgb) >= 0.25 for rgb in frame)
    assert frame == build_frame(MODE_RAINBOW, 0, PIXELS, (1, 1, 1))


def test_rainbow_mutates_after_init():
    reset_rainbow_state(PIXELS, rng=random.Random(2))
    initial = build_frame(MODE_RAINBOW, 0, PIXELS, (1, 1, 1))
    updated = build_frame(MODE_RAINBOW, 1, PIXELS, (1, 1, 1))
    assert updated != initial
    unchanged = sum(1 for a, b in zip(initial, updated) if a == b)
    assert unchanged >= PIXELS // 2


def test_normalize_mode_legacy_redgreen():
    assert normalize_mode("redgreen") == MODE_CHRISTMAS
    assert normalize_mode(MODE_CHRISTMAS) == MODE_CHRISTMAS


def test_christmas_init_red_or_green_only():
    reset_christmas_state(PIXELS, rng=random.Random(3))
    frame = build_frame(MODE_CHRISTMAS, 0, PIXELS, (1, 1, 1))
    assert len(frame) == PIXELS
    for rgb in frame:
        assert rgb in (_CHRISTMAS_RED, _CHRISTMAS_GREEN)
    assert frame == build_frame(MODE_CHRISTMAS, 0, PIXELS, (1, 1, 1))


def test_christmas_never_yellow_and_fades():
    import backend.modes as modes

    reset_christmas_state(PIXELS, rng=random.Random(4))
    build_frame(MODE_CHRISTMAS, 0, PIXELS, (1, 1, 1))
    max_fading = 0
    for step in range(1, 120):
        frame = build_frame(MODE_CHRISTMAS, step, PIXELS, (1, 1, 1))
        fading = sum(1 for led in modes._christmas_state if led["dir"] != 0)
        max_fading = max(max_fading, fading)
        for rgb in frame:
            # Pure red or green family only (no yellow = both R and G > 0)
            assert rgb[2] == 0.0
            assert rgb[0] == 0.0 or rgb[1] == 0.0
            assert sum(rgb) >= modes._CHRISTMAS_MIN_BRIGHTNESS
    assert max_fading <= max(1, (PIXELS * 3) // 4)
    assert max_fading >= 1


def test_christmas_alias_redgreen():
    reset_christmas_state(PIXELS, rng=random.Random(5))
    a = build_frame(MODE_CHRISTMAS, 0, PIXELS, (1, 1, 1))
    b = build_frame("redgreen", 0, PIXELS, (1, 1, 1))
    assert a == b


def test_christmas_reset_restores_activity():
    import backend.modes as modes

    reset_christmas_state(PIXELS, rng=random.Random(1))
    for step in range(1, 40):
        build_frame(MODE_CHRISTMAS, step, PIXELS, (1, 1, 1))
    assert any(led["dir"] != 0 for led in modes._christmas_state)

    reset_christmas_state(PIXELS, rng=random.Random(2))
    frame0 = build_frame(MODE_CHRISTMAS, 0, PIXELS, (1, 1, 1))
    assert all(led["dir"] == 0 for led in modes._christmas_state)
    frame1 = build_frame(MODE_CHRISTMAS, 1, PIXELS, (1, 1, 1))
    assert frame1 != frame0
    assert sum(1 for led in modes._christmas_state if led["dir"] != 0) >= 1
