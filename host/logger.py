"""Run a sweep on the bench and save the CSV.

    python host/logger.py --port /dev/cu.usbserial-0001 --dut mc34063 --vin 12 --imax 450 --steps 25

Before running: set the bench supply to --vin with its current limit ON (docs/04, step 13).
Two files go to data/raw/: <dut>_<vin>V_<timestamp>.csv, the name src/analyze.py expects, and a .json
beside it with the settings, the firmware's messages and how the sweep ended. Every line is written as
it arrives, so a pulled cable costs one point, not the sweep.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUIET = 5.0          # s without a line: the bench is gone. A step takes about 1.3 s
ENDS = {"# DONE": "done", "# STOP": "stopped by the firmware", "# ERROR": "firmware error", "# refused": "refused"}


def read_line(port) -> str:
    return port.readline().decode(errors="replace").strip()


def load_off(port, wait=3.0, clock=time.monotonic) -> bool:
    """Send `stop` until the firmware confirms it. False: nobody knows whether the load is off."""
    end = clock() + wait
    try:
        while clock() < end:
            port.write(b"stop\n")
            for _ in range(20):
                line = read_line(port)
                if line.startswith("#") and "load off" in line:
                    return True
                if not line:
                    break
    except OSError:          # serial.SerialException is one
        pass
    return False


def record(port, out: Path, dut: str, vin: float, imax: int, steps: int, clock=time.monotonic) -> dict:
    """One sweep. Returns what is also written to the .json file."""
    note = {"dut": dut, "vin_set": vin, "imax_ma": imax, "steps": steps,
            "started": datetime.now().astimezone().isoformat(timespec="seconds"),
            "messages": [], "points": 0, "end": "no answer", "load_off_confirmed": False}
    header = False
    try:
        with out.open("w") as f:
            port.write(b"id\n")
            port.write(f"sweep {dut} {imax} {steps}\n".encode())
            last = clock()
            while clock() - last < QUIET:
                line = read_line(port)
                if not line:
                    continue
                last = clock()
                print(line)
                if line.startswith("#"):
                    note["messages"].append(line)
                    end = next((v for k, v in ENDS.items() if line.startswith(k)), None)
                    if end:
                        note["end"] = end
                        break
                    continue
                f.write(line + "\n")
                f.flush()
                note["points"] += header
                header = True
            else:
                note["end"] = "no more data" if header else "no answer"
    except KeyboardInterrupt:
        note["end"] = "interrupted by the user"
    except OSError as e:
        note["end"] = f"connection lost: {e}"
    note["load_off_confirmed"] = load_off(port, clock=clock)
    out.with_suffix(".json").write_text(json.dumps(note, indent=1) + "\n")
    return note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--dut", required=True, help="lm317 | mc34063 | lm2596 ...")
    ap.add_argument("--vin", type=float, required=True, help="bench supply setting, for the file name")
    ap.add_argument("--imax", type=int, required=True, help="mA")
    ap.add_argument("--steps", type=int, default=25)
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9]{1,15}", a.dut):
        ap.error("--dut: 1 to 15 small letters and digits, as in lm317")

    import serial  # pyserial; only needed with hardware

    out = ROOT / "data" / "raw" / f"{a.dut}_{a.vin:g}V_{datetime.now():%Y%m%d-%H%M%S}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with serial.Serial(a.port, 115200, timeout=1) as port:
        time.sleep(2)                       # ESP32 resets when the port opens
        port.reset_input_buffer()
        note = record(port, out, a.dut, a.vin, a.imax, a.steps)

    if note["points"]:
        print(f"saved {note['points']} points -> {out.relative_to(ROOT)} ({note['end']})")
    else:
        out.unlink()
        out.with_suffix(".json").unlink()
        print(f"no data: {note['end']}")
    if not note["load_off_confirmed"]:
        sys.exit("WARNING: the firmware did not confirm that the load is off. Switch the bench supply off.")
    sys.exit(0 if note["end"] == "done" else 1)


if __name__ == "__main__":
    main()
