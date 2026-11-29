# Phase 5 — Analysis

**Status:** 🟨 Pipeline done on simulated data; real data pending · **Hardware:** none (laptop)

## Goal

Turn the sweeps into efficiency curves, put them next to the loss model, and explain every place
where measurement and model disagree.

```bash
python src/analyze.py data/raw     # -> images/meas-efficiency-<vin>V.png, meas-buck-vs-vin.png
```

## Steps

### 14. Measured vs. model
For each input voltage: measured points (solid) and model (dashed) on one plot, LM317 and MC34063
together, with the Vout/Vin ceiling drawn in. Questions to answer in writing:
- Does the LM317 sit just under the ceiling, as physics says it must?
- Where does the buck curve flatten, and at what efficiency?
- Below what current does the buck lose to the LM317, if anywhere? (The model says it never does at
  12 V; a light-load measurement could prove it wrong.)

### 15. Input voltage
`meas-buck-vs-vin.png`: the buck at 10, 12 and 15 V. The LM317's efficiency falls with Vin
(ceiling 50 → 42 → 33 %); how much does the buck's change?

### 16. Explain the gap
Where measurement ≠ model, find the reason before changing the model: wiring drop, a part value
different from the datasheet typical (Vsat, Vf, the inductor's DCR), temperature, calibration.
Measure what can be measured (inductor DCR with the multimeter, diode Vf at 0.3 A) and update
`src/models.py` with the measured value, not a fitted one.

### 17. Optional third DUT
The LM2596 module from bearing-pulse: a newer buck chip that switches at 150 kHz, with its own
integrated bipolar switch. 12 V → 5 V, same sweep, same plot. Does a newer chip beat my MC34063, and by
how much?

## Results

| Vin | LM317 η @ 0.15 A | MC34063 η @ 0.15 A | MC34063 η @ 0.4 A | Model @ 0.4 A |
|-----|-----------------|--------------------|-------------------|---------------|
| 10 V | | | | 82 % |
| 12 V | | | | 82 % |
| 15 V | | | | 82 % |

_The measured plot goes here after the first sweep: run `python src/analyze.py data/raw`, then remove the comment markers below._

<!-- ![measured efficiency at 12 V](../images/meas-efficiency-12V.png) -->

## What I learned

_…_

## Next

→ [Phase 6 — Custom board](06-custom-board.md)
