# -*- coding: utf-8 -*-
"""
Lighting mode frame generators for the RGB Xmas Tree (25 APA102 pixels).

Each generator is callable(step, pixels, color) -> list[(r, g, b)].
`step` increments every animation tick; `color` is the configured solid RGB.
"""

from __future__ import annotations

import colorsys
import math
import random

MODE_SOLID = "solid"
MODE_TWINKLE = "twinkle"
MODE_RAINBOW = "rainbow"
MODE_CHASE = "chase"
MODE_CHRISTMAS = "christmas"

# Legacy id kept for saved configs / RPC callers.
MODE_ALIASES = {
    "redgreen": MODE_CHRISTMAS,
}

MODES = (
    MODE_SOLID,
    MODE_TWINKLE,
    MODE_RAINBOW,
    MODE_CHASE,
    MODE_CHRISTMAS,
)

MODE_LABELS = {
    MODE_SOLID: "Solid",
    MODE_TWINKLE: "Twinkle",
    MODE_RAINBOW: "Rainbow",
    MODE_CHASE: "Chase",
    MODE_CHRISTMAS: "Christmas",
}

# Seconds between frames. Lower = faster animation.
# Range is intentionally tight: soft-SPI cannot keep up below ~0.05s,
# and >0.45s feels stalled on christmas/rainbow.
DEFAULT_SPEED = 0.12
MIN_SPEED = 0.05
MAX_SPEED = 0.45


def _clamp_rgb(color):
    if not color or len(color) != 3:
        return (1.0, 1.0, 1.0)
    return (
        max(0.0, min(1.0, float(color[0]))),
        max(0.0, min(1.0, float(color[1]))),
        max(0.0, min(1.0, float(color[2]))),
    )


def frame_solid(_step, pixels, color):
    rgb = _clamp_rgb(color)
    return [rgb] * pixels


def frame_twinkle(step, pixels, color):
    """Sparse random sparkles on the configured colour."""
    base = _clamp_rgb(color)
    dim = (base[0] * 0.15, base[1] * 0.15, base[2] * 0.15)
    rng = random.Random(step // 3)
    lit = set(rng.sample(range(pixels), max(1, pixels // 5)))
    out = []
    for i in range(pixels):
        if i in lit:
            peak = 0.6 + 0.4 * abs(math.sin((step + i) * 0.7))
            out.append((base[0] * peak, base[1] * peak, base[2] * peak))
        else:
            out.append(dim)
    return out


# Persistent rainbow buffer: full random palette at init, then partial updates.
_rainbow_state = None


def _random_rainbow_pixel(rng):
    hue = rng.random()
    brightness = 0.25 + 0.75 * rng.random()
    return colorsys.hsv_to_rgb(hue, 1.0, brightness)


def reset_rainbow_state(pixels, rng=None):
    """Give every LED a random hue + brightness (call when starting rainbow)."""
    global _rainbow_state
    rng = rng if rng is not None else random.Random()
    _rainbow_state = [_random_rainbow_pixel(rng) for _ in range(pixels)]
    return list(_rainbow_state)


def frame_rainbow(step, pixels, _color):
    """
    Rainbow with persistent state:

    - step 0 (after reset): every LED already has a random colour
    - later steps: randomly recolour ~1/3 of the LEDs (hue + brightness)
    """
    global _rainbow_state
    if _rainbow_state is None or len(_rainbow_state) != pixels:
        reset_rainbow_state(pixels)

    if step > 0:
        rng = random.Random()
        for _ in range(max(1, pixels // 3)):
            i = rng.randrange(pixels)
            _rainbow_state[i] = _random_rainbow_pixel(rng)

    return list(_rainbow_state)


def frame_chase(step, pixels, color):
    """Bright head chasing around the tree."""
    base = _clamp_rgb(color)
    dim = (base[0] * 0.08, base[1] * 0.08, base[2] * 0.08)
    head = step % pixels
    out = []
    for i in range(pixels):
        dist = (i - head) % pixels
        if dist == 0:
            out.append(base)
        elif dist == 1:
            out.append((base[0] * 0.45, base[1] * 0.45, base[2] * 0.45))
        elif dist == 2:
            out.append((base[0] * 0.2, base[1] * 0.2, base[2] * 0.2))
        else:
            out.append(dim)
    return out


# Pure red / green only — never lerp between them (that made yellow).
_CHRISTMAS_RED = (1.0, 0.0, 0.0)
_CHRISTMAS_GREEN = (0.0, 1.0, 0.0)
# Dim floor for colour swap (avoid full black / APA102 quantisation blink).
_CHRISTMAS_MIN_BRIGHTNESS = 0.12
# Moderate steps: soft-SPI FPS is low; small jumps look smoother than big ones.
_CHRISTMAS_FADE_STEP_MIN = 0.07
_CHRISTMAS_FADE_STEP_MAX = 0.12
_CHRISTMAS_STARTS_PER_TICK = 5

# Per-LED: red, brightness, dir (-1 out / 0 idle / +1 in), fade_step.
_christmas_state = None


def _christmas_rgb(led):
    base = _CHRISTMAS_RED if led["red"] else _CHRISTMAS_GREEN
    b = led["brightness"]
    return (base[0] * b, base[1] * b, base[2] * b)


def _christmas_fade_step(rng):
    return _CHRISTMAS_FADE_STEP_MIN + rng.random() * (
        _CHRISTMAS_FADE_STEP_MAX - _CHRISTMAS_FADE_STEP_MIN
    )


def reset_christmas_state(pixels, rng=None):
    """Each LED starts fully lit as random red or green."""
    global _christmas_state
    rng = rng if rng is not None else random.Random()
    _christmas_state = []
    for _ in range(pixels):
        _christmas_state.append(
            {
                "red": rng.choice((True, False)),
                "brightness": 1.0,
                "dir": 0,
                "fade_step": _christmas_fade_step(rng),
            }
        )
    return [_christmas_rgb(led) for led in _christmas_state]


def frame_christmas(step, pixels, _color):
    """
    Christmas with persistent per-LED state:

    - init: every LED is random red or green at full brightness
    - later: fade out → pick red/green at the dim trough (no yellow blend) →
      fade in. Per-LED speeds keep motion desynchronised.
    """
    global _christmas_state
    if _christmas_state is None or len(_christmas_state) != pixels:
        reset_christmas_state(pixels)

    if step > 0:
        rng = random.Random()
        max_fading = max(1, (pixels * 3) // 4)
        fading = sum(1 for led in _christmas_state if led["dir"] != 0)
        idle = [i for i, led in enumerate(_christmas_state) if led["dir"] == 0]
        slots = max(0, max_fading - fading)
        starts = min(_CHRISTMAS_STARTS_PER_TICK, slots, len(idle))
        if starts:
            for i in rng.sample(idle, starts):
                led = _christmas_state[i]
                led["dir"] = -1
                led["fade_step"] = _christmas_fade_step(rng)

        floor = _CHRISTMAS_MIN_BRIGHTNESS
        for led in _christmas_state:
            step_b = led.get("fade_step", _CHRISTMAS_FADE_STEP_MIN)
            if led["dir"] == -1:
                led["brightness"] = max(floor, led["brightness"] - step_b)
                if led["brightness"] <= floor:
                    # Hard swap while dim — avoids red+green yellow intermediate.
                    led["red"] = rng.choice((True, False))
                    led["dir"] = 1
            elif led["dir"] == 1:
                led["brightness"] = min(1.0, led["brightness"] + step_b)
                if led["brightness"] >= 1.0:
                    led["brightness"] = 1.0
                    led["dir"] = 0

    return [_christmas_rgb(led) for led in _christmas_state]


FRAME_GENERATORS = {
    MODE_SOLID: frame_solid,
    MODE_TWINKLE: frame_twinkle,
    MODE_RAINBOW: frame_rainbow,
    MODE_CHASE: frame_chase,
    MODE_CHRISTMAS: frame_christmas,
}


def normalize_mode(mode):
    """Map legacy mode ids to the current canonical name."""
    if not mode:
        return mode
    return MODE_ALIASES.get(mode, mode)


def is_animated(mode):
    mode = normalize_mode(mode)
    return mode in FRAME_GENERATORS and mode != MODE_SOLID


def build_frame(mode, step, pixels, color):
    mode = normalize_mode(mode)
    generator = FRAME_GENERATORS.get(mode, frame_solid)
    return generator(step, pixels, color)
