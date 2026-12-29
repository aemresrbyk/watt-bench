# Firmware (ESP32)

| Path | What |
|------|------|
| `lib/wb_core/` | Unit conversions, measurement point, safety check in plain C99. No Arduino code: compiles on the laptop too, where `tests/test_core.py` checks it against `src/bench.py`. |
| `watt_bench/watt_bench.ino` | I²C to both INA226s, PWM setpoint for the load, the sweep loop and the serial commands. Works with Arduino-ESP32 core 2.x and 3.x (the LEDC API changed in 3.0). |
| `platformio.ini` | PlatformIO build: `pio run -t upload`, then `pio device monitor -b 115200`. |

**Status:** written before the hardware arrived; the C core is tested and the sketch
compiles with `pio run` (26 % flash, 8 % RAM). `tests/test_firmware.py` runs the real sketch on the laptop
against a simulated bench: faults in the middle of a step, a dead I²C bus, a held load nobody asks about.
It has not run on an ESP32 yet. That is step 10 in [Phase 4](../docs/04-automated-sweep.md).

## Serial commands (115200 baud)

| Command | Does |
|---------|------|
| `id` | firmware version, which INA226 answered, calibration constants |
| `read` | one averaged measurement (CSV) at the current setpoint |
| `set <mA>` | hold a load current, watched, off after 2 min without a command; `set 0` = off |
| `sweep <dut> <imax_mA> <steps>` | 0 → imax, one CSV line per step, load off at the end |
| `stop` | load off now, within about 0.1 s also during a sweep |

## Calibration constants (top of the sketch)

`R_LOAD`, `VSET_MAX`, `R_INA_IN`, `R_INA_OUT`: nominal values until Phase 4 step 11 replaces them
with measured ones.
