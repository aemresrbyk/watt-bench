# Phase 3 — Electronic load

**Status:** 🟨 Design and schematic done; build pending · **Hardware:** LM358, IRLZ44N + heatsink, 1 Ω / 5 W, resistors, capacitors

## Goal

Replace the box of power resistors with one circuit that sinks any current from 0 to 0.77 A on
command: I = Vset / Rs.

![electronic load schematic](../hardware/eload.png)

## You need

- Parts from [BOM.md](../BOM.md) (Phase 3)
- For the first test, a manual setpoint instead of the ESP32: 47 kΩ from 5 V to a 10 kΩ pot to GND,
  wiper to U1 pin 3 (+). That gives 0 … 0.88 V, i.e. 0 … 0.88 A: keep the supply current limit at
  0.5 A so the top of the pot can't overload anything.

## Steps

### 7. Build and check DC
Bolt Q1 to its heatsink first. Power U1 from 5 V with 100 nF across pins 8 and 4. Use the bench
supply at 5 V as the "DUT" (current limit 0.5 A), multimeter in series with the drain.
Turn the pot: the multimeter current should follow Vset / 1 Ω. Write down 5 points.

| Vset (mV, at U1 pin 3) | Expected (mA) | Measured (mA) | Error |
|------------------------|---------------|---------------|-------|
| | | | |

### 8. Check stability
At a fixed setting the current must sit still. Signs of oscillation: the MOSFET is warm at **zero**
current, the reading jumps, or a faint whine. Fixes, in order: check C2 (10 nF) is from U1 pin 1 to
pin 2, increase C2 to 47 nF, increase R3 to 220 Ω.

### 9. Heat run
Hold 0.5 A at 5 V (2 W in Q1) for 5 minutes. The heatsink should be warm, not too hot to touch.
If it is, the firmware's 3 W limit is too high for your heatsink: lower `LIMITS.pfet_max`.

_Photo:_ `images/03-eload.jpg`

## Results

- Setpoint accuracy (worst error in the table):
- Stable with C2 = 10 nF?
- Heatsink temperature after 5 min at 2 W:

## What went wrong

_…_

## Next

→ [Phase 4 — Automated sweep](04-automated-sweep.md)
