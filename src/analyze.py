"""Turn sweep CSVs into the result plots and a summary table.

    python src/analyze.py data/sim    # simulated data -> images/sim-*.png (marked SIMULATED)
    python src/analyze.py data/raw    # measured data  -> images/meas-*.png
    python src/analyze.py data/raw --calibrated    # shunts were compared with a multimeter (docs/04)

Error bars are the expanded uncertainty (k = 2) of design.eff_uncertainty.

File names must look like <dut>_<vin>V*.csv (host/logger.py names them this way).
Points below MIN_IOUT are skipped: at almost no load the efficiency is a ratio of two tiny,
noisy numbers and means nothing.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import NullLocator  # noqa: E402

import models  # noqa: E402
from design import SHUNT_TOL, SHUNT_TOL_CAL, eff_uncertainty  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MIN_IOUT = 0.01   # A

# Datasheet look: white page, closed frame, ticks inside, curves labelled where they run.
INK, GRID = "#1a1a1a", "#d9d9d9"
BLUE, RED, GREEN = "#1f5fae", "#c2410c", "#15803d"
VIN_SHADE = {10: "#7aa7dc", 12: "#1f5fae", 15: "#0f2f5c"}
DUT_STYLE = {"lm317": ("LM317", RED, "s"), "mc34063": ("MC34063", BLUE, "o"),
             "lm2596": ("LM2596", GREEN, "^")}
MODEL = {"lm317": models.lm317_efficiency, "mc34063": models.buck_efficiency}   # no LM2596 model yet
I_TICKS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5]
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
    "font.size": 9, "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": INK,
    "axes.linewidth": 0.8, "xtick.color": INK, "ytick.color": INK, "xtick.direction": "in",
    "ytick.direction": "in", "xtick.top": True, "ytick.right": True, "axes.grid": True,
    "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.5, "lines.linewidth": 1.4,
})


def load(folder: Path, shunt_tol=SHUNT_TOL):
    runs = []
    for path in sorted(folder.glob("*.csv")):
        m = re.match(r"([a-z0-9]+)_(\d+(?:\.\d+)?)V", path.stem)
        if not m:
            continue
        with path.open() as f:
            rows = [r for r in csv.DictReader(f)]
        cols = {k: np.array([float(r[k]) for r in rows]) for k in
                ("vin_v", "iin_a", "iout_a", "eff", "pin_w", "pout_w", "vout_v", "flags")}
        keep = (cols["iout_a"] >= MIN_IOUT) & (cols["iin_a"] > 0) & (cols["flags"] == 0)
        if not keep.any():
            print(f"skipped, no usable point: {path.name}")
            continue
        note = path.with_suffix(".json")
        if note.exists() and (end := json.loads(note.read_text()).get("end")) != "done":
            print(f"incomplete sweep ({end}): {path.name}")
        runs.append({"dut": m.group(1), "vin": float(m.group(2)),
                     **(kept := {k: v[keep] for k, v in cols.items()}), "path": path,
                     "u": eff_uncertainty(kept["vin_v"], kept["iin_a"], kept["vout_v"], kept["iout_a"], shunt_tol)})
    return runs


def _figure(note):
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.96, bottom=0.19)
    fig.text(0.1, 0.035, note, fontsize=8)
    return fig, ax


def _current_axis(ax):
    """Log axis: the light-load region, where the curves differ, gets as much room as full load."""
    ax.set_xscale("log")
    ax.set_xlim(0.01, 0.6)
    ax.set_xticks(I_TICKS, [f"{1000 * i:.0f}" for i in I_TICKS])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("Output current (mA)")


def _save(fig, out):
    fig.savefig(out, dpi=200)
    plt.close(fig)


def _draw_run(ax, r, color, marker):
    """Points are data; the line is the loss model (or just joins the points if there is no model)."""
    dots = {"marker": marker, "ms": 4.5, "mfc": "white", "mec": color, "mew": 1.1, "color": color}
    if r["dut"] in MODEL:
        i = np.geomspace(MIN_IOUT, r["iout_a"].max(), 200)
        ax.plot(i, MODEL[r["dut"]](r["vin"], 5.0, i) * 100, color=color)
        ax.errorbar(r["iout_a"], r["eff"] * 100, r["u"] * 100, ls="none", elinewidth=0.8, **dots)
    else:
        ax.plot(r["iout_a"], r["eff"] * 100, **dots)


def _source(simulated):
    return ("SIMULATED, not measured. Points: simulated sweep, bars: ±U (k = 2). Lines: loss model."
            if simulated else "Points: measured, bars: ±U (k = 2). Lines: loss model.")


def plot_compare(runs, vin, out, simulated):
    fig, ax = _figure(f"Vin = {vin:g} V, Vout = 5 V.  {_source(simulated)}")
    ceiling = 5.0 / vin * 100
    ax.axhline(ceiling, color=INK, lw=0.9, ls=(0, (5, 3)))
    ax.text(0.57, ceiling + 1.5, f"Vout/Vin = {ceiling:.0f} %", ha="right", va="bottom")
    labelled = set()
    for r in (r for r in runs if r["vin"] == vin):
        name, color, marker = DUT_STYLE.get(r["dut"], (r["dut"], INK, "D"))
        _draw_run(ax, r, color, marker)
        if r["dut"] not in labelled and len(r["iout_a"]):     # name the curve once, under its 0.1 A point
            y = np.interp(0.1, r["iout_a"], r["eff"]) * 100
            ax.text(0.1, y - 4, name, color=color, weight="bold", ha="center", va="top")
            labelled.add(r["dut"])
    _current_axis(ax)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Efficiency (%)")
    _save(fig, out)


def plot_buck_vin(runs, out, simulated):
    fig, ax = _figure(f"MC34063, Vout = 5 V.  {_source(simulated)}")
    markers = {10: "^", 12: "o", 15: "s"}
    seen = set()
    for r in sorted((r for r in runs if r["dut"] == "mc34063"), key=lambda r: r["vin"]):
        vin = int(r["vin"])
        if vin not in seen:                               # repeated sweeps share one legend entry
            ax.plot([], [], color=VIN_SHADE.get(vin, INK), marker=markers.get(vin, "D"), ms=4.5,
                    mfc="white", label=f"Vin = {vin} V")
            seen.add(vin)
        _draw_run(ax, r, VIN_SHADE.get(vin, INK), markers.get(vin, "D"))
    _current_axis(ax)
    ax.set_ylim(40, 90)
    ax.set_ylabel("Efficiency (%)")
    ax.legend(loc="lower right", frameon=True, fancybox=False, framealpha=1, edgecolor=INK,
              borderpad=0.7).get_frame().set_linewidth(0.6)
    _save(fig, out)


def plot_loss_breakdown(vin, out):
    """Always from the model: hardware can only measure the total loss."""
    names = {"switch": "Switch (Vsat)", "diode": "Diode (Vf)", "switching": "Switching edges",
             "copper": "Copper (I²R)", "quiescent": "Chip supply"}
    i = np.linspace(0, 0.45, 200)
    parts = {k: w * 1000 for k, w in models.buck_losses(vin, 5.0, i).items()}
    fig, ax = _figure(f"MC34063, Vin = {vin:g} V, Vout = 5 V.  Loss model, not measured.")
    label_y = -np.inf
    for key in sorted(parts, key=lambda k: parts[k][-1]):
        w = parts[key]
        color = {"switch": BLUE, "quiescent": RED}.get(key, "#737373")
        ax.plot(i * 1000, w, color=color, lw=1.8 if color != "#737373" else 1.1)
        label_y = max(w[-1], label_y + 10)              # keep neighbouring labels apart
        ax.annotate(names[key], (450, w[-1]), (458, label_y), va="center",
                    color=color if color != "#737373" else INK)
    cross = np.interp(0, parts["switch"] - parts["quiescent"], i * 1000)
    w_cross = parts["quiescent"][0]
    ax.plot(cross, w_cross, "o", ms=5, mfc="white", mec=INK)
    ax.annotate(f"below about {round(cross, -1):.0f} mA the chip's own\nsupply is the largest loss", (cross, w_cross),
                (30, 130), arrowprops={"arrowstyle": "-", "lw": 0.7, "shrinkB": 4})
    ax.set_xlim(0, 560)
    ax.set_xticks(range(0, 451, 50))
    ax.set_ylim(0, 230)
    ax.set_xlabel("Output current (mA)")
    ax.set_ylabel("Power loss (mW)")
    _save(fig, out)


def summary(runs):
    print(f"{'dut':8s} {'Vin':>5s} {'I@max':>7s} {'eff@0.1A':>9s} {'eff@max':>8s} {'U@max':>6s}")
    for r in runs:
        if len(r["iout_a"]) < 2:
            continue
        e01 = np.interp(0.1, r["iout_a"], r["eff"])
        print(f"{r['dut']:8s} {r['vin']:5.0f} {r['iout_a'][-1]:7.3f} {e01:9.1%} {r['eff'][-1]:8.1%} {r['u'][-1]:6.1%}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", type=Path, default=ROOT / "data" / "sim")
    ap.add_argument("--calibrated", action="store_true", help="shunts were compared with a multimeter")
    a = ap.parse_args()
    folder = a.folder
    folder = folder if folder.is_absolute() else Path.cwd() / folder
    simulated = folder.name == "sim"
    prefix = "sim" if simulated else "meas"
    runs = load(folder, SHUNT_TOL_CAL if a.calibrated else SHUNT_TOL)
    if not runs:
        sys.exit(f"no <dut>_<vin>V.csv files in {folder}")
    img = ROOT / "images"
    img.mkdir(exist_ok=True)
    for vin in sorted({r["vin"] for r in runs}):
        plot_compare(runs, vin, img / f"{prefix}-efficiency-{vin:.0f}V.png", simulated)
    plot_buck_vin(runs, img / f"{prefix}-buck-vs-vin.png", simulated)
    plot_loss_breakdown(12.0, img / "model-buck-losses-12V.png")
    summary(runs)
