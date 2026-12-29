# Technical audit, 29 December 2026

**Purpose and users.** A student-built bench that measures regulator efficiency; readers are engineers who judge the method, and the author
who will build it. No hardware exists yet, so every curve is simulated and marked so.

**Strengths.** Every component value comes from one file with its formula. Firmware maths is plain C, compared with Python. Simulated and measured
data are kept apart. The documents say what is not known.

**Compared with others.** Commercial loads and analyzers (for example Keysight, Rohde & Schwarz, ITECH) win on range and accuracy, and open INA226
loggers are common. What this project has and those loggers usually lack: a loss model to compare with, an error budget, and safety logic that can be tested without hardware.

## Found and fixed

| Severity | Finding | Fix |
|---|---|---|
| High | `set <mA>` held the load with no check at all and no time limit | Checked every 40 ms; off after 2 min without a command |
| High | A sweep looked at its limits once per step, after about 1.3 s; `stop` waited just as long | Both meters checked every 40 ms while settling and measuring; off within 0.1 s in the test |
| High | A meter with swapped wires reads negative current, which passed the over-current check | Limits use the magnitude, in C and Python |
| Medium | Both bytes of an INA226 register were read in one expression; C++ does not fix the order | Two statements |
| Medium | The logger kept all lines in memory: a pulled cable lost the sweep. It reported "load off" without knowing | Written line by line; waits for the confirmation, else warns |
| Medium | The error budget added limits as if they were standard deviations and ignored offsets | GUM method, k = 2, offsets included, drawn as error bars |
| Low | LM317 supply current counted part of the adjust-pin current twice (37 µA) | One formula, tested |
| Low | Simulated input current ignored the output droop it reported | Same operating point |
| Low | Copper loss used the mean current, not the RMS current | Ripple included, also where the inductor runs empty |
| Low | No CI | Four laptop tests and the ESP32 build |

The changes move the simulated efficiency by less than one point. The statement "chip supply is the largest loss below about 100 mA" stands.

## Open

- Everything on real hardware: step 10 to 13 of Phase 4. The firmware tests model the bench; they prove logic, not wiring.
- The limits rest on the same two meters that measure. A fuse or a thermal switch on the heatsink would be independent of them.
- MC34063 parameters are typical datasheet values. Measure Vsat, Vf and the inductor resistance before explaining a gap.
- No LM2596 model, although the logger accepts the name; its points are joined without a model line.
