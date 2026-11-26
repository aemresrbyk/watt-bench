"""Simulated sweeps: what the bench would print, generated from the loss models.

Stands in for the hardware until it arrives (same idea as bearing-pulse's node simulator).
Output is the exact CSV the firmware prints, quantised to the INA226 LSBs, with a little noise.
Every file is written under data/sim/ and the plots made from it are titled SIMULATED, so a
model curve can never be mistaken for a measurement.

    python sim/sweep_sim.py                  # LM317 and MC34063 at 10, 12, 15 V
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import bench   # noqa: E402
import models  # noqa: E402
from design import electronic_load, ina226  # noqa: E402

LOAD = electronic_load()
METER = ina226()
RNG = np.random.default_rng(0)


def quantise_current(i):
    raw = round(i * METER.r_shunt_module / bench.INA_SHUNT_LSB + RNG.normal(0, 2))
    return bench.shunt_current(raw, METER.r_shunt_module)


def quantise_voltage(v):
    raw = round(v / bench.INA_BUS_LSB + RNG.normal(0, 1))
    return bench.bus_voltage(raw)


def sweep(dut: str, vin: float, i_max: float, steps: int = 25, vout=5.0):
    lim = bench.Limits()
    rows, vout_ref, t = [], 0.0, 0
    for k, i_t in enumerate(np.linspace(0, i_max, steps)):
        iout = float(i_t)
        if dut == "lm317":
            iin = float(models.lm317_input_current(vin, vout, iout))
            v_o = vout - 0.02 * iout            # small load regulation + wiring drop
        else:
            iin = float(models.buck_input_current(vin, vout, iout)) if iout > 0 else models.MC_IQ
            v_o = vout - 0.05 * iout
        p = bench.make_point(quantise_voltage(vin - 0.05 * iin), quantise_current(iin),
                             quantise_voltage(v_o), quantise_current(iout), LOAD.r_shunt)
        if k == 0:
            vout_ref = p["vout_v"]
        flags = bench.check(p, lim, vout_ref)
        rows.append({"t_ms": t, "dut": dut, "step": k, "i_target_a": iout, **p, "flags": flags})
        t += 1000
        if flags:
            break
    return rows


def write(rows, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=bench.CSV_HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


if __name__ == "__main__":
    out = ROOT / "data" / "sim"
    for vin in (10.0, 12.0, 15.0):
        write(sweep("lm317", vin, i_max=0.20), out / f"lm317_{vin:.0f}V.csv")
        write(sweep("mc34063", vin, i_max=0.45), out / f"mc34063_{vin:.0f}V.csv")
    print(f"wrote {len(list(out.glob('*.csv')))} files to {out.relative_to(ROOT)}/")
