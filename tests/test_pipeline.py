"""Design numbers, loss models and the sim -> CSV -> analysis chain, without hardware.

    python tests/test_pipeline.py    # prints "ok"
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "sim"))

import analyze  # noqa: E402
import design  # noqa: E402
import models  # noqa: E402
import sweep_sim  # noqa: E402


def main():
    design._selfcheck()

    # physics sanity: a linear regulator can never beat Vout/Vin, a buck should
    for vin in (10, 12, 15):
        for i in (0.05, 0.1, 0.2):
            assert models.lm317_efficiency(vin, 5, i) < 5 / vin
            assert models.buck_efficiency(vin, 5, i) > 5 / vin
    # buck losses grow with current; efficiency at light load is worse than at mid load
    assert models.buck_efficiency(12, 5, 0.02) < models.buck_efficiency(12, 5, 0.2)

    # the LM317 draws Vref/R1 + Iadj for itself, once: 3.838 mA
    assert abs(float(models.lm317_input_current(12, 5, 0.0)) - 3.8379e-3) < 1e-6
    # energy balance: what goes in is what comes out plus the listed losses, also without load
    for i in (0.0, 0.01, 0.2, 0.45):
        loss = sum(models.buck_losses(12, 5, i).values())
        assert abs(12 * models.buck_input_current(12, 5, i) - 5 * i - loss) < 1e-12
    # copper loss joins without a step where the inductor current becomes continuous
    ripple = 6 * (5.4 / 11.4) / (100e-6 * 50e3)
    a, b = (float(models.buck_losses(12, 5, ripple / 2 + e)["copper"]) for e in (-1e-9, 1e-9))
    assert abs(a - b) < 1e-8

    # error budget: calibration helps at full load, offsets rule at light load
    m = design.ina226()
    assert 0.013 < m.eff_error_uncalibrated < 0.015 and 0.002 < m.eff_error_calibrated < 0.004
    assert m.eff_error_calibrated_10ma > 2 * m.eff_error_calibrated

    # simulated sweep respects the bench limits and survives a round trip through CSV
    rows = sweep_sim.sweep("mc34063", 12.0, i_max=0.45)
    assert len(rows) == 25 and all(r["flags"] == 0 for r in rows)
    with tempfile.TemporaryDirectory() as d:
        sweep_sim.write(rows, Path(d) / "mc34063_12V.csv")
        runs = analyze.load(Path(d))
        assert len(runs) == 1 and runs[0]["dut"] == "mc34063" and runs[0]["vin"] == 12.0
        assert 0.75 < runs[0]["eff"][-1] < 0.90

    # a sweep past the limit must stop with a flag
    rows = sweep_sim.sweep("mc34063", 12.0, i_max=0.9)
    assert rows[-1]["flags"] != 0 and len(rows) < 25

    subprocess.run([sys.executable, str(ROOT / "src" / "design.py")], check=True, capture_output=True)
    print("ok")


if __name__ == "__main__":
    main()
