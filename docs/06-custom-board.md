# Phase 6 — Custom board

**Status:** ⬜ Planned · **Tools:** KiCad, soldering iron

## Goal

Move the electronic load and both INA226s from the breadboard to one board with screw terminals:
fewer loose contacts, less wiring drop, repeatable measurements. Designed in KiCad to an
order-ready standard, built by hand on perfboard (same approach as bearing-pulse Phase 6).

## Steps

### 18. Design in KiCad
Schematic (the two PNGs in `hardware/` redrawn) → footprints → layout → DRC → Gerbers.
Layout rules that matter here:
- **Trace width for current:** the DUT → INA226 → MOSFET → Rs path carries up to 0.8 A. Size it with
  an IPC-2221 calculator (1 oz copper, 10 °C rise): roughly 0.3 mm is enough, use 1 mm for margin.
- **Kelvin connection:** take the op-amp feedback from the top of Rs with its own trace, not from the
  high-current path, so the trace's own resistance doesn't shift the setpoint.
- **Heat:** Q1 and Rs at the board edge with the heatsink overhanging; nothing heat-sensitive next to them.
- **Screw terminals** for supply in, DUT in/out; a header for the ESP32.

_Screenshots:_ `images/06-schematic.png`, `images/06-layout.png`, `images/06-3d.png`

### 19. Build on perfboard and compare
Same schematic, point-to-point wiring. Run the Phase 4 sweep on the MC34063 again and compare with
the breadboard result: the difference is the breadboard's contact resistance.

_Photo:_ `images/06-board.jpg`

## Results

- Breadboard vs. board, MC34063 η @ 0.4 A:
- Did it work first time?

## What went wrong

_…_

## Done 🎉

← Back to the [main README](../README.md)
