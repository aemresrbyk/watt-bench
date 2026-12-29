"""The real sketch (watt_bench.ino) on the laptop, against a simulated bench: does the load go off in time?

This checks the logic, not the electronics: timing of a real I2C bus, the PWM filter and the MOSFET are
only modelled. It does not replace the bench check in docs/04.

    python tests/test_firmware.py    # prints "ok" (needs a C++ compiler)
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAKE = ROOT / "tests" / "fake_arduino"
CORE = ROOT / "firmware" / "lib" / "wb_core"
REACT_MS = 100       # two safety checks and a bit


def build() -> Path:
    d = Path(tempfile.mkdtemp())
    flags = ["-O1", "-Wall", "-Wextra", "-Werror", f"-I{FAKE}", f"-I{CORE}"]
    subprocess.run(["cc", "-std=c99", *flags, "-c", str(CORE / "wb_core.c"), "-o", str(d / "core.o")], check=True)
    subprocess.run(["c++", "-std=c++11", *flags, str(FAKE / "bench.cpp"), str(d / "core.o"), "-o", str(d / "bench")], check=True)
    return d / "bench"


def main():
    exe = build()

    def run(ms, *events):
        args = [str(x) for e in events for x in e]
        out = subprocess.run([str(exe), str(ms), *args], check=True, capture_output=True, text=True, timeout=30).stdout
        duty = [(int(t), int(d)) for t, d in re.findall(r"@(\d+) duty=(\d+)", out)]
        return out, [t for t, d in duty if d == 0 and t < ms], duty[-1][1]

    def points(out):
        return [r.split(",") for r in out.splitlines() if re.match(r"\d+,", r)]

    # a normal sweep: every point, then off
    out, _, last = run(20000, (100, "sweep mc34063 450 10"))
    rows = points(out)
    assert len(rows) == 10 and "# DONE, load off" in out and last == 0
    assert all(abs(float(r[7]) - float(r[3])) < 0.002 for r in rows), "the load follows its target"
    assert abs(float(rows[-1][4]) - 12) < 0.01 and abs(float(rows[-1][6]) - 4.9775) < 0.01, "bytes in the right order"

    # faults in the middle of the settling time of a step, where version 0.1 did not look
    for event, text in (("!over", "flags 0x3"), ("!collapse", "flags 0x4"), ("!dead", "read failed"), ("stop", "by user")):
        out, off, last = run(20000, (100, "sweep mc34063 450 10"), (6000, event))
        assert text in out and last == 0, (event, out)
        assert 6000 <= off[-1] <= 6000 + REACT_MS, (event, off)

    out, off, last = run(20000, (50, "!swapped"), (100, "sweep mc34063 450 10"), (6000, "!over"))
    assert "flags 0x1," in out and last == 0 and off[-1] <= 6000 + REACT_MS

    # a held load is watched too, and does not stay on when nobody asks any more
    for event, text in (("!over", "flags 0x3"), ("!collapse", "flags 0x4"), ("!dead", "read failed")):
        out, off, last = run(20000, (100, "set 300"), (6000, event))
        assert text in out and last == 0 and off[-1] <= 6000 + REACT_MS, (event, out)
    out, off, last = run(200000, (100, "set 300"), (60000, "read"))
    assert "no command for too long" in out and last == 0 and 180000 <= off[-1] <= 181000, off
    assert abs(float(points(out)[0][7]) - 0.3) < 0.002

    # refused or blind: the load must not go on at all
    for cmd in ("set 800", "set -5", "sweep x 900 10", "sweep x -100 10", "sweep x 100 1"):
        out, _, last = run(3000, (100, cmd))
        assert "refused" in out and "duty=" not in out.replace("duty=0 end", ""), (cmd, out)
    out, _, _ = run(3000, (50, "!dead"), (100, "set 300"))
    assert "read failed" in out and "duty=" not in out.replace("duty=0 end", "")
    out, _, last = run(20000, (50, "!noout"), (100, "sweep mc34063 450 10"))
    assert "no output voltage" in out and len(points(out)) == 1 and last == 0
    print("ok")


if __name__ == "__main__":
    main()
