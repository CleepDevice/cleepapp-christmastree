#!/usr/bin/env python
# -*- coding: utf-8 -*-

from cleep.common import CATEGORIES
from cleep.core import CleepModule
from cleep.exception import CommandError

from .apa102 import DEFAULT_BRIGHTNESS, Apa102Tree
from .modes import (
    DEFAULT_SPEED,
    MAX_SPEED,
    MIN_SPEED,
    MODE_CHRISTMAS,
    MODE_LABELS,
    MODE_RAINBOW,
    MODE_SOLID,
    MODES,
    build_frame,
    is_animated,
    normalize_mode,
    reset_christmas_state,
    reset_rainbow_state,
)
from .schedule import (
    DEFAULT_DAYS,
    DEFAULT_TIME_OFF,
    DEFAULT_TIME_ON,
    WEEKDAY_KEYS,
    is_valid_days,
    is_valid_time,
    normalize_days,
    normalize_time,
    should_be_on,
)

# BCM names used by cleepapp-gpios reservation API
GPIO_DATA = "GPIO12"  # BOARD 32 — APA102 data
GPIO_CLOCK = "GPIO25"  # BOARD 22 — APA102 clock
GPIO_USAGE = "rgbxmastree"
DEVICE_TYPE = "rgbxmastree"
DEVICE_NAME = "RGB Xmas Tree"


class Christmastree(CleepModule):
    """
    Control The Pi Hut RGB Xmas Tree HAT (25 APA102 LEDs).
    Pins GPIO12 (data) and GPIO25 (clock) are reserved via gpios.
    """

    MODULE_AUTHOR = "Cleep"
    MODULE_VERSION = "1.0.0"
    MODULE_DEPS = ["gpios"]
    MODULE_DESCRIPTION = "RGB Christmas Tree"
    MODULE_LONGDESCRIPTION = (
        "Drive The Pi Hut RGB Xmas Tree HAT"
        "with on/off, solid colour, brightness, animated modes and a daily schedule."
    )
    MODULE_TAGS = ["christmas", "xmas", "tree", "led", "hat", "apa102"]
    MODULE_CATEGORY = CATEGORIES.HOBBY
    MODULE_URLINFO = "https://github.com/CleepDevice/cleepapp-christmastree"
    MODULE_URLHELP = None
    MODULE_URLSITE = "https://thepihut.com/products/3d-rgb-xmas-tree-for-raspberry-pi"
    MODULE_URLBUGS = "https://github.com/CleepDevice/cleepapp-christmastree/issues"

    MODULE_COUNTRY = None
    MODULE_PRICE = 0.0

    MODULE_CONFIG_FILE = "christmastree.conf"
    DEFAULT_CONFIG = {
        "enabled": False,
        "restore_power": True,
        "color": [1.0, 1.0, 1.0],
        "brightness": DEFAULT_BRIGHTNESS,
        "mode": MODE_SOLID,
        "speed": DEFAULT_SPEED,
        "schedule_enabled": False,
        "time_on": dict(DEFAULT_TIME_ON),
        "time_off": dict(DEFAULT_TIME_OFF),
        "days": dict(DEFAULT_DAYS),
    }

    def __init__(self, bootstrap, debug_enabled):
        CleepModule.__init__(self, bootstrap, debug_enabled)
        self._tree = None
        self._reserved_gpios = []  # device dicts returned by gpios.reserve_gpio
        self._mode_task = None
        self._mode_step = 0
        self._init_error = None

    def _configure(self):
        self.__ensure_device()

    def _on_start(self):
        # gpios is a MODULE_DEPS — reserve + open driver once the bus is up.
        self.__init_tree()
        self.__sync_device()

    def _on_stop(self):
        self.__stop_mode_task()
        self.__close_tree()
        self.__release_gpios()
        self.__sync_device()

    def on_event(self, event):
        """React to local clock ticks from parameters."""
        if event.get("event") != "parameters.time.now":
            return
        params = event.get("params") or {}
        try:
            self.__apply_schedule(
                params["hour"],
                params["minute"],
                params["weekday"],
            )
        except KeyError:
            self.logger.debug("Incomplete parameters.time.now event: %s", params)

    def get_module_config(self):
        config = CleepModule.get_module_config(self)
        config["mode"] = self.__get_mode()
        config["ready"] = self._tree is not None
        config["init_error"] = self._init_error
        config["modes"] = [{"value": m, "label": MODE_LABELS[m]} for m in MODES]
        config["weekday_keys"] = list(WEEKDAY_KEYS)
        return config

    def on(self):
        """Turn the tree on (current mode from config)."""
        self.__ensure_tree()
        self._set_config_field("enabled", True)
        self.__apply_current_mode()
        self.__sync_device()
        return True

    def off(self):
        """Turn the tree off and stop animations."""
        self.__ensure_tree()
        self.__stop_mode_task()
        self._tree.off()
        self._set_config_field("enabled", False)
        self.__sync_device()
        return True

    def set_color(self, color):
        """
        Set solid RGB colour. If mode is solid, apply it; otherwise keep it as
        the base colour for animated modes.

        Args:
            color (list|tuple): [r, g, b] each 0.0–1.0
        """
        if isinstance(color, tuple):
            color = list(color)
        self._check_parameters(
            [
                {
                    "name": "color",
                    "value": color,
                    "type": list,
                    "validator": lambda v: len(v) == 3,
                    "message": 'Parameter "color" must be [r, g, b]',
                }
            ]
        )
        rgb = self._as_color(color)
        self.__ensure_tree()
        self._update_config({"color": list(rgb), "enabled": True})
        if self.__get_mode() == MODE_SOLID:
            self.__stop_mode_task()
            self._tree.set_color(rgb)
        else:
            self.__apply_current_mode()
        self.__sync_device()
        return True

    def set_brightness(self, brightness):
        """
        Set global brightness (0.0–1.0).

        Args:
            brightness (float): brightness level
        """
        if isinstance(brightness, int):
            brightness = float(brightness)
        self._check_parameters(
            [
                {
                    "name": "brightness",
                    "value": brightness,
                    "type": float,
                    "validator": lambda v: 0.0 <= v <= 1.0,
                    "message": 'Parameter "brightness" must be between 0.0 and 1.0',
                }
            ]
        )
        self.__ensure_tree()
        self._tree.brightness = brightness
        self._set_config_field("brightness", brightness)
        return True

    def set_mode(self, mode):
        """
        Select lighting mode and turn the tree on.

        Args:
            mode (str): one of solid, twinkle, rainbow, chase, christmas
        """
        mode = normalize_mode(mode)
        self._check_parameters(
            [
                {
                    "name": "mode",
                    "value": mode,
                    "type": str,
                    "validator": lambda v: v in MODES,
                    "message": 'Parameter "mode" must be one of: %s' % ", ".join(MODES),
                }
            ]
        )
        self.__ensure_tree()
        self._update_config({"mode": mode, "enabled": True})
        self.__apply_current_mode()
        self.__sync_device()
        return True

    def set_speed(self, speed):
        """
        Set animation speed as seconds between frames (lower = faster).

        Args:
            speed (float): interval in seconds (MIN_SPEED–MAX_SPEED)
        """
        if isinstance(speed, int):
            speed = float(speed)
        self._check_parameters(
            [
                {
                    "name": "speed",
                    "value": speed,
                    "type": float,
                    "validator": lambda v: MIN_SPEED <= v <= MAX_SPEED,
                    "message": 'Parameter "speed" must be between %.2f and %.2f'
                    % (MIN_SPEED, MAX_SPEED),
                }
            ]
        )
        self._set_config_field("speed", speed)
        if self._get_config_field("enabled") and is_animated(self.__get_mode()):
            self.__ensure_tree()
            self.__apply_current_mode()
        return True

    def set_restore_power(self, enabled):
        """
        After a Cleep restart, restore last on/off (True) or leave the tree off (False).

        Args:
            enabled (bool): True to restore last power state
        """
        self._check_parameters(
            [
                {"name": "enabled", "value": enabled, "type": bool},
            ]
        )
        self._set_config_field("restore_power", bool(enabled))
        return True

    def set_schedule(self, enabled, time_on, time_off, days):
        """
        Configure the daily on/off schedule.

        Args:
            enabled (bool): True to enforce schedule from parameters.time.now
            time_on (dict): local time when the tree turns on::

                {
                    hour (int): hour from 0 to 23,
                    minute (int): minute from 0 to 59
                }

            time_off (dict): local time when the tree turns off::

                {
                    hour (int): hour from 0 to 23,
                    minute (int): minute from 0 to 59
                }

            days (dict): weekdays when the schedule is active::

                {
                    mon (bool): True if the schedule applies on Monday,
                    tue (bool): True if the schedule applies on Tuesday,
                    wed (bool): True if the schedule applies on Wednesday,
                    thu (bool): True if the schedule applies on Thursday,
                    fri (bool): True if the schedule applies on Friday,
                    sat (bool): True if the schedule applies on Saturday,
                    sun (bool): True if the schedule applies on Sunday
                }
        """
        self._check_parameters(
            [
                {"name": "enabled", "value": enabled, "type": bool},
                {
                    "name": "time_on",
                    "value": time_on,
                    "type": dict,
                    "validator": is_valid_time,
                    "message": 'Parameter "time_on" must be {hour, minute}',
                },
                {
                    "name": "time_off",
                    "value": time_off,
                    "type": dict,
                    "validator": is_valid_time,
                    "message": 'Parameter "time_off" must be {hour, minute}',
                },
                {
                    "name": "days",
                    "value": days,
                    "type": dict,
                    "validator": is_valid_days,
                    "message": 'Parameter "days" must include mon..sun',
                },
            ]
        )
        schedule = {
            "schedule_enabled": bool(enabled),
            "time_on": normalize_time(time_on, DEFAULT_TIME_ON),
            "time_off": normalize_time(time_off, DEFAULT_TIME_OFF),
            "days": normalize_days(days),
        }
        self._update_config(schedule)

        # Apply immediately using device local time when possible.
        if self._tree is not None:
            self.__apply_schedule_now()
        self.__sync_device()
        return True

    def __ensure_device(self):
        """Create the dashboard device once if missing."""
        existing = self._search_devices("type", DEVICE_TYPE)
        if existing:
            return existing[0]
        device = self._add_device(
            {
                "type": DEVICE_TYPE,
                "name": DEVICE_NAME,
                "on": False,
                "mode": MODE_SOLID,
                "ready": False,
                "schedule_enabled": False,
            }
        )
        if device is None:
            self.logger.error("Unable to create RGB Xmas Tree device")
        return device

    def __sync_device(self):
        """Keep dashboard device fields aligned with module state."""
        device = self.__ensure_device()
        if not device:
            return
        self._update_device(
            device["uuid"],
            {
                "on": bool(self._get_config_field("enabled")),
                "mode": self.__get_mode(),
                "ready": self._tree is not None,
                "schedule_enabled": bool(self._get_config_field("schedule_enabled")),
            },
        )

    def __init_tree(self):
        """Reserve GPIOs and open the APA102 driver."""
        if self._tree is not None:
            return
        self._init_error = None
        try:
            self.__reserve_gpios()
            brightness = float(
                self._get_config_field("brightness") or DEFAULT_BRIGHTNESS
            )
            self._tree = Apa102Tree(brightness=brightness)
            self.__apply_startup_power()
            self.logger.info("RGB Xmas Tree ready (GPIO12/GPIO25)")
        except Exception as error:
            self._init_error = str(error) or "Unable to initialise RGB Xmas Tree"
            self.logger.exception("Unable to initialise RGB Xmas Tree")
            self.__stop_mode_task()
            self.__close_tree()
            self.__release_gpios()

    def __ensure_tree(self):
        if self._tree is None:
            raise CommandError(
                "RGB Xmas Tree is not ready (GPIO init failed or pending)"
            )

    def __close_tree(self):
        if self._tree is None:
            return
        try:
            self._tree.close()
        except Exception:
            self.logger.exception("Error closing APA102 driver")
        self._tree = None

    def __schedule_dict(self):
        return {
            "enabled": bool(self._get_config_field("schedule_enabled")),
            "time_on": normalize_time(
                self._get_config_field("time_on"), DEFAULT_TIME_ON
            ),
            "time_off": normalize_time(
                self._get_config_field("time_off"), DEFAULT_TIME_OFF
            ),
            "days": normalize_days(self._get_config_field("days")),
        }

    def __apply_startup_power(self):
        """Match hardware to schedule, last power state, or off after a Cleep restart."""
        if self._get_config_field("schedule_enabled"):
            if self.__apply_schedule_now():
                # Schedule toggles only on config *changes*. After Apa102Tree.open()
                # the LEDs are off even when enabled is already True — paint them.
                if self._get_config_field("enabled"):
                    self.__apply_current_mode()
                return
            self.logger.warning(
                "Schedule not applied at start; falling back to last power state"
            )
        if self._get_config_field("restore_power") and self._get_config_field(
            "enabled"
        ):
            self.__apply_current_mode()
            return
        self._tree.off()
        if not self._get_config_field("restore_power"):
            self._set_config_field("enabled", False)

    def __apply_schedule_now(self):
        """Fetch local time from parameters and apply schedule once.

        Returns:
            bool: True if schedule was applied
        """
        resp = self.send_command("get_time", "parameters")
        if not resp or resp.error or not resp.data:
            self.logger.warning(
                "Unable to read local time for schedule: %s",
                resp.message if resp else "no response",
            )
            return False
        data = resp.data
        self.__apply_schedule(data["hour"], data["minute"], data["weekday"])
        return True

    def __apply_schedule(self, hour, minute, weekday):
        desired = should_be_on(hour, minute, weekday, self.__schedule_dict())
        if desired is None or self._tree is None:
            return
        currently_on = bool(self._get_config_field("enabled"))
        if desired and not currently_on:
            self.logger.info("Schedule: turning tree on")
            self.on()
        elif not desired and currently_on:
            self.logger.info("Schedule: turning tree off")
            self.off()

    def __get_mode(self):
        """Return canonical mode id; rewrite legacy ids in config when needed."""
        raw = self._get_config_field("mode") or MODE_SOLID
        mode = normalize_mode(raw)
        if mode != raw:
            self._set_config_field("mode", mode)
        return mode

    def __apply_current_mode(self):
        """Render solid once, or start the periodic animation task."""
        mode = self.__get_mode()
        color = self._as_color(self._get_config_field("color"))
        self.__stop_mode_task()
        self._mode_step = 0

        # Always re-seed stateful modes on (re)apply so rainbow↔christmas
        # switches do not keep a stale / half-finished buffer.
        if mode == MODE_RAINBOW:
            reset_rainbow_state(self._tree.pixels)
        elif mode == MODE_CHRISTMAS:
            reset_christmas_state(self._tree.pixels)

        if not is_animated(mode):
            self._tree.value = build_frame(mode, 0, self._tree.pixels, color)
            return

        speed = float(self._get_config_field("speed") or DEFAULT_SPEED)
        speed = max(MIN_SPEED, min(MAX_SPEED, speed))
        if speed != self._get_config_field("speed"):
            self._set_config_field("speed", speed)
        self.__mode_tick()
        self._mode_task = self.task_factory.create_task(speed, self.__mode_tick)
        self._mode_task.start()

    def __mode_tick(self):
        if self._tree is None:
            return
        mode = self.__get_mode()
        color = self._as_color(self._get_config_field("color"))
        try:
            self._tree.value = build_frame(
                mode, self._mode_step, self._tree.pixels, color
            )
        except Exception:
            self.logger.exception("Mode tick failed")
        finally:
            # Always advance so a failed SPI write cannot freeze fade state.
            self._mode_step += 1

    def __stop_mode_task(self):
        if self._mode_task is None:
            return
        try:
            self._mode_task.stop()
        except Exception:
            self.logger.exception("Unable to stop mode task")
        self._mode_task = None

    def __reserve_gpios(self):
        reserved = []
        for name, gpio in (("xmas-data", GPIO_DATA), ("xmas-clock", GPIO_CLOCK)):
            resp = self.send_command(
                "reserve_gpio",
                "gpios",
                {"name": name, "gpio": gpio, "usage": GPIO_USAGE},
            )
            if not resp or resp.error:
                detail = resp.message if resp else "no response"
                raise CommandError(
                    "Unable to reserve %s (%s). "
                    "Delete any Gpios device using %s/%s, then restart Cleep."
                    % (gpio, detail, GPIO_DATA, GPIO_CLOCK)
                )
            reserved.append(resp.data)
        self._reserved_gpios = reserved

    def __release_gpios(self):
        for device in list(self._reserved_gpios):
            try:
                resp = self.send_command(
                    "delete_gpio",
                    "gpios",
                    {"device_uuid": device["uuid"]},
                )
                if resp and resp.error:
                    self.logger.warning(
                        "Unable to release %s: %s",
                        device.get("gpio"),
                        resp.message,
                    )
            except Exception:
                self.logger.exception("Failed to release %s", device.get("gpio"))
        self._reserved_gpios = []

    @staticmethod
    def _as_color(color):
        if not color or len(color) != 3:
            return (1.0, 1.0, 1.0)
        return (
            max(0.0, min(1.0, float(color[0]))),
            max(0.0, min(1.0, float(color[1]))),
            max(0.0, min(1.0, float(color[2]))),
        )
