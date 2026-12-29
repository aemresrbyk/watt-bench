"""Python reference for firmware/lib/wb_core (same math, same names).

The firmware prints one CSV line per sweep step in CSV_HEADER order. The simulator writes the same
format, so host/logger.py and src/analyze.py never need to know whether data came from hardware.
"""
from __future__ import annotations

from dataclasses import dataclass

INA_SHUNT_LSB = 2.5e-6
INA_BUS_LSB = 1.25e-3

OK, OVER_CURRENT, FET_POWER, DUT_COLLAPSE, INPUT_CURRENT = 0, 1, 2, 4, 8
FLAG_NAMES = {OVER_CURRENT: "over_current", FET_POWER: "fet_power",
              DUT_COLLAPSE: "dut_collapse", INPUT_CURRENT: "input_current"}

CSV_HEADER = ["t_ms", "dut", "step", "i_target_a", "vin_v", "iin_a", "vout_v", "iout_a",
              "pin_w", "pout_w", "eff", "pfet_w", "flags"]


@dataclass
class Limits:
    i_max: float = 0.76       # A: below the INA226 module's 0.82 A full scale
    iin_max: float = 0.80     # A
    pfet_max: float = 3.0     # W: MOSFET on a small heatsink stays below ~75 °C rise
    collapse: float = 0.90    # stop when Vout drops below 90 % of its first-step value


def shunt_current(raw: int, r_shunt: float) -> float:
    return raw * INA_SHUNT_LSB / r_shunt


def bus_voltage(raw: int) -> float:
    return raw * INA_BUS_LSB


def duty_for_current(i_target: float, r_load: float, vset_max: float, bits: int) -> int:
    top = (1 << bits) - 1
    frac = i_target * r_load / vset_max
    if frac <= 0:
        return 0
    if frac >= 1:
        return top
    return int(frac * top + 0.5)


def make_point(vin, iin, vout, iout, r_load):
    pin, pout = vin * iin, vout * iout
    pfet = max(0.0, (vout - iout * r_load) * iout)
    return {"vin_v": vin, "iin_a": iin, "vout_v": vout, "iout_a": iout, "pin_w": pin,
            "pout_w": pout, "eff": pout / pin if pin > 1e-6 else 0.0, "pfet_w": pfet}


def check(p: dict, lim: Limits, vout_ref: float) -> int:
    f = OK
    if abs(p["iout_a"]) > lim.i_max:
        f |= OVER_CURRENT
    if abs(p["iin_a"]) > lim.iin_max:
        f |= INPUT_CURRENT
    if p["pfet_w"] > lim.pfet_max:
        f |= FET_POWER
    if vout_ref > 0 and p["vout_v"] < lim.collapse * vout_ref:
        f |= DUT_COLLAPSE
    return f
