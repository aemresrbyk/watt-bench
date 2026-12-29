"""host/logger.py against a fake serial port: complete, stopped, unplugged and silent benches.

    python tests/test_logger.py      # prints "ok"
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "host"))
import logger  # noqa: E402

HEADER = "t_ms,dut,step,i_target_a,vin_v,iin_a,vout_v,iout_a,pin_w,pout_w,eff,pfet_w,flags"
ROWS = [f"{1000 * k},mc34063,{k},0.1,12,0.05,5,0.1,0.6,0.5,0.83,0.4,0" for k in range(3)]


class Bench:
    """Answers with `lines`. An exception in the list is raised when its turn comes."""

    def __init__(self, lines, answers_stop=True):
        self.lines, self.answers_stop, self.sent, self.t = list(lines), answers_stop, [], 0.0

    def write(self, data):
        self.sent.append(data.decode().strip())
        if data == b"stop\n" and self.answers_stop:
            self.lines = ["# load off"]

    def readline(self):
        if not self.lines:
            self.t += 1.0                     # the timeout of the real port
            return b""
        x = self.lines.pop(0)
        if isinstance(x, BaseException):
            raise x
        return (x + "\n").encode()


def record(bench):
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        out = Path(d) / "mc34063_12V.csv"
        note = logger.record(bench, out, "mc34063", 12.0, 450, 3, clock=lambda: bench.t)
        assert json.loads(out.with_suffix(".json").read_text()) == note
        return note, out.read_text().splitlines()


def main():
    note, lines = record(b := Bench(["# watt-bench fw 0.2", HEADER, *ROWS, "# DONE, load off"]))
    assert note["end"] == "done" and note["points"] == 3 and lines == [HEADER, *ROWS] and note["load_off_confirmed"]
    assert b.sent == ["id", "sweep mc34063 450 3", "stop"] and note["messages"][0] == "# watt-bench fw 0.2"

    note, lines = record(Bench([HEADER, ROWS[0], "# STOP: safety flags 0x4, load off"]))
    assert note["end"] == "stopped by the firmware" and note["points"] == 1

    # a pulled cable keeps the points that had arrived, and says that the load may still be on
    note, lines = record(Bench([HEADER, ROWS[0], ROWS[1], OSError("unplugged"), OSError("unplugged")], answers_stop=False))
    assert note["end"] == "connection lost: unplugged" and lines == [HEADER, *ROWS[:2]] and not note["load_off_confirmed"]

    note, _ = record(Bench([HEADER, ROWS[0], KeyboardInterrupt()]))
    assert note["end"] == "interrupted by the user" and note["load_off_confirmed"]

    note, _ = record(Bench([], answers_stop=False))
    assert note["end"] == "no answer" and note["points"] == 0 and not note["load_off_confirmed"]

    note, _ = record(Bench(["# refused: check imax / steps"]))
    assert note["end"] == "refused"
    print("ok")


if __name__ == "__main__":
    main()
