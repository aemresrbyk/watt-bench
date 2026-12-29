# Phase 4 — Automated sweep

**Status:** 🟨 Firmware compiles for the ESP32, C core tested against Python; not yet run on hardware · **Hardware:** ESP32 DevKit, 2× INA226 module

## Goal

ESP32 sets the load, two INA226s measure both sides of the DUT, one command produces a full
efficiency sweep as CSV.

## Wiring

| From | To | Note |
|------|----|------|
| Bench supply + | INA226 #1 IN+ | |
| INA226 #1 IN− | DUT input + | |
| DUT output + | INA226 #2 IN+ | |
| INA226 #2 IN− | load MOSFET drain | |
| ESP32 GPIO21 / GPIO22 | SDA / SCL of both INA226 | I²C, shared |
| ESP32 3V3 / GND | VCC / GND of both INA226 | |
| ESP32 5V (VIN) | U1 LM358 pin 8 | op-amp supply from USB, so it is not counted as DUT input power |
| ESP32 GPIO25 | R1 33 kΩ of the load | replaces the Phase 3 pot |
| All grounds | one common point | supply −, DUT, load Rs, ESP32, INA226s |

- **Addresses:** INA226 #1 with A0 = A1 = GND → 0x40. INA226 #2: bridge A0 to VS → 0x41.
- **VBUS:** most breakout boards tie VBUS to IN− (so the bus voltage is the DUT-side voltage). Check
  yours; if VBUS is a separate pin, connect it to IN−.

_Wiring photo:_ `images/04-wiring.jpg`

## Steps

### 10. Flash and talk to it
PlatformIO: `cd firmware && pio run -t upload && pio device monitor -b 115200`.
Arduino IDE: open `firmware/watt_bench/watt_bench.ino`, copy `firmware/lib/wb_core/wb_core.{h,c}`
next to it, board "ESP32 Dev Module". Expect `# watt-bench fw 0.2  INA226 in:ok out:ok`.
`MISSING` means wiring or address.

### 11. Calibrate the shunts
The modules' 0.1 Ω shunts are ±1 %, the biggest error in the whole bench
([error budget](HOW-IT-WORKS.md#error-budget-how-sure-is-82-)). For each INA226: put the multimeter in
series, `set 300`, `read`, then

```
R_real = R_INA × (I_reported / I_multimeter)
```

Put the two values in `R_INA_IN` / `R_INA_OUT` in the sketch. Then the load itself: measure Rs with the
multimeter (→ `R_LOAD`), `set 750`, measure U1 pin 3 (Vm) and update
`VSET_MAX_new = VSET_MAX_old × Vm / (0.750 A × R_LOAD)`. Re-flash, re-check.

| | R_INA nominal | I reported | I multimeter | R_INA calibrated |
|---|---|---|---|---|
| INA226 #1 | 0.100 Ω | | | |
| INA226 #2 | 0.100 Ω | | | |

### 12. Safety check before the first sweep
`set 100` with no DUT connected → the reading should show ~0 A and nothing should get warm. Then
`sweep test 760 3` on the bench supply set to 5 V as DUT, and confirm `# DONE, load off`. Try
Ctrl-C in the logger once and confirm the load switches off. Pull SDA during `set 100`: expect
`# ERROR: INA226 read failed, load off` at once. Send `set 100` and wait: off after 2 minutes. The laptop
tests cover this logic, not your wiring, so do it for real before you trust it.

### 13. Sweep both regulators

```bash
python host/logger.py --port /dev/cu.usbserial-0001 --dut lm317   --vin 12 --imax 200 --steps 25
python host/logger.py --port /dev/cu.usbserial-0001 --dut mc34063 --vin 12 --imax 450 --steps 25
```

Repeat at 10 V and 15 V. Supply current limit 0.5 A every time.

## Results

- Calibrated shunts:
- Sweep time per regulator:
- Did any safety flag fire? Which one, why?

## What went wrong

_…_

## Next

→ [Phase 5 — Analysis](05-analysis.md)
