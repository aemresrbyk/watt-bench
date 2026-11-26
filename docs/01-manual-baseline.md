# Phase 1 — Manual baseline (LM317)

**Status:** ⬜ Planned · **Hardware:** bench supply, multimeter, my LM317 board, power resistors

## Goal

Measure a linear regulator's efficiency by hand before automating anything, so the bench has a
reference to agree with. The LM317 board is the one from my lab Project 3 (LM317T, R1 = 330 Ω,
10 kΩ pot), there verified to reach its 1.25 V minimum output.

## You need

- Bench supply with current limit, multimeter, the LM317 board
- Load resistors: 100 Ω / 0.5 W, 47 Ω / 1 W, 33 Ω / 2 W (≈ 50, 106, 152 mA at 5 V)
- Parts list: [BOM.md](../BOM.md) (Phase 1)

## Steps

### 1. Set 5.00 V
Supply at 12.0 V, current limit 0.3 A. Disconnect the LED branch and the panel meter from the Project 3
board (they would draw current that is neither load nor regulator), trim the pot
until the output reads 5.00 V with no load (R2 ≈ 977 Ω; `python src/design.py` shows why not 990 Ω).

### 2. Measure each load
For each resistor: Vin and Vout with the multimeter, then Iin and Iout with the multimeter in series
(move it, one current at a time). Note the room temperature and whether the LM317 gets warm.
Stay at or below 0.2 A without a heatsink: at 12 → 5 V that is already 1.4 W in a TO-220.

| Load | Vin (V) | Iin (mA) | Vout (V) | Iout (mA) | Pin (W) | Pout (W) | η | Vout/Vin |
|------|---------|----------|----------|-----------|---------|----------|---|----------|
| 100 Ω | | | | | | | | |
| 47 Ω | | | | | | | | |
| 33 Ω | | | | | | | | |

### 3. Compare with the ceiling
η should sit just under Vout/Vin = 41.7 %. The gap is the divider current (≈ 3.8 mA) and the
adjust-pin current: check that Iin − Iout ≈ 3.8 mA. Repeat at 10 V and 15 V if time allows.

_Photo:_ `images/01-setup.jpg`

## Results

- Efficiency at 12 V, 150 mA:
- Measured Iin − Iout:
- Multimeter burden: did inserting the meter change Vout?

## What went wrong

_…_

## Next

→ [Phase 2 — Buck converter](02-buck-converter.md)
