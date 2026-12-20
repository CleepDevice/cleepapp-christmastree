# -*- coding: utf-8 -*-
"""
Software-SPI APA102 driver for The Pi Hut RGB Xmas Tree (25 pixels).

Uses RPi.GPIO (BOARD numbering) — same stack as cleepapp-gpios / rpi-lgpio.
Default pins match the HAT wiring: data=GPIO12 (BOARD 32), clock=GPIO25 (BOARD 22).
"""

from __future__ import annotations

import logging

# pylint: disable=no-name-in-module
from RPi.GPIO import BOARD as GPIO_BOARD
from RPi.GPIO import OUT as GPIO_OUT
from RPi.GPIO import HIGH as GPIO_HIGH
from RPi.GPIO import LOW as GPIO_LOW
from RPi.GPIO import cleanup as GPIO_cleanup
from RPi.GPIO import output as GPIO_output
from RPi.GPIO import setmode as GPIO_setmode
from RPi.GPIO import setup as GPIO_setup
from RPi.GPIO import setwarnings as GPIO_setwarnings

# Physical BOARD pins used by the HAT (BCM GPIO12 / GPIO25).
DEFAULT_DATA_PIN = 32
DEFAULT_CLOCK_PIN = 22
DEFAULT_PIXELS = 25
DEFAULT_BRIGHTNESS = 0.15


class Apa102Tree:
    """
    Minimal APA102 / DotStar chain driver for the RGB Xmas Tree.
    """

    def __init__(
        self,
        pixels=DEFAULT_PIXELS,
        data_pin=DEFAULT_DATA_PIN,
        clock_pin=DEFAULT_CLOCK_PIN,
        brightness=0.15,
    ):
        """
        Args:
            pixels (int): LED count (25 on the HAT)
            data_pin (int): BOARD pin for MOSI / data
            clock_pin (int): BOARD pin for clock
            brightness (float): 0.0–1.0 global brightness
        """
        self.logger = logging.getLogger(self.__class__.__name__)
        self.pixels = int(pixels)
        self.data_pin = int(data_pin)
        self.clock_pin = int(clock_pin)
        self._brightness = 0.0
        self._value = [(0.0, 0.0, 0.0)] * self.pixels
        self._opened = False
        self.brightness = brightness
        self.open()

    def open(self):
        """Configure GPIO pins for output."""
        if self._opened:
            return
        GPIO_setwarnings(False)
        try:
            GPIO_setmode(GPIO_BOARD)
        except ValueError:
            # Mode already set by another module (typically gpios) — keep it.
            pass
        GPIO_setup(self.data_pin, GPIO_OUT, initial=GPIO_LOW)
        GPIO_setup(self.clock_pin, GPIO_OUT, initial=GPIO_LOW)
        self._opened = True
        self.off()

    def close(self):
        """Turn off LEDs and release this driver's pins."""
        if not self._opened:
            return
        try:
            self.off()
        except Exception:
            self.logger.exception("Failed to turn tree off during close")
        try:
            GPIO_cleanup([self.data_pin, self.clock_pin])
        except Exception:
            self.logger.exception("GPIO cleanup failed")
        self._opened = False

    @property
    def brightness(self):
        return self._brightness

    @brightness.setter
    def brightness(self, value):
        value = max(0.0, min(1.0, float(value)))
        self._brightness = value
        if self._opened:
            self.value = self._value

    @property
    def value(self):
        return tuple(self._value)

    @value.setter
    def value(self, pixels):
        if len(pixels) != self.pixels:
            raise ValueError("Expected %d pixels, got %d" % (self.pixels, len(pixels)))
        frame = self._build_frame(pixels)
        self._spi_write(frame)
        self._value = [tuple(p) for p in pixels]

    def set_color(self, color):
        """Set all pixels to the same RGB tuple (0.0–1.0 each)."""
        r, g, b = color
        self.value = ((float(r), float(g), float(b)),) * self.pixels

    def on(self):
        self.set_color((1.0, 1.0, 1.0))

    def off(self):
        self.set_color((0.0, 0.0, 0.0))

    def _build_frame(self, pixels):
        start = [0, 0, 0, 0]
        # Keep APA102 global brightness at max (31). Dimming via the 5-bit PWM
        # field flickers when frames are refreshed; bake user brightness into RGB.
        header = 0b11111111
        scale = self._brightness
        body = []
        for r, g, b in pixels:
            body.extend(
                [
                    header,
                    int(max(0.0, min(1.0, float(b) * scale)) * 255 + 0.5),
                    int(max(0.0, min(1.0, float(g) * scale)) * 255 + 0.5),
                    int(max(0.0, min(1.0, float(r) * scale)) * 255 + 0.5),
                ]
            )
        # End frame: APA102 latch clocks (ceil(n/16) bytes; keep a small minimum).
        end_len = max(4, (self.pixels + 15) // 16)
        end = [0] * end_len
        return start + body + end

    def _spi_write(self, data):
        # Locals: soft-SPI is Python-bound; tighter loop = higher frame rate / smoother fades.
        data_pin = self.data_pin
        clock_pin = self.clock_pin
        out = GPIO_output
        high = GPIO_HIGH
        low = GPIO_LOW
        for byte in data:
            for bit in range(7, -1, -1):
                out(data_pin, high if (byte >> bit) & 1 else low)
                out(clock_pin, high)
                out(clock_pin, low)
