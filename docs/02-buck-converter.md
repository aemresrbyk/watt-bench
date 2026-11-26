# Phase 2 — Buck converter (MC34063)

**Status:** 🟨 Design and schematic done; build pending · **Hardware:** MC34063A, 100 µH inductor, 1N5819, capacitors, resistors

## Goal

Design a 12 V → 5 V / 0.45 A buck converter from the datasheet equations, build it on a breadboard,
and measure it the same way as the LM317 in Phase 1.

![MC34063 buck schematic](../hardware/mc34063-buck.png)

## Design (from `python src/design.py`)

| Part | Value | Why (full derivation in [HOW-IT-WORKS §2](HOW-IT-WORKS.md#2-the-buck-converter-chopping-instead-of-burning)) |
|------|-------|-----|
| Ct | 470 pF | sets ~50 kHz: Ct = 4·10⁻⁵ · ton |
| Rsc | 0.33 Ω, 1 W | current limit 0.3 V / 0.33 Ω = 0.91 A peak → 0.45 A out |
| L1 | 100 µH, Isat ≥ 1.2 A | ≥ 57 µH needed; saturation must stay above the 0.91 A peak |
| D1 | 1N5819 Schottky | 0.4 V drop, fast; a 1N4007 would run hot |
| Co | 220 µF low-ESR | 40 µF covers the charge; ESR sets the real ripple |
| Cin | 100 µF | supplies the pulsed input current locally |
| R1 / R2 | 1.2 kΩ / 3.6 kΩ | 1.25 · (1 + 3.6/1.2) = 5.00 V, the same equation as the LM317 |

## Steps

### 4. Build
Keep the high-current loop short: Cin → U1 (pins 6, 7, 1, 8, 2) → D1 → Co → back to Cin's ground.
Long wires in this loop add inductance, spikes and noise. Use the breadboard's power rails only for
the input; put D1, L1 and Co right next to U1.

_Photo:_ `images/02-buck-breadboard.jpg`

### 5. First power-on
Supply at 12 V with the **current limit at 100 mA**, no load. Expect ~5.0 V out and a few mA in.
If the supply hits its limit: wrong diode direction or a short. If Vout ≈ Vin: the switch is stuck
on (check pin 5 feedback wiring). If the multimeter has a frequency mode, measure pin 2 (expect tens
of kHz, bursty at no load).

### 6. Measure with the Phase 1 resistors
Same table as Phase 1, current limit raised to 0.5 A. Add a 22 Ω / 2 W (≈ 0.23 A) and a 15 Ω / 3 W
(≈ 0.33 A): the buck can go further than the LM317.

| Load | Vin (V) | Iin (mA) | Vout (V) | Iout (mA) | η | LM317 η (Phase 1) |
|------|---------|----------|----------|-----------|---|-------------------|
| 100 Ω | | | | | | |
| 47 Ω | | | | | | |
| 33 Ω | | | | | | |
| 22 Ω | | | | | | — |
| 15 Ω | | | | | | — |

Feel the parts after a minute at 0.33 A: which one is warmest? (The loss model says the MC34063.)

## Results

- Efficiency at 12 V, 150 mA: LM317 vs. MC34063
- Warmest part:
- Vout at no load and at 0.33 A (load regulation):

## What went wrong

_…_

## Next

→ [Phase 3 — Electronic load](03-electronic-load.md)
