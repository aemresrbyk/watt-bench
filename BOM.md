# Bill of Materials

Prices left blank on purpose: fill in what you actually paid. Values come from `python src/design.py`.

## Bench equipment (all phases)

| Item | Notes |
|------|-------|
| Bench power supply, 0–30 V / 0–10 A, adjustable current limit | The current limit is the most important safety feature on the bench |
| Multimeter | Phase 1 measurements and Phase 4 calibration |
| Banana → crocodile / banana → breadboard leads | Supply output to the breadboard |
| Breadboard, jumper wires | Already had |

## Phase 1 — manual baseline

| Part | Qty | Notes |
|------|-----|-------|
| LM317 board from Project 3 (LM317T, R1 330 Ω, 10 kΩ pot) | 1 | Already had |
| Resistor 100 Ω, 0.5 W | 1 | ≈ 50 mA at 5 V |
| Resistor 47 Ω, 1 W | 1 | ≈ 106 mA, 0.53 W |
| Resistor 33 Ω, 2 W | 1 | ≈ 152 mA, 0.76 W |
| *Optional:* small TO-220 heatsink for the LM317 | 1 | Allows sweeps above 0.2 A |

## Phase 2 — MC34063 buck converter

| Part | Qty | Notes |
|------|-----|-------|
| MC34063A, DIP-8 | 1 | Buy two: the first one may not survive a wiring mistake |
| Inductor 100 µH, saturation current ≥ 1.2 A | 1 | Radial power inductor; check Isat in the listing, not just µH |
| 1N5819 Schottky diode | 1 | Not a 1N4007 |
| Resistor 0.33 Ω, 1 W | 1 | Rsc, current limit |
| Resistors 1.2 kΩ and 3.6 kΩ, 1 % | 1 each | Feedback divider, sets 5.00 V |
| Capacitor 470 pF ceramic | 1 | Ct, timing |
| Electrolytic 100 µF / 25 V | 1 | Cin |
| Electrolytic 220 µF / 16 V, low-ESR | 1 | Co |
| Resistors 22 Ω / 2 W, 15 Ω / 3 W | 1 each | Extra loads for step 6 |

## Phase 3 — electronic load

| Part | Qty | Notes |
|------|-----|-------|
| LM358, DIP-8 | 1 | Dual op-amp, one half used |
| IRLZ44N (logic-level N-MOSFET, TO-220) | 1 | Any logic-level TO-220 N-MOSFET rated ≥ 30 V / 10 A works |
| TO-220 heatsink + insulating pad or paste | 1 | ~15 °C/W or better |
| Resistor 1 Ω, 5 W | 1 | Rs, the current-setting shunt |
| Resistors 33 kΩ, 10 kΩ (×2), 1 kΩ, 100 Ω | | R1, R2/R4, R5, R3 |
| Capacitors 10 µF, 10 nF, 100 nF | 1 each | C1 filter, C2 compensation, U1 decoupling |
| Resistor 47 kΩ + 10 kΩ potentiometer | 1 each | Manual setpoint for the first test |

## Phase 4 — automated sweep

| Part | Qty | Notes |
|------|-----|-------|
| ESP32 DevKit (ESP32-WROOM-32) | 1 | The same board as bearing-pulse; one bench at a time |
| INA226 breakout module (R100 shunt) | 2 | I²C power monitor, 36 V max; one needs its A0 bridged → 0x41 |
| USB data cable | 1 | Already had |

## Phase 5 — analysis

Nothing to buy. Optional third DUT: the LM2596 buck module already bought for bearing-pulse.

## Phase 6 — custom board

| Part | Qty | Notes |
|------|-----|-------|
| Perfboard, FR4, plated holes, 2.54 mm | 1 | |
| Screw terminals, 2-pin, 5.08 mm | 4 | Supply in, DUT in, DUT out, spare |
| Female headers 1×40 | 1 strip | ESP32 socket |
| *Not planned:* fabricated PCB | | Gerbers will be order-ready in `hardware/pcb/` |
