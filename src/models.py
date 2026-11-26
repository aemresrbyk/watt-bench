"""Loss models for the two regulators: what we EXPECT to measure.

These are first-order textbook models with typical datasheet values. They are used for two things:
1. the simulator (sim/sweep_sim.py), so the logger and analysis can be tested before the hardware
   arrives, and
2. as the dashed "model" lines on the result plots, so a measurement can be compared to a prediction.

Measured data always wins; when it disagrees with the model, the disagreement is the interesting part.
"""
from __future__ import annotations

import numpy as np

from design import LM317_IADJ, MC_IQ, MC_VSAT, VF_SCHOTTKY, VREF


def lm317_input_current(vin, vout, iout, r1=330.0):
    """Everything that flows out of a linear regulator came in through its input.

    Input current = load current + divider current (Vout across R1+R2) + adjust-pin current.
    The divider current is a real loss: it is drawn from the supply but never reaches the load.
    """
    r2 = (vout - VREF) / (VREF / r1 + LM317_IADJ)
    i_div = vout / (r1 + r2)
    return np.asarray(iout) + i_div + LM317_IADJ


def lm317_efficiency(vin, vout, iout, r1=330.0):
    iout = np.asarray(iout, dtype=float)
    return vout * iout / (vin * lm317_input_current(vin, vout, iout, r1))


def buck_losses(vin, vout, iout, f_sw=50e3, r_dcr=0.15, rsc=0.33, t_sw=0.5e-6):
    """MC34063 step-down losses, split by where the watts go (all in W).

    - switch:  the internal Darlington drops ~Vsat while it conducts (duty D)
    - diode:   the Schottky drops Vf while the inductor current freewheels (1 - D)
    - copper:  I^2 R in the inductor winding (always) and the current-sense resistor (only during D)
    - switching: overlap of voltage and current at each edge, 0.5 * Vin * I * t_sw * f
    - quiescent: the chip's own supply current
    """
    iout = np.asarray(iout, dtype=float)
    d = (vout + VF_SCHOTTKY) / (vin - MC_VSAT + VF_SCHOTTKY)
    return {
        "switch": iout * MC_VSAT * d,
        "diode": iout * VF_SCHOTTKY * (1 - d),
        "copper": iout ** 2 * (r_dcr + rsc * d),
        "switching": 0.5 * vin * iout * t_sw * f_sw,
        "quiescent": np.full_like(iout, vin * MC_IQ),
    }


def buck_efficiency(vin, vout, iout, **kw):
    iout = np.asarray(iout, dtype=float)
    p_out = vout * iout
    p_loss = sum(buck_losses(vin, vout, iout, **kw).values())
    return p_out / (p_out + p_loss)


def buck_input_current(vin, vout, iout, **kw):
    iout = np.asarray(iout, dtype=float)
    return vout * iout / buck_efficiency(vin, vout, iout, **kw) / vin


if __name__ == "__main__":
    for i in (0.05, 0.2, 0.4):
        print(f"I={i:.2f} A  LM317 eff={lm317_efficiency(12, 5, i):.3f}  "
              f"buck eff={buck_efficiency(12, 5, i):.3f}")
    assert lm317_efficiency(12, 5, 0.2) < 5 / 12            # never above the ceiling
    assert buck_efficiency(12, 5, 0.4) > 0.75
    print("ok")
