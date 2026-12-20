#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
from unittest.mock import MagicMock, patch

import pytest

from backend.christmastree import GPIO_CLOCK, GPIO_DATA, Christmastree
from backend.modes import MODE_RAINBOW, MODE_SOLID, MODE_TWINKLE
from cleep.exception import CommandError, InvalidParameter, MissingParameter
from cleep.libs.tests.common import get_log_level

LOG_LEVEL = get_log_level()


@pytest.fixture(autouse=True)
def configure_logging():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
    )


def _mock_tree(pixels=25):
    tree = MagicMock()
    tree.brightness = 0.15
    tree.pixels = pixels
    return tree


def _start_app(cleep_session, start=True, mock_on_start=True, mock_on_stop=True):
    module = cleep_session.setup(
        Christmastree,
        mock_on_start=mock_on_start,
        mock_on_stop=mock_on_stop,
    )
    if start:
        cleep_session.start_module(module)
    return module


def _reserve_devices():
    return [
        {"uuid": "uuid-data", "gpio": GPIO_DATA, "name": "xmas-data"},
        {"uuid": "uuid-clock", "gpio": GPIO_CLOCK, "name": "xmas-clock"},
    ]


def test_get_module_config(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    config = module.get_module_config()

    assert isinstance(config, dict)
    assert config["ready"] is True
    assert "enabled" in config
    assert "restore_power" in config
    assert "color" in config
    assert "brightness" in config
    assert "mode" in config
    assert "speed" in config
    assert "schedule_enabled" in config
    assert "time_on" in config
    assert "time_off" in config
    assert "days" in config
    assert isinstance(config["modes"], list)
    assert len(config["modes"]) >= 2


def test_get_module_config_not_ready(cleep_session):
    module = _start_app(cleep_session)

    config = module.get_module_config()

    assert config["ready"] is False


def test_on_off(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("color", [0.2, 0.4, 0.6])
    module._set_config_field("mode", MODE_SOLID)

    assert module.on() is True
    assert module._tree.value == [(0.2, 0.4, 0.6)] * 25
    assert module._get_config_field("enabled") is True

    assert module.off() is True
    module._tree.off.assert_called_once()
    assert module._get_config_field("enabled") is False
    assert module._mode_task is None


def test_set_color(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("mode", MODE_SOLID)

    assert module.set_color([1.0, 0.0, 0.5]) is True
    module._tree.set_color.assert_called_with((1.0, 0.0, 0.5))
    assert module._get_config_field("color") == [1.0, 0.0, 0.5]
    assert module._get_config_field("enabled") is True


def test_set_color_invalid(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    with pytest.raises(InvalidParameter):
        module.set_color([1.0, 0.0])
    with pytest.raises(MissingParameter):
        module.set_color(None)


def test_set_brightness(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    assert module.set_brightness(0.42) is True
    assert module._tree.brightness == 0.42
    assert module._get_config_field("brightness") == 0.42

    assert module.set_brightness(1) is True
    assert module._get_config_field("brightness") == 1.0


def test_set_brightness_invalid(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    with pytest.raises(InvalidParameter):
        module.set_brightness(1.5)
    with pytest.raises(MissingParameter):
        module.set_brightness(None)


def test_set_mode_solid(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("color", [1.0, 0.0, 0.0])

    assert module.set_mode(MODE_SOLID) is True
    assert module._get_config_field("mode") == MODE_SOLID
    assert module._get_config_field("enabled") is True
    assert module._tree.value == [(1.0, 0.0, 0.0)] * 25
    assert module._mode_task is None


def test_set_mode_animated_starts_task(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    fake_task = MagicMock()
    module.task_factory.create_task = MagicMock(return_value=fake_task)

    assert module.set_mode(MODE_TWINKLE) is True
    assert module._get_config_field("mode") == MODE_TWINKLE
    module.task_factory.create_task.assert_called_once()
    fake_task.start.assert_called_once()
    assert module._mode_task is fake_task
    # First frame painted immediately
    assert module._tree.value is not None


def test_set_mode_invalid(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    with pytest.raises(InvalidParameter):
        module.set_mode("disco")
    with pytest.raises(MissingParameter):
        module.set_mode(None)


def test_set_speed(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    assert module.set_speed(0.2) is True
    assert module._get_config_field("speed") == 0.2


def test_set_speed_restarts_animation(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("enabled", True)
    module._set_config_field("mode", MODE_RAINBOW)
    fake_task = MagicMock()
    module.task_factory.create_task = MagicMock(return_value=fake_task)

    assert module.set_speed(0.08) is True
    module.task_factory.create_task.assert_called_once()
    assert module.task_factory.create_task.call_args[0][0] == 0.08


def test_set_speed_invalid(cleep_session):
    module = _start_app(cleep_session)

    with pytest.raises(InvalidParameter):
        module.set_speed(2.0)


def test_off_stops_mode_task(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    fake_task = MagicMock()
    module._mode_task = fake_task

    module.off()

    fake_task.stop.assert_called_once()
    assert module._mode_task is None


def test_commands_require_ready_tree(cleep_session):
    module = _start_app(cleep_session)

    with pytest.raises(CommandError):
        module.on()
    with pytest.raises(CommandError):
        module.off()
    with pytest.raises(CommandError):
        module.set_color([1, 0, 0])
    with pytest.raises(CommandError):
        module.set_brightness(0.5)
    with pytest.raises(CommandError):
        module.set_mode(MODE_SOLID)


@patch("backend.christmastree.Apa102Tree")
def test_init_tree_reserves_gpios(Apa102TreeMock, cleep_session):
    Apa102TreeMock.return_value = _mock_tree()
    module = _start_app(cleep_session)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "reserve_gpio",
            side_effect=_reserve_devices(),
        )
    )

    module._Christmastree__init_tree()

    assert module._tree is not None
    assert len(module._reserved_gpios) == 2
    cleep_session.assert_command_called("reserve_gpio", to="gpios")
    Apa102TreeMock.assert_called_once()


@patch("backend.christmastree.Apa102Tree")
def test_init_tree_restores_enabled(Apa102TreeMock, cleep_session):
    tree = _mock_tree()
    Apa102TreeMock.return_value = tree
    module = _start_app(cleep_session)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "reserve_gpio",
            side_effect=_reserve_devices(),
        )
    )
    module._set_config_field("enabled", True)
    module._set_config_field("color", [0.1, 0.2, 0.3])
    module._set_config_field("mode", MODE_SOLID)

    module._Christmastree__init_tree()

    assert tree.value == [(0.1, 0.2, 0.3)] * 25
    assert module._get_config_field("enabled") is True


@patch("backend.christmastree.Apa102Tree")
def test_init_tree_skips_restore_when_disabled(Apa102TreeMock, cleep_session):
    tree = _mock_tree()
    Apa102TreeMock.return_value = tree
    module = _start_app(cleep_session)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "reserve_gpio",
            side_effect=_reserve_devices(),
        )
    )
    module._set_config_field("enabled", True)
    module._set_config_field("restore_power", False)
    module._set_config_field("mode", MODE_SOLID)

    module._Christmastree__init_tree()

    tree.off.assert_called()
    assert module._get_config_field("enabled") is False


def test_set_restore_power(cleep_session):
    module = _start_app(cleep_session)

    assert module.set_restore_power(False) is True
    assert module._get_config_field("restore_power") is False
    assert module.set_restore_power(True) is True
    assert module._get_config_field("restore_power") is True


@patch("backend.christmastree.Apa102Tree")
def test_init_tree_schedule_time_fail_falls_back_to_enabled(Apa102TreeMock, cleep_session):
    tree = _mock_tree()
    Apa102TreeMock.return_value = tree
    module = _start_app(cleep_session)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "reserve_gpio",
            side_effect=_reserve_devices(),
        )
    )
    cleep_session.add_mock_command(cleep_session.make_mock_command("get_time", fail=True))
    module._set_config_field("schedule_enabled", True)
    module._set_config_field("restore_power", True)
    module._set_config_field("enabled", True)
    module._set_config_field("color", [0.1, 0.2, 0.3])
    module._set_config_field("mode", MODE_SOLID)

    module._Christmastree__init_tree()

    assert tree.value == [(0.1, 0.2, 0.3)] * 25
    assert module._get_config_field("enabled") is True


@patch("backend.christmastree.Apa102Tree")
def test_init_tree_schedule_already_on_paints_leds(Apa102TreeMock, cleep_session):
    """Schedule ON + enabled=True must not leave LEDs dark after open()."""
    tree = _mock_tree()
    Apa102TreeMock.return_value = tree
    module = _start_app(cleep_session)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "reserve_gpio",
            side_effect=_reserve_devices(),
        )
    )
    # Default schedule 17:00–23:00; Monday 18:00 → should_be_on True
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "get_time",
            data={"hour": 18, "minute": 0, "weekday": 0},
        )
    )
    module._set_config_field("schedule_enabled", True)
    module._set_config_field("enabled", True)
    module._set_config_field("color", [0.1, 0.2, 0.3])
    module._set_config_field("mode", MODE_SOLID)

    module._Christmastree__init_tree()

    assert tree.value == [(0.1, 0.2, 0.3)] * 25
    assert module._get_config_field("enabled") is True


@patch("backend.christmastree.Apa102Tree")
def test_stop_releases_gpios(Apa102TreeMock, cleep_session):
    tree = _mock_tree()
    Apa102TreeMock.return_value = tree
    module = _start_app(cleep_session, mock_on_stop=False)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "reserve_gpio",
            side_effect=_reserve_devices(),
        )
    )
    cleep_session.add_mock_command(
        cleep_session.make_mock_command("delete_gpio", data=True)
    )
    module._Christmastree__init_tree()
    fake_task = MagicMock()
    module._mode_task = fake_task

    module._on_stop()

    fake_task.stop.assert_called_once()
    tree.close.assert_called_once()
    assert module._tree is None
    assert module._reserved_gpios == []
    cleep_session.assert_command_called("delete_gpio", to="gpios")


@patch("backend.christmastree.Apa102Tree")
def test_init_tree_fails_on_reserve_error(Apa102TreeMock, cleep_session):
    module = _start_app(cleep_session)
    cleep_session.add_mock_command(
        cleep_session.make_mock_command("reserve_gpio", fail=True)
    )
    cleep_session.add_mock_command(
        cleep_session.make_mock_command("delete_gpio", data=True)
    )

    module._Christmastree__init_tree()

    assert module._tree is None
    Apa102TreeMock.assert_not_called()


def _all_days(enabled=True):
    return {
        "mon": enabled,
        "tue": enabled,
        "wed": enabled,
        "thu": enabled,
        "fri": enabled,
        "sat": enabled,
        "sun": enabled,
    }


def test_set_schedule(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    cleep_session.add_mock_command(
        cleep_session.make_mock_command(
            "get_time",
            data={"hour": 18, "minute": 0, "weekday": 0},
        )
    )

    assert (
        module.set_schedule(
            True,
            {"hour": 17, "minute": 0},
            {"hour": 23, "minute": 0},
            _all_days(True),
        )
        is True
    )
    assert module._get_config_field("schedule_enabled") is True
    assert module._get_config_field("time_on") == {"hour": 17, "minute": 0}
    assert module._get_config_field("enabled") is True  # 18:00 in window → on


def test_set_schedule_invalid(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()

    with pytest.raises(InvalidParameter):
        module.set_schedule(True, {"hour": 25, "minute": 0}, {"hour": 23, "minute": 0}, _all_days())
    with pytest.raises(InvalidParameter):
        module.set_schedule(True, {"hour": 17, "minute": 0}, {"hour": 23, "minute": 0}, {"mon": True})


def test_on_event_turns_on_and_off(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("schedule_enabled", True)
    module._set_config_field("time_on", {"hour": 17, "minute": 0})
    module._set_config_field("time_off", {"hour": 23, "minute": 0})
    module._set_config_field("days", _all_days(True))
    module._set_config_field("mode", MODE_SOLID)
    module._set_config_field("enabled", False)

    module.on_event(
        {
            "event": "parameters.time.now",
            "params": {"hour": 17, "minute": 0, "weekday": 0},
        }
    )
    assert module._get_config_field("enabled") is True

    module.on_event(
        {
            "event": "parameters.time.now",
            "params": {"hour": 23, "minute": 0, "weekday": 0},
        }
    )
    assert module._get_config_field("enabled") is False


def test_on_event_ignores_other_events(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("schedule_enabled", True)
    module._set_config_field("enabled", False)

    module.on_event({"event": "system.something", "params": {}})
    assert module._get_config_field("enabled") is False


def test_on_event_noop_when_schedule_disabled(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("schedule_enabled", False)
    module._set_config_field("enabled", False)

    module.on_event(
        {
            "event": "parameters.time.now",
            "params": {"hour": 18, "minute": 0, "weekday": 0},
        }
    )
    assert module._get_config_field("enabled") is False


def test_configure_creates_device(cleep_session):
    module = _start_app(cleep_session, start=False)
    module._configure()

    devices = module._search_devices("type", "rgbxmastree")
    assert len(devices) == 1
    assert devices[0]["name"] == "RGB Xmas Tree"
    assert devices[0]["on"] is False


def test_on_syncs_device(cleep_session):
    module = _start_app(cleep_session)
    module._tree = _mock_tree()
    module._set_config_field("mode", MODE_SOLID)
    module._configure()

    module.on()

    devices = module._search_devices("type", "rgbxmastree")
    assert len(devices) == 1
    assert devices[0]["on"] is True
    assert devices[0]["ready"] is True
    assert devices[0]["mode"] == MODE_SOLID
