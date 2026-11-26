# Hardware

| File | What |
|------|------|
| `eload.png` | Electronic load: LM358 + IRLZ44N + 1 Ω shunt, PWM setpoint (Phase 3) |
| `mc34063-buck.png` | 12 V → 5 V / 0.45 A buck converter (Phase 2) |
| `draw_schematics.py` | Regenerates both PNGs: `python hardware/draw_schematics.py` |
| `pcb/` | KiCad project (Phase 6, not started) |

Component values: `python src/design.py`. Parts list: [BOM.md](../BOM.md).
