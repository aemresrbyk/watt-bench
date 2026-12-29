"""The firmware's C core (firmware/lib/wb_core) must agree with the Python reference (src/bench.py).

Compiles wb_core.c on the laptop with `cc`, loads it with ctypes and compares both on the same
inputs, including the edge cases (negative shunt readings, duty clamping, every safety flag).

    python tests/test_core.py        # prints "ok"
"""
from __future__ import annotations

import ctypes as C
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import bench  # noqa: E402

CORE = ROOT / "firmware" / "lib" / "wb_core"


class Point(C.Structure):
    _fields_ = [(n, C.c_float) for n in ("vin", "iin", "vout", "iout", "pin", "pout", "eff", "pfet")]


class Lim(C.Structure):
    _fields_ = [(n, C.c_float) for n in ("i_max", "iin_max", "pfet_max", "collapse")]


def build():
    out = Path(tempfile.mkdtemp()) / "libwb.so"
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2", "-shared",
                    "-fPIC", str(CORE / "wb_core.c"), "-o", str(out)], check=True)
    lib = C.CDLL(str(out))
    lib.wb_shunt_current.argtypes, lib.wb_shunt_current.restype = [C.c_int16, C.c_float], C.c_float
    lib.wb_bus_voltage.argtypes, lib.wb_bus_voltage.restype = [C.c_uint16], C.c_float
    lib.wb_duty_for_current.argtypes = [C.c_float, C.c_float, C.c_float, C.c_int]
    lib.wb_duty_for_current.restype = C.c_uint32
    lib.wb_make_point.argtypes = [C.c_float] * 5
    lib.wb_make_point.restype = Point
    lib.wb_check.argtypes, lib.wb_check.restype = [C.POINTER(Point), C.POINTER(Lim), C.c_float], C.c_uint
    return lib


def close(a, b, rel=1e-5, abs_=1e-6):
    return abs(a - b) <= max(abs_, rel * abs(b))


def main():
    lib = build()
    rng = np.random.default_rng(1)

    for raw in (-32768, -40, 0, 1, 12345, 32767):
        assert close(lib.wb_shunt_current(raw, 0.1), bench.shunt_current(raw, 0.1))
    for raw in (0, 1, 4000, 65535):
        assert close(lib.wb_bus_voltage(raw), bench.bus_voltage(raw))

    for i in (-0.1, 0.0, 0.0001, 0.3, 0.767, 0.8, 5.0):
        c, p = lib.wb_duty_for_current(i, 1.0, 0.767, 12), bench.duty_for_current(i, 1.0, 0.767, 12)
        assert abs(c - p) <= 1, (i, c, p)          # float vs double rounding may differ by one count

    lim_py = bench.Limits()
    lim_c = Lim(lim_py.i_max, lim_py.iin_max, lim_py.pfet_max, lim_py.collapse)
    for _ in range(2000):
        vin, iin = rng.uniform(0, 16), rng.uniform(-0.9, 0.9)
        vout, iout = rng.uniform(0, 6), rng.uniform(-0.9, 0.9)
        ref = rng.choice([0.0, 5.0])
        pc = lib.wb_make_point(vin, iin, vout, iout, 1.0)
        pp = bench.make_point(vin, iin, vout, iout, 1.0)
        for k_c, k_p in (("pin", "pin_w"), ("pout", "pout_w"), ("eff", "eff"), ("pfet", "pfet_w")):
            assert close(getattr(pc, k_c), pp[k_p], rel=1e-4, abs_=1e-5), (k_c, getattr(pc, k_c), pp[k_p])
        assert lib.wb_check(C.byref(pc), C.byref(lim_c), ref) == bench.check(pp, lim_py, ref)

    # every flag can fire, and a healthy point raises none
    healthy = bench.make_point(12, 0.2, 5, 0.4, 1.0)
    assert bench.check(healthy, lim_py, 5.0) == bench.OK
    assert bench.check(bench.make_point(12, 0.2, 5, 0.8, 1.0), lim_py, 5.0) & bench.OVER_CURRENT
    assert bench.check(bench.make_point(12, 0.9, 5, 0.4, 1.0), lim_py, 5.0) & bench.INPUT_CURRENT
    assert bench.check(bench.make_point(12, 0.5, 5.5, 0.75, 1.0), lim_py, 5.5) & bench.FET_POWER
    assert bench.check(bench.make_point(12, 0.2, 4.0, 0.4, 1.0), lim_py, 5.0) & bench.DUT_COLLAPSE
    # swapped meter wires read negative; the limits still work
    assert bench.check(bench.make_point(12, 0.2, 5, -0.8, 1.0), lim_py, 5.0) & bench.OVER_CURRENT
    assert bench.check(bench.make_point(12, -0.9, 5, 0.4, 1.0), lim_py, 5.0) & bench.INPUT_CURRENT
    print("ok")


if __name__ == "__main__":
    main()
