# How Watt Bench works, end to end

This document explains the project without assuming you can read the code: **what was built, why it
was built that way, and which file it lives in**. Read it in order; each section builds on the one
before. Interview-style questions and answers are at the end.

---

## 0. The big picture

```
 bench supply ──► INA226 #1 ──► regulator under test ──► INA226 #2 ──► electronic load
   (12 V)          Vin, Iin        (LM317 / MC34063)       Vout, Iout     (sinks a set current)
                      │                                        │                ▲
                      └──────────────── I²C ───────────────────┤                │ PWM → RC → Vset
                                                              ESP32 ────────────┘
                                                                │ USB serial, one CSV line per step
                                                              laptop: logger.py → analyze.py
```

- **Efficiency** = power out / power in = (Vout · Iout) / (Vin · Iin). Two meters, four numbers.
- **The load** is what makes it automatic. A resistor gives one current per resistor; the electronic
  load gives any current the ESP32 asks for, so one command sweeps 0 → 0.45 A in 25 steps.
- **No hardware yet?** `sim/sweep_sim.py` writes the same CSV the firmware will print, from loss models,
  so the logger, analysis and plots are tested before the first solder joint. Simulated files live in
  `data/sim/` and their plots say SIMULATED in the caption; measured files live in `data/raw/`.

| Phase | What | Status |
|-------|------|--------|
| 1 | LM317 by hand, resistor loads | Planned |
| 2 | MC34063 buck converter | Designed, build pending |
| 3 | Electronic load | Designed, build pending |
| 4 | INA226 + ESP32 automated sweep | Firmware written and core tested; not yet on hardware |
| 5 | Analysis: measured vs. model | Pipeline done on simulated data |
| 6 | Custom board (KiCad + perfboard) | Planned |

---

## 1. Why a linear regulator can't be efficient

File: `src/design.py` → `lm317()`, `src/models.py` → `lm317_efficiency()`.

A linear regulator is a transistor used as a variable resistor between input and output. The same
current flows in and out (plus a few mA), so:

```
P_in  = Vin · I            P_out = Vout · I            P_loss = (Vin − Vout) · I   → heat
η     = Vout / Vin          (at most)
```

At 12 V → 5 V the ceiling is **5/12 = 42 %**. No chip can beat it; a better LM317 only gets closer.
Two small extras pull it below the ceiling:

- **The divider current.** Vout/(R1+R2) ≈ 3.8 mA flows through R1 and R2 to ground. It is drawn from
  the supply but never reaches the load. At 10 mA load that is a big share; at 200 mA it is noise.
- **The adjust-pin current** (~50 µA). Also why `lm317()` solves R2 from `(Vout − 1.25) / (1.25/R1 + Iadj)`
  instead of the textbook `R1 · (Vout/1.25 − 1)`: 977 Ω instead of 990 Ω. On the bench the pot is
  trimmed to 5.00 V with the multimeter anyway.

**Heat sets the current limit, not the chip's 1.5 A rating.** At 12 → 5 V every 100 mA is 0.7 W.
A TO-220 in free air is roughly 50 °C/W, so 1.5 W already means +75 °C. `lm317()` prints
`i_max_no_heatsink ≈ 0.21 A`; the LM317 sweeps stop at 0.20 A unless it gets a heatsink.

---

## 2. The buck converter: chopping instead of burning

Files: `src/design.py` → `mc34063_buck()`, schematic `hardware/mc34063-buck.png`, Phase 2 guide.

A buck converter switches the input on and off and smooths the result with an inductor and a
capacitor. An ideal switch has either no voltage across it (on) or no current through it (off), so
it burns nothing; the losses come from the parts not being ideal.

```
switch ON  (time ton):  Vin → switch → L → load      inductor current ramps up, L stores energy
switch OFF (time toff): GND → diode  → L → load      inductor keeps the current flowing, ramps down
average output ≈ Vin · ton / (ton + toff)            → set by the feedback loop to hit 5 V
```

### 2.1 Design, step by step (MC34063 datasheet / ON Semi AN920 equations)

Targets: Vin 10–15 V (12 V nominal), Vout 5.0 V, Iout 0.4 A, ~50 kHz. Run `python src/design.py`.

| Step | Equation | Result | Chosen |
|------|----------|--------|--------|
| On/off ratio at the lowest Vin | (Vout + Vf) / (Vin,min − Vsat − Vout) = 5.4 / 4 | 1.35 | |
| Times in one 20 µs period | ton = 11.5 µs, toff = 8.5 µs | duty 57 % | below the chip's ~86 % max |
| Timing capacitor | Ct = 4·10⁻⁵ · ton | 460 pF | **470 pF** |
| Peak switch current | Ipk = 2 · Iout | 0.8 A | |
| Current-sense resistor | Rsc = 0.3 V / Ipk | 0.375 Ω | **0.33 Ω** → Ipk 0.91 A → Iout,max ≈ 0.45 A |
| Inductor | L ≥ (Vin,min − Vsat − Vout) / Ipk · ton | 57 µH | **100 µH**, saturation ≥ 1.2 A |
| Output capacitor | Co ≥ Ipk · (ton + toff) / (8 · Vripple), 50 mV | 40 µF | **220 µF low-ESR** |
| Output voltage | Vout = 1.25 · (1 + R2/R1), R1 = 1.2 kΩ | R2 = 3.6 kΩ | **3.6 kΩ** → exactly 5.00 V |

- **Vsat ≈ 1 V** is the drop of the MC34063's internal Darlington switch. Vf ≈ 0.4 V is the 1N5819
  Schottky. Both appear in every equation because they are the two biggest losses (section 2.2).
- **Why a Schottky diode:** lower forward drop (0.4 V vs. ~0.8 V) and no slow reverse recovery. A
  1N4007 here would run hot and waste a few percent.
- **Why the inductor's saturation current matters:** past saturation the core stops storing energy,
  inductance collapses and the current spikes. Isat must be above Ipk (0.91 A), so ≥ 1.2 A.
- **Why 220 µF instead of 40 µF:** the 40 µF only covers the charge; in practice the ripple is set by
  the capacitor's ESR (ΔI × ESR). A low-ESR 220 µF keeps it near the 50 mV target.
- **Same formula as Project 3:** Vout = 1.25 · (1 + R2/R1) is exactly the LM317 equation. Both chips
  compare a fraction of Vout with an internal 1.25 V reference.
- **The MC34063 is not a classic PWM controller.** Its comparator lets whole oscillator cycles through
  or blocks them, and the current-sense resistor cuts a cycle short. The output looks "bursty", and
  at light load it skips cycles. The equations size the parts for the worst case; the real switching
  pattern is something to look at with a scope one day.

### 2.2 Where the watts go: the loss model

File: `src/models.py` → `buck_losses()`. Five terms, each with a physical cause:

| Loss | Formula | Why |
|------|---------|-----|
| switch | Iout · Vsat · D | the Darlington drops ~1 V while it conducts |
| diode | Iout · Vf · (1 − D) | the Schottky drops ~0.4 V while the current freewheels |
| copper | Irms² · (R_L + Rsc · D) | inductor winding resistance + current-sense resistor |
| switching | ½ · Vin · Iout · t_sw · f | voltage and current overlap during each edge |
| quiescent | Vin · Iq | the chip's own ~4 mA supply current |

Irms is not Iout: the inductor current is a triangle with a ripple of 0.57 A at 12 V. Above half of that
(0.28 A) it never reaches zero and Irms² = Iout² + ripple²/12. Below, the chip works in bursts of full
pulses and Irms² = 2/3 · ripple · Iout. The switch and diode losses keep their formulas in both cases,
because the balance of volt-seconds on the inductor fixes how the charge divides between them.

At 12 V / 0.4 A the model gives ~0.43 W of loss for 2 W out: **~82 %**. At 0.05 A the quiescent term
dominates and efficiency falls to ~73 %. The switch term is the biggest, which is why modern buck
chips use a MOSFET switch with a few mΩ of resistance instead of a 1 V Darlington. That is the
hypothesis Phase 5 tests: the model can only predict, the bench can only measure the total.

---

## 3. The electronic load: an op-amp holding a current

Files: schematic `hardware/eload.png`, `src/design.py` → `electronic_load()`, Phase 3 guide.

```
Vset ──►(+) LM358 ──R3 100 Ω──► gate   IRLZ44N   drain ◄── DUT output
             (−) ◄──R5 1 kΩ──┐          source
                             └──────────► Rs 1 Ω ──► GND        I = Vset / Rs
```

- **The loop:** the op-amp raises the gate voltage until the voltage across Rs equals Vset. The MOSFET
  works as a voltage-controlled resistor (its linear region), turning the DUT's power into heat.
  With Rs = 1 Ω, **1 mV of Vset = 1 mA of load**.
- **Vset from PWM:** the ESP32 has no real DAC we can trust (and the classic ESP32's 8-bit DAC is
  too coarse). PWM at 10 kHz, 12-bit, through R1 33 kΩ / R2 10 kΩ / C1 10 µF:
  - the divider scales 3.3 V down to **0.767 V full scale → 0.77 A**, giving **0.19 mA steps**;
  - its Thevenin resistance (7.7 kΩ) with C1 is a low-pass with τ = 77 ms (corner ~2 Hz), so the
    10 kHz PWM ripple is ~0.1 mA;
  - the cost is speed: it takes 5τ ≈ 0.4 s to settle, so the firmware waits 1 s per step.
- **R3, R4, R5, C2 are about stability, not DC.** The MOSFET gate is ~1.7 nF of capacitance; an op-amp
  driving a capacitor through a feedback loop can oscillate. R3 isolates the op-amp output from the
  gate, and C2 (10 nF) from the output to the inverting input slows the loop down at high frequency
  while R5 keeps the shunt feedback from shorting C2. A DC bench does not need speed, so slow and
  stable is the right trade. R4 keeps the MOSFET off when the op-amp is unpowered.
- **Why LM358:** its inputs work down to 0 V on a single supply (Vset starts at 0), and on 5 V its
  output reaches ~3.5 V, enough for a logic-level MOSFET at under 1 A.
- **Why IRLZ44N:** logic-level (fully controlled with 2–3 V on the gate) and a TO-220 package that
  bolts to a heatsink.
- **Heat:** the MOSFET burns (Vout − I·Rs)·I, up to ~3 W at 5 V / 0.6 A. Without a heatsink
  (62 °C/W) that would be about +160 °C; with a small heatsink (~15 °C/W) about +45 °C. The firmware stops
  above 3 W. Rs dissipates I²·R = 0.6 W at full current, hence the 5 W part (cool and stable value).

---

## 4. Measuring power

Files: `firmware/watt_bench/watt_bench.ino` (I²C), `firmware/lib/wb_core` (conversions), `src/design.py` → `ina226()`.

- **High-side sensing:** each INA226 sits in the + wire (IN+ toward the source, IN− toward the load)
  and measures two things: the tiny voltage across its shunt (current) and the bus voltage (IN− to
  GND). Ground stays one common wire, which keeps the wiring simple.
- **Resolution:** shunt LSB 2.5 µV / 0.1 Ω = **25 µA**, bus LSB **1.25 mV**. Full scale 81.92 mV / 0.1 Ω
  = **0.82 A**, which is why the firmware limit is 0.76 A.
- **Averaging:** each chip averages 16 conversions of 1.1 ms (≈ 35 ms per reading); the firmware then
  averages 8 readings per step. Noise drops, the sweep stays at ~1 s per step.
- **Why the conversion lives in C *and* Python:** `wb_shunt_current()` and `wb_bus_voltage()` are the
  firmware; `bench.shunt_current()` and `bench.bus_voltage()` are their Python twins used by the
  simulator. `tests/test_core.py` checks they agree.

### Error budget: how sure is "82 %"?

η = (Vout · Iout) / (Vin · Iin) multiplies four measurements. A datasheet limit means "somewhere inside",
not "one standard deviation", so each limit is divided by √3 (rectangular distribution). Independent relative
contributions then add in quadrature, and the result is doubled (k = 2, about 95 %):

| Source (limit) | Uncalibrated | Calibrated |
|--------|--------------|------------|
| INA226 gain error (each of 4) | 0.1 % | 0.1 % |
| module shunt resistor tolerance (each current) | 1 % | ~0.2 % |
| INA226 offsets: shunt 10 µV = 0.1 mA, bus 7.5 mV | same | same |
| **η at 0.4 A (82 %)** | **±1.3 points** | **±0.4 points** |
| **η at 10 mA (about 43 %)** | | **±0.8 points** |

The formula is `eff_uncertainty()` in `src/design.py`; `analyze.py` draws it as error bars (add `--calibrated`
after step 11 of Phase 4). At normal load the shunt tolerance dominates, so Phase 4 measures each module's real shunt value against the
multimeter and puts it in the firmware. Two more effects are not in the table:

- **Wiring drop:** the INA226 measures voltage at its own terminal, not at the DUT. Resistance in the
  wires between them counts as DUT loss. Short, thick wires; screw terminals beat breadboard contacts.
- **Light load:** below ~10 mA the current reading is a few hundred LSBs and the offset of 0.1 mA is 1 % or more of it, so
  `analyze.py` skips those points (`MIN_IOUT`).

---

## 5. The sweep and the safety net

Files: `firmware/watt_bench/watt_bench.ino`, `firmware/lib/wb_core`, `host/logger.py`.

For each step from 0 to Imax:
1. `wb_duty_for_current()` turns the target current into a PWM code (open loop: I · Rs / Vset,max).
2. Wait 1 s for the RC filter and the parts' temperature to settle. Both meters are read and checked about
   every 40 ms meanwhile.
3. Read both INA226s 8 times (each reading is checked too), average, build a `wb_point` (Vin, Iin, Vout, Iout, Pin, Pout, η, P_FET).
4. `wb_check()` against the limits; print the CSV line.
5. Any flag → load off, stop, print the reason. `stop` over serial does the same, also in the middle of a step.
   A meter that does not answer counts as a fault. Without an output voltage the sweep ends after step 0.

`set <mA>` holds the load for calibration. It is watched in the same way and switches off after 2 minutes
without a command, so a closed laptop does not leave the MOSFET cooking.

The target current is open loop on purpose: the PWM high level and the resistor tolerances make the
real current a few percent off, **but the measured current is what gets recorded**, so the curve is
right even when the step positions are slightly off.

| Flag | Trips when | Protects |
|------|-----------|----------|
| `over_current` | \|Iout\| > 0.76 A (magnitude: a meter with swapped wires reads negative) | INA226 range, wiring |
| `input_current` | \|Iin\| > 0.80 A | INA226 range, DUT |
| `fet_power` | P_FET > 3 W | load MOSFET |
| `dut_collapse` | Vout < 90 % of its first-step value | DUT in current limit or overheating |

`host/logger.py` sends `sweep <dut> <imax_mA> <steps>`, writes each CSV line
to `data/raw/<dut>_<vin>V_<time>.csv` as it arrives, and puts settings, calibration constants, the firmware's `#` messages and
the way the sweep ended into a `.json` beside it. At the end (also on Ctrl-C) it sends `stop` until the
firmware confirms; if it does not, the logger tells you to switch the supply off.

---

## 6. Simulator and tests

- `sim/sweep_sim.py` runs the loss models at 10, 12 and 15 V, quantises every value to the INA226 LSBs,
  adds a little noise and applies the same safety check. Output: the firmware's exact CSV format.
- `tests/test_core.py` compiles `wb_core.c` with `cc -Wall -Wextra -Werror -pedantic`, loads it via
  `ctypes` and compares it with `src/bench.py` on 2000 random points and every edge case (negative
  shunt readings, duty clamping, each safety flag).
- `tests/test_pipeline.py` checks the design numbers, that the models obey physics (the LM317 never
  beats Vout/Vin, the buck always does), and the sim → CSV → analysis round trip.

What the tests **cannot** show: that the firmware's I²C and PWM code work on a real ESP32. That is
the first job of Phase 4.

---

## 7. Interview-style questions

**"Why is the LM317 only 41 % efficient? Is it a bad chip?"**
No. Any linear regulator is capped at Vout/Vin: same current in and out, the voltage difference
becomes heat. 5/12 = 42 %; the divider current costs the last percent.

**"So why would anyone use a linear regulator?"**
No switching noise, almost no output ripple, two parts, cheap. When Vin is close to Vout (3.6 V → 3.3 V)
the efficiency is fine anyway. For analog or RF supplies a quiet LDO after a buck is a common pair.

**"Where does your buck converter lose power?"**
Mostly in the MC34063's Darlington switch (~1 V drop while conducting) and the Schottky diode (~0.4 V
while freewheeling). At light load the chip's own 4 mA supply current dominates. The model in
`src/models.py` splits it; the bench measures the total and checks the split is plausible.

**"How does the electronic load work?"**
An op-amp drives a MOSFET until the voltage on a 1 Ω shunt equals the setpoint, so I = Vset / 1 Ω.
The setpoint is ESP32 PWM, divided and RC-filtered to a DC level.

**"Why would that circuit oscillate, and what did you do about it?"**
The MOSFET gate is a capacitor inside a feedback loop. A gate resistor isolates it, and a capacitor
from the op-amp output to its inverting input rolls off the loop gain at high frequency. The load
only needs DC, so I traded speed for stability.

**"How accurate is your efficiency number?"**
Four measurements multiply. Uncalibrated, the 1 % module shunts dominate: about ±1.3 points at 82 %. After
calibrating each shunt against a multimeter, about ±0.4 points; at 10 mA the meter offsets keep it at ±0.8. Wiring drop between meter and DUT adds a
systematic error, kept small with short, thick wires.

**"Why test the C code on the laptop?"**
The same math lives in Python (simulator, analysis) and C (firmware). Compiling the C on the laptop
and comparing outputs catches a units or sign bug before it becomes a wrong curve, or a load that
doesn't switch off.

**"What would you do differently?"**
A MOSFET-switch buck (synchronous) to see how much of the loss was the Darlington; a lower-value
shunt for higher currents; a cheap scope to look at ripple and the MC34063's burst-mode switching.
