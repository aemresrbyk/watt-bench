"""Turn sweep CSVs into the result plots and a summary table.

    python src/analyze.py data/sim    # simulated data -> images/sim-*.png (titled SIMULATED)
    python src/analyze.py data/raw    # measured data  -> images/meas-*.png

File names must look like <dut>_<vin>V*.csv (host/logger.py names them this way).
Points below MIN_IOUT are skipped: at almost no load the efficiency is a ratio of two tiny,
noisy numbers and means nothing.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import models  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MIN_IOUT = 0.01   # A

# colours: fixed categorical order (blue, orange, aqua, yellow, magenta), sequential blue for Vin
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
SEQ_BLUE = {10: "#86b6ef", 12: "#2a78d6", 15: "#184f95"}
INK, SUBINK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#fcfcfb"
DUT_STYLE = {"lm317": ("LM317 (linear)", BLUE), "mc34063": ("MC34063 (buck)", ORANGE),
             "lm2596": ("LM2596 module (buck)", AQUA)}


def load(folder: Path):
    runs = []
    for path in sorted(folder.glob("*.csv")):
        m = re.match(r"([a-z0-9]+)_(\d+(?:\.\d+)?)V", path.stem)
        if not m:
            continue
        with path.open() as f:
            rows = [r for r in csv.DictReader(f)]
        cols = {k: np.array([float(r[k]) for r in rows]) for k in
                ("iout_a", "eff", "pin_w", "pout_w", "vout_v", "flags")}
        keep = cols["iout_a"] >= MIN_IOUT
        runs.append({"dut": m.group(1), "vin": float(m.group(2)),
                     **{k: v[keep] for k, v in cols.items()}, "path": path})
    return runs


def _style(ax, title, simulated):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    tag = "  ·  SIMULATED (model, not a measurement)" if simulated else ""
    ax.set_title(title + tag, color=INK, fontsize=10.5, loc="left")


def plot_compare(runs, vin, out, simulated):
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    for r in (r for r in runs if r["vin"] == vin):
        label, color = DUT_STYLE.get(r["dut"], (r["dut"], MAGENTA))
        ax.plot(r["iout_a"], r["eff"] * 100, "o-", color=color, lw=2, ms=4, label=label)
        i = np.linspace(MIN_IOUT, r["iout_a"].max(), 100)
        model = (models.lm317_efficiency(vin, 5.0, i) if r["dut"] == "lm317"
                 else models.buck_efficiency(vin, 5.0, i))
        ax.plot(i, model * 100, "--", color=color, lw=1.2, alpha=0.7)
    ax.axhline(5.0 / vin * 100, color=MUTED, lw=1, ls=":")
    ax.text(0.005, 5.0 / vin * 100 + 1.5, f"linear ceiling Vout/Vin = {5.0 / vin:.0%}",
            color=SUBINK, fontsize=8)
    ax.set_xlabel("output current (A)", color=SUBINK)
    ax.set_ylabel("efficiency (%)", color=SUBINK)
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=8, labelcolor=SUBINK, loc="lower right",
              title="solid: data · dashed: loss model", title_fontsize=7.5)
    _style(ax, f"Efficiency, {vin:.0f} V in → 5 V out", simulated)
    fig.tight_layout()
    fig.savefig(out, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def plot_buck_vin(runs, out, simulated):
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    for r in sorted((r for r in runs if r["dut"] == "mc34063"), key=lambda r: r["vin"]):
        c = SEQ_BLUE.get(int(r["vin"]), BLUE)
        ax.plot(r["iout_a"], r["eff"] * 100, "o-", color=c, lw=2, ms=4, label=f"{r['vin']:.0f} V in")
    ax.set_xlabel("output current (A)", color=SUBINK)
    ax.set_ylabel("efficiency (%)", color=SUBINK)
    ax.set_ylim(50, 100)
    ax.legend(frameon=False, fontsize=8, labelcolor=SUBINK, loc="lower right")
    _style(ax, "MC34063 buck: efficiency vs input voltage", simulated)
    fig.tight_layout()
    fig.savefig(out, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def plot_loss_breakdown(vin, out):
    """Always from the model: hardware can only measure the total loss."""
    i = np.array([0.05, 0.1, 0.2, 0.3, 0.4])
    parts = models.buck_losses(vin, 5.0, i)
    colors = [BLUE, ORANGE, AQUA, YELLOW, MAGENTA]
    fig, ax = plt.subplots(figsize=(8, 4.6), facecolor=SURFACE)
    x = np.arange(len(i))
    bottom = np.zeros_like(i)
    for (name, w), c in zip(parts.items(), colors):
        ax.bar(x, w * 1000, width=0.6, bottom=bottom, color=c, label=name,
               edgecolor=SURFACE, linewidth=2)
        bottom += w * 1000
    ax.set_xticks(x, [f"{v:.2f}" for v in i])
    ax.set_xlabel("output current (A)", color=SUBINK)
    ax.set_ylabel("loss (mW)", color=SUBINK)
    ax.legend(frameon=False, fontsize=8, labelcolor=SUBINK, loc="upper left")
    _style(ax, f"MC34063 at {vin:.0f} V: where the watts go (loss model)", False)
    fig.tight_layout()
    fig.savefig(out, dpi=160, facecolor=SURFACE)
    plt.close(fig)


def summary(runs):
    print(f"{'dut':8s} {'Vin':>5s} {'I@max':>7s} {'eff@0.1A':>9s} {'eff@max':>8s}")
    for r in runs:
        if len(r["iout_a"]) < 2:
            continue
        e01 = np.interp(0.1, r["iout_a"], r["eff"])
        print(f"{r['dut']:8s} {r['vin']:5.0f} {r['iout_a'][-1]:7.3f} {e01:9.1%} {r['eff'][-1]:8.1%}")


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "sim"
    folder = folder if folder.is_absolute() else Path.cwd() / folder
    simulated = folder.name == "sim"
    prefix = "sim" if simulated else "meas"
    runs = load(folder)
    if not runs:
        sys.exit(f"no <dut>_<vin>V.csv files in {folder}")
    img = ROOT / "images"
    img.mkdir(exist_ok=True)
    for vin in sorted({r["vin"] for r in runs}):
        plot_compare(runs, vin, img / f"{prefix}-efficiency-{vin:.0f}V.png", simulated)
    plot_buck_vin(runs, img / f"{prefix}-buck-vs-vin.png", simulated)
    plot_loss_breakdown(12.0, img / "model-buck-losses-12V.png")
    summary(runs)
