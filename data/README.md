# Data

| Folder | What |
|--------|------|
| `sim/` | **Simulated** sweeps from `sim/sweep_sim.py` (loss models + INA226 quantisation). Never results. |
| `raw/` | **Measured** sweeps saved by `host/logger.py`. |

Each measured sweep has a `.json` with the same name: settings, firmware messages, calibration constants, and how
it ended. `analyze.py` names sweeps that did not end with "done".

File names: `<dut>_<vin>V[_<timestamp>].csv`, e.g. `mc34063_12V_20261201-1530.csv`.

Columns (identical for both, the firmware's CSV):

| Column | Unit | Meaning |
|--------|------|---------|
| `t_ms` | ms | time since the sweep started |
| `dut` | | device under test |
| `step` | | step index |
| `i_target_a` | A | requested load current (open loop) |
| `vin_v`, `iin_a` | V, A | INA226 #1, supply side |
| `vout_v`, `iout_a` | V, A | INA226 #2, load side |
| `pin_w`, `pout_w` | W | Vin·Iin, Vout·Iout |
| `eff` | | pout / pin |
| `pfet_w` | W | power in the load MOSFET |
| `flags` | | 0 = ok; 1 over current, 2 MOSFET power, 4 DUT collapse, 8 input current |
