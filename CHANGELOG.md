# Changelog

## [1.0.0] - 2026-12-13

### Added

- Option to restore last on/off after a Cleep restart (default on); UI stays in sync with the LEDs

### Fixed

- Startup no longer leaves the tree off while the UI still shows on (schedule time unavailable, or power not reapplied)
- Startup with schedule already in the ON window and `enabled=True` now paints the LEDs (schedule only toggled on state *changes*, so boot stayed dark after `Apa102Tree.open()`)
- Document `set_schedule` time and weekday dictionaries so publication documentation checks pass

## [0.2.0] - 2026-12-04

### Changed

- Rework for The Pi Hut RGB Xmas Tree HAT (APA102, GPIO12 data / GPIO25 clock)
- Depend on `gpios` and reserve the HAT pins instead of Pico firmwares
- Rainbow mode: random colour on every LED at start, then random LED hue/brightness updates
- Christmas mode: random red/green per LED at start; at most ~1/3 fade, then random red/green pick and fade in
- APA102: dim via RGB scaling with global brightness at max (avoids 5-bit PWM flicker)
- Animation speed gauge: log curve + tighter range (smoother mid, capped max)
- Custom colour uses design-system `config-color` picker (requires Cleep UI with config-color)

### Added

- Software-SPI APA102 driver on RPi.GPIO (same stack as cleepapp-gpios)
- RPC: `on`, `off`, `set_color`, `set_brightness`, `set_mode`, `set_speed`, `set_schedule`
- Lighting modes: solid, twinkle, rainbow, chase, christmas (legacy `redgreen` alias)
- Daily schedule (on/off times + weekdays) driven by `parameters.time.now`
- Config UI: power, mode, animation speed, colour presets, schedule, brightness
- Hardware help image: side view of HAT↔GPIO right-angle gold pins (elbow outward)
- Dashboard widget (`rgbxmastree`) with on/off

### Removed

- Pico / MicroPython firmwares and related scaffolding

## [1.0.0] - 2026-11-24

### Added

- First release
- UF2 firmware `hello_cleep` (Waveshare Pico-OLED-1.3): Cleep logo + Hello Cleep
- MicroPython firmware `hello_cleep_mpy`: same OLED layout as `hello_cleep` (serial flash)
- `hello_cleep_mpy` 0.1.1: always call `main()` on load (blank screen if soft-reset left the board in REPL)

### Fixed

- `hello_cleep` 0.1.3: SH1107 SPI path matches Waveshare C (`reverse` on GDDRAM bytes, longer reset)
