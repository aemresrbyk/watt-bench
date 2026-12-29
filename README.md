# Watt Bench

**Where do the watts go? An automated bench that measures regulator efficiency — and the linear and switching regulators I built to put on it.**

An ESP32 drives a home-made electronic load, two INA226 power monitors measure what goes into and comes out of the regulator, and a laptop turns the sweep into efficiency curves. The regulators under test are my own breadboard builds: an LM317 linear regulator and an MC34063 buck converter. Every phase is a step-by-step build log, including what went wrong.

> 🚧 Work in progress. Design, firmware, simulator and analysis are written; the hardware is being built phase by phase.

---

## Why

"A switching regulator is more efficient than a linear one" is a sentence in every textbook. This project measures it, and asks the questions the sentence skips:

- **How much** more efficient, at which load current and which input voltage?
- **Where** does the lost power go: the switch, the diode, the copper, the chip itself?
- **When** does the textbook answer flip? (At very light load a buck converter's own supply current dominates.)
- **How sure** am I of a number like "82 %"? Four measurements go into it, each with its own error.

## Architecture

```mermaid
flowchart LR
  PSU["Bench supply<br/>10–15 V, current limit ON"] --> INA1["INA226 #1<br/>Vin, Iin"]
  INA1 --> DUT["Device under test<br/>LM317 · MC34063 · LM2596"]
  DUT --> INA2["INA226 #2<br/>Vout, Iout"]
  INA2 --> LOAD["Electronic load<br/>LM358 + IRLZ44N + 1 Ω"]
  ESP["ESP32"] -- "PWM → RC filter → Vset" --> LOAD
  INA1 -- "I²C" --> ESP
  INA2 -- "I²C" --> ESP
  ESP -- "USB serial · CSV" --> PC["Laptop<br/>logger.py → analyze.py"]
```

| Block | What it does | Key numbers | Details |
|-------|--------------|-------------|---------|
| Electronic load | Sinks a set current: the op-amp drives the MOSFET until V(Rs) = Vset, so I = Vset / Rs | 0–0.77 A, 0.19 mA steps | [schematic](hardware/eload.png) · [Phase 3](docs/03-electronic-load.md) |
| INA226 ×2 | High-side power monitors on both sides of the DUT | 0.82 A full scale, 25 µA / 1.25 mV LSB | [Phase 4](docs/04-automated-sweep.md) |
| ESP32 | Steps the load current, waits for it to settle, averages, checks safety limits, prints CSV | 1 s per step, 8× averaging | [firmware](firmware/README.md) |
| DUT 1: LM317 | Linear regulator, 12 V → 5 V (my [Project 3](docs/01-manual-baseline.md) build) | efficiency ceiling Vout/Vin = 42 % | [Phase 1](docs/01-manual-baseline.md) |
| DUT 2: MC34063 | Buck converter designed from the datasheet equations | 5.0 V, 0.45 A max, ~50 kHz | [schematic](hardware/mc34063-buck.png) · [Phase 2](docs/02-buck-converter.md) |
| Laptop | Logs the sweep, plots efficiency against the loss model | | [Phase 5](docs/05-analysis.md) |

Every component value comes from [`src/design.py`](src/design.py), so changing a target is one edit and one re-run.

## Phases

| # | Phase | What it covers | Status |
|---|-------|----------------|--------|
| 1 | [Manual baseline](docs/01-manual-baseline.md) | LM317 at 12 V → 5 V, resistor loads, multimeter, efficiency by hand | ⬜ Planned (needs the bench) |
| 2 | [Buck converter](docs/02-buck-converter.md) | MC34063 designed from datasheet equations, built on breadboard, first measurements | 🟨 Design and schematic done; build pending |
| 3 | [Electronic load](docs/03-electronic-load.md) | Op-amp + MOSFET constant-current sink, stability, heat | 🟨 Design and schematic done; build pending |
| 4 | [Automated sweep](docs/04-automated-sweep.md) | 2× INA226, calibration, ESP32 firmware, serial logger, safety limits | 🟨 Firmware compiles for the ESP32 and passes its tests on a simulated bench; not yet run on hardware |
| 5 | [Analysis](docs/05-analysis.md) | Efficiency curves, measured vs. loss model, error budget | 🟨 Pipeline done on simulated data; real data pending |
| 6 | [Custom board](docs/06-custom-board.md) | Load + meters on one board, designed in KiCad, built on perfboard | ⬜ Planned |

Status: ⬜ Planned · 🟨 In progress · ✅ Done

Full walkthrough (what, why, which file) and interview-style Q&A: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md)

### Next steps

- [ ] Phase 1: LM317 baseline with resistor loads, efficiency table by hand
- [ ] Phase 2: build the MC34063 buck, first power-on with the supply current limit at 100 mA
- [ ] Phase 3: electronic load with a potentiometer setpoint, check I = Vset / Rs and stability
- [ ] Phase 4: flash the firmware, wire the INA226s, calibrate the shunts against the multimeter
- [ ] Phase 5: first measured sweep, replace the simulated plot below with real data
- [ ] Phase 5: explain every gap between measurement and model
- [ ] Phase 6: KiCad board, only after the breadboard version works

## Repository layout

```
watt-bench/
├── README.md          ← you are here
├── BOM.md             ← parts, per phase
├── docs/              ← one build guide per phase + HOW-IT-WORKS.md
├── src/
│   ├── design.py      ← every component value, from the datasheet equations
│   ├── models.py      ← loss models: what I expect to measure
│   ├── bench.py       ← Python reference of the firmware math
│   └── analyze.py     ← CSV → efficiency plots + summary
├── firmware/          ← ESP32 sketch + lib/wb_core (plain C, tested on the laptop)
├── host/logger.py     ← runs a sweep over USB serial, saves the CSV
├── sim/sweep_sim.py   ← simulated sweeps in the firmware's CSV format (no hardware needed)
├── tests/             ← C core == Python reference; pipeline; sketch and logger on simulated benches
├── hardware/          ← schematics (PNG now, KiCad in Phase 6)
├── data/              ← raw/ = measured, sim/ = simulated (never mixed)
└── images/            ← plots and photos used in the docs
```

## Hardware (short version)

Bench supply (0–30 V, current limit) · multimeter · ESP32 DevKit · 2× INA226 module · LM358 · IRLZ44N on a small heatsink · 1 Ω / 5 W resistor · MC34063A + 100 µH inductor + 1N5819 · my LM317 board from Project 3.
Full list: [BOM.md](BOM.md)

## Quick start (no hardware needed)

```bash
git clone https://github.com/aemresrbyk/watt-bench.git
cd watt-bench
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/design.py              # all design numbers, prints "ok"
python sim/sweep_sim.py           # simulated sweeps -> data/sim/
python src/analyze.py data/sim    # plots -> images/sim-*.png
python tests/test_core.py         # firmware C core == Python reference, prints "ok" (needs a C compiler)
python tests/test_pipeline.py     # design + models + sim -> CSV -> analysis, prints "ok"
python tests/test_firmware.py     # the real sketch against a simulated bench (needs a C++ compiler)
python tests/test_logger.py       # the logger against a fake serial port
```

With hardware: `python host/logger.py --port <port> --dut mc34063 --vin 12 --imax 450`, then `python src/analyze.py data/raw` ([Phase 4](docs/04-automated-sweep.md)).

## Results

### Expected (simulated: loss model, not a measurement)

![simulated efficiency, 12 V in](images/sim-efficiency-12V.png)

What the models predict at 12 V → 5 V: the LM317 can never pass its **42 % ceiling** (Vout/Vin); the buck should reach **~80 %** above 0.1 A and drop at light load, where its own ~4 mA supply current is a large share of a small output.

Where the buck's watts go, according to the same model:

![modelled buck losses, 12 V in](images/model-buck-losses-12V.png)

Above about 100 mA the internal Darlington switch (~1 V drop) is the biggest single loss; below that it is the chip's own supply current. That is the hypothesis Phase 5 has to confirm or break.

Input voltage matters mostly at light load ([10, 12 and 15 V compared](images/sim-buck-vs-vin.png)).

### Measured

_Phase 5. This section will show measured curves next to the model above, and where they disagree._

## Safety

- **Current limit on the bench supply, always.** Set it just above the expected input current (0.5 A is plenty here).
- **The MOSFET and the LM317 get hot.** The load MOSFET burns (Vout − I·Rs)·I, up to ~3 W here, so it needs a heatsink. The LM317 burns (Vin − Vout)·I: without a heatsink keep it under ~0.2 A at 12 V (`src/design.py` shows the numbers).
- **Firmware limits:** about every 40 ms while the load is on, also while a step settles and while `set` holds a current, the firmware checks both meters. It switches the load off when the load current exceeds 0.76 A, the input current exceeds 0.80 A, the MOSFET power exceeds 3 W, the output collapses below 90 % of its starting value, or a meter stops answering. A load held with `set` goes off by itself after 2 minutes without a command.
- **This is not a protection device.** The limits were tested on the laptop with a simulated bench, never on hardware. The current limit of the bench supply is the first line of defence.
- **Low voltage only.** Nothing here connects to mains.

## Limitations (known before the first measurement)

- **0.82 A ceiling.** INA226 breakout boards usually carry a 0.1 Ω shunt, so 81.92 mV / 0.1 Ω = 0.82 A full scale. Fine for these regulators; a lower-value shunt would raise it at the cost of resolution.
- **Steady state only.** The bench measures DC efficiency. Output ripple and transient response need an oscilloscope, which this bench does not replace.
- **Light load is noisy.** Below ~10 mA, efficiency is a ratio of two tiny numbers; the analysis skips those points instead of plotting noise.
- **Uncalibrated meters are ±1.3 points** at 82 % (k = 2). Cheap modules use 1 % shunts. Calibrating them against the multimeter (Phase 4) brings that to about ±0.4 points, but at 10 mA it stays at ±0.8, because meter offsets do not shrink with the load; the error budget is in [HOW-IT-WORKS](docs/HOW-IT-WORKS.md#4-measuring-power).

## Related

[bearing-pulse](https://github.com/aemresrbyk/bearing-pulse): vibration fault detection with an ESP32 sensor node. Same build-log style; the same ESP32 DevKit serves both benches.

## Author

**Ali Emre Sarıbıyık**: final-year Electrical & Electronics Engineering student. Power electronics, embedded systems, applied ML.

## License

Code: [MIT](LICENSE) · Docs and images: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
