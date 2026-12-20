#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
from unittest.mock import patch

import pytest

from backend.apa102 import DEFAULT_BRIGHTNESS, DEFAULT_PIXELS, Apa102Tree
from cleep.libs.tests.common import get_log_level

LOG_LEVEL = get_log_level()


@pytest.fixture(autouse=True)
def configure_logging():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
    )


@pytest.fixture
def gpio_mocks():
    with patch("backend.apa102.GPIO_setwarnings") as setwarnings, patch(
        "backend.apa102.GPIO_setmode"
    ) as setmode, patch("backend.apa102.GPIO_setup") as setup, patch(
        "backend.apa102.GPIO_output"
    ) as output, patch("backend.apa102.GPIO_cleanup") as cleanup:
        yield {
            "setwarnings": setwarnings,
            "setmode": setmode,
            "setup": setup,
            "output": output,
            "cleanup": cleanup,
        }


def test_open_configures_pins(gpio_mocks):
    tree = Apa102Tree(brightness=0.1)

    gpio_mocks["setmode"].assert_called_once()
    assert gpio_mocks["setup"].call_count == 2
    assert tree.pixels == DEFAULT_PIXELS
    tree.close()
    gpio_mocks["cleanup"].assert_called_once()


def test_set_color_writes_spi_frame(gpio_mocks):
    tree = Apa102Tree(brightness=1.0)
    gpio_mocks["output"].reset_mock()

    tree.set_color((1.0, 0.0, 0.0))

    # Start frame (4 bytes) + 25 pixels * 4 bytes + end frame (>=4) = at least 108 bytes * 8 bits
    assert gpio_mocks["output"].call_count >= 108 * 8
    assert tree.value[0] == (1.0, 0.0, 0.0)
    tree.close()


def test_brightness_clamped(gpio_mocks):
    tree = Apa102Tree(brightness=2.0)
    assert tree.brightness == 1.0
    tree.brightness = -1
    assert tree.brightness == 0.0
    tree.close()


def test_value_length_mismatch(gpio_mocks):
    tree = Apa102Tree()
    with pytest.raises(ValueError):
        tree.value = [(0, 0, 0)]
    tree.close()


def test_default_brightness_constant():
    assert 0.0 < DEFAULT_BRIGHTNESS <= 1.0


def test_brightness_scaled_on_rgb_not_global_pwm(gpio_mocks):
    tree = Apa102Tree(brightness=0.5)
    frame = tree._build_frame([(1.0, 0.0, 0.0)] * DEFAULT_PIXELS)
    # start (4) + first pixel header
    assert frame[4] == 0xFF
    # BGR order: blue, green, red — red channel scaled by 0.5
    assert frame[5] == 0
    assert frame[6] == 0
    assert frame[7] == 128
    tree.close()
