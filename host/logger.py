"""Run a sweep on the bench and save the CSV.

    python host/logger.py --port /dev/cu.usbserial-0001 --dut mc34063 --vin 12 --imax 450 --steps 25

Before running: set the bench supply to --vin with its current limit ON (docs/04, step 13).
The file goes to data/raw/<dut>_<vin>V_<timestamp>.csv, the name src/analyze.py expects.
Lines starting with '#' are firmware messages: printed, not saved.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import serial  # pyserial

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--dut", required=True, help="lm317 | mc34063 | lm2596 ...")
    ap.add_argument("--vin", type=float, required=True, help="bench supply setting, for the file name")
    ap.add_argument("--imax", type=int, required=True, help="mA")
    ap.add_argument("--steps", type=int, default=25)
    a = ap.parse_args()

    out = ROOT / "data" / "raw" / f"{a.dut}_{a.vin:g}V_{datetime.now():%Y%m%d-%H%M%S}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)

    with serial.Serial(a.port, 115200, timeout=5) as port:
        time.sleep(2)                       # ESP32 resets when the port opens
        port.reset_input_buffer()
        port.write(f"sweep {a.dut} {a.imax} {a.steps}\n".encode())
        lines, deadline = [], time.time() + a.steps * 3 + 10
        try:
            while time.time() < deadline:
                line = port.readline().decode(errors="replace").strip()
                if not line:
                    continue
                if line.startswith("#"):
                    print(line)
                    if "DONE" in line or "STOP" in line or "ERROR" in line:
                        break
                    continue
                lines.append(line)
                print(line)
        except KeyboardInterrupt:
            port.write(b"stop\n")
            print("stopped, load off")
        else:
            port.write(b"stop\n")           # belt and braces: always leave the load off

    if len(lines) < 2:
        sys.exit("no data received")
    out.write_text("\n".join(lines) + "\n")
    print(f"saved {len(lines) - 1} points -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
