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
