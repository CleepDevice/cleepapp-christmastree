# -*- coding: utf-8 -*-
# Stub RPi.GPIO before backend imports (desktop / CI without the Pi stack).
# On device, real RPi.GPIO / rpi-lgpio is provided by cleepapp-gpios.
import sys
import types

if "RPi" not in sys.modules:
    rpi = types.ModuleType("RPi")
    gpio = types.ModuleType("RPi.GPIO")
    gpio.BOARD = 10
    gpio.OUT = 0
    gpio.IN = 1
    gpio.HIGH = 1
    gpio.LOW = 0
    gpio.setwarnings = lambda *_a, **_k: None
    gpio.setmode = lambda *_a, **_k: None
    gpio.setup = lambda *_a, **_k: None
    gpio.output = lambda *_a, **_k: None
    gpio.cleanup = lambda *_a, **_k: None
    rpi.GPIO = gpio
    sys.modules["RPi"] = rpi
    sys.modules["RPi.GPIO"] = gpio

# Provides the cleep_session fixture for module tests.
pytest_plugins = ("cleep.libs.tests.fixtures",)
