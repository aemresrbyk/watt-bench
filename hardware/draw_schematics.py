"""Draws the schematics in this folder (PNG). Values come from src/design.py.

    python hardware/draw_schematics.py

Phase 6 redraws these in KiCad; until then these PNGs are the reference for breadboarding.
"""
from pathlib import Path

import schemdraw
import schemdraw.elements as elm

HERE = Path(__file__).resolve().parent


def electronic_load():
    d = schemdraw.Drawing(unit=2.4, fontsize=11)
    op = d.add(elm.Opamp(leads=True, flip=True).at((0, 0)).label("U1 LM358", loc="center", ofst=(0.05, 0), fontsize=9))
    # op.in2 (+) is the top input, op.in1 (-) the bottom one

    # --- setpoint: PWM -> R1 -> Vset node, R2 || C1 to ground
    d.add(elm.Line().at(op.in2).left().length(3.6))
    vset = d.add(elm.Dot())
    d.add(elm.Label().at((vset.start[0] + 1.8, vset.start[1] + 0.4)).label("Vset = 0 … 0.77 V"))
    d.add(elm.Resistor().left().label("R1  33 kΩ"))
    d.add(elm.Dot(open=True).label("ESP32 GPIO25\n(PWM 10 kHz)", loc="left"))
    d.add(elm.Line().at(vset.start).down().length(0.8))
    n2 = d.add(elm.Dot())
    d.add(elm.Resistor().down().label("R2\n10 kΩ", loc="bottom"))
    d.add(elm.Ground())
    d.add(elm.Line().at(n2.start).left().length(1.6))
    d.add(elm.Capacitor().down().label("C1\n10 µF", loc="bottom"))
    d.add(elm.Ground())

    # --- output -> R3 -> gate, R4 gate pull-down
    d.add(elm.Line().at(op.out).right().length(0.8))
    gnode = d.add(elm.Dot())
    d.add(elm.Resistor().right().label("R3  100 Ω"))
    g = d.add(elm.Dot())
    d.add(elm.Line().right().length(0.8))
    q = d.add(elm.AnalogNFet().anchor("gate").reverse().label("Q1 IRLZ44N\n(on heatsink)", loc="right", ofst=(0.3, 0)))
    d.add(elm.Resistor().at(g.start).down().length(2.0).label("R4\n10 kΩ", loc="bottom"))
    d.add(elm.Ground())

    # --- drain to the DUT, source to the shunt
    d.add(elm.Line().at(q.drain).up().length(1.2))
    d.add(elm.Dot(open=True).label("to DUT output +\n(via INA226 #2)", loc="top"))
    y_fb = q.source[1] - 3.6
    d.add(elm.Line().at(q.source).down().toy(y_fb))
    s_node = d.add(elm.Dot().label("Vs = I · Rs", loc="right"))
    d.add(elm.Resistor().down().label("Rs\n1 Ω / 5 W", loc="bottom"))
    gnd = d.add(elm.Ground())

    # --- inverting input node: compensation from the output, feedback from the shunt
    d.add(elm.Line().at(op.in1).left().length(0.7))
    nfb = d.add(elm.Dot())
    y_c = op.in1[1] - 1.3
    d.add(elm.Line().at(nfb.start).down().toy(y_c))
    d.add(elm.Capacitor().right().tox(gnode.start[0]).label("C2  10 nF (loop compensation)", loc="bottom"))
    d.add(elm.Line().up().toy(gnode.start[1]))
    d.add(elm.Resistor().at(s_node.start).left().tox(nfb.start[0] - 1.2).label("R5  1 kΩ (feedback)", loc="bottom"))
    d.add(elm.Line().up().toy(nfb.start[1]))
    d.add(elm.Line().right().tox(nfb.start[0]))

    d.add(elm.Label().at((vset.start[0] - 3.6, gnd.start[1] - 1.2)).label(
        "I = Vset / Rs = 0 … 0.77 A.  The op-amp drives the gate until V(Rs) = Vset.\n"
        "U1 on 5 V, 100 nF across its supply.   One common GND: ESP32, bench supply −, both INA226.",
        halign="left", valign="top"))
    d.save(str(HERE / "eload.png"), dpi=170, transparent=False)


def mc34063_buck():
    d = schemdraw.Drawing(unit=2.4, fontsize=11)
    d.add(elm.Dot(open=True).label("Vin 10–15 V\n(through INA226 #1)", loc="left"))
    vin = d.add(elm.Dot())
    d.add(elm.Line().right().length(1.0))
    rs_top = d.add(elm.Dot())
    d.add(elm.Resistor().right().label("Rsc\n0.33 Ω"))
    ipk = d.add(elm.Dot())
    d.add(elm.Line().right().length(1.5))
    ic = d.add(elm.Ic(
        pins=[elm.IcPin(name="Vcc", pin="6", side="top", slot="1/4"),
              elm.IcPin(name="Ipk", pin="7", side="top", slot="2/4"),
              elm.IcPin(name="DrC", pin="8", side="top", slot="3/4"),
              elm.IcPin(name="SwC", pin="1", side="top", slot="4/4"),
              elm.IcPin(name="Ct", pin="3", side="bottom", slot="1/3"),
              elm.IcPin(name="GND", pin="4", side="bottom", slot="2/3"),
              elm.IcPin(name="CII", pin="5", side="bottom", slot="3/3"),
              elm.IcPin(name="SwE", pin="2", side="right")],
        size=(5, 2.4), pinspacing=1.2, edgepadW=0.6, leadlen=0.9,
    ).anchor("Ipk").label("U1  MC34063A", loc="center"))

    # Vcc (pin 6) from the supply side of Rsc, Ipk (pin 7) from the IC side
    d.add(elm.Line().at(rs_top.start).up().length(2.2))
    d.add(elm.Line().right().tox(ic.Vcc[0]))
    d.add(elm.Line().down().toy(ic.Vcc[1]))
    d.add(elm.Line().at(ipk.start).right().tox(ic.Ipk[0]))
    d.add(elm.Dot().at(ic.Ipk))
    d.add(elm.Dot().at(ic.DrC))
    # DrC (8) and SwC (1) tied together to the Ipk node (Darlington connection)
    d.add(elm.Line().at(ic.DrC).up().length(0.7))
    tie = d.add(elm.Line().right().tox(ic.SwC[0]))
    d.add(elm.Line().down().toy(ic.SwC[1]))
    d.add(elm.Line().at(ic.DrC).left().tox(ic.Ipk[0]))

    # input capacitor
    d.add(elm.Capacitor(polar=True).at(vin.start).down().label("Cin\n100 µF", loc="bottom"))
    d.add(elm.Ground())

    # Ct and GND
    d.add(elm.Capacitor().at(ic.Ct).down().label("Ct\n470 pF", loc="top"))
    d.add(elm.Ground())
    d.add(elm.Line().at(ic.GND).down().length(0.6))
    d.add(elm.Ground())

    # switch -> L -> Vout, diode from GND to the switch node
    d.add(elm.Line().at(ic.SwE).right().length(0.6))
    sw = d.add(elm.Dot())
    d.add(elm.Inductor2().right().label("L1  100 µH\n(Isat ≥ 1.2 A)"))
    vo = d.add(elm.Dot())
    d.add(elm.Line().right().length(2.8))
    fbtop = d.add(elm.Dot())
    d.add(elm.Line().right().length(1.6))
    d.add(elm.Dot(open=True).label("Vout 5.0 V\n(to INA226 #2)", loc="right"))
    d.add(elm.Diode().at(sw.start).down().reverse().label("D1\n1N5819", loc="bottom"))
    d.add(elm.Ground())
    d.add(elm.Capacitor(polar=True).at(vo.start).down().label("Co\n220 µF\nlow-ESR", loc="bottom"))
    d.add(elm.Ground())

    # feedback divider: Vout -> R2 -> FB node -> R1 -> GND; FB joins pin 5 by net label
    d.add(elm.Resistor().at(fbtop.start).down().label("R2\n3.6 kΩ", loc="bottom"))
    fb = d.add(elm.Dot())
    d.add(elm.Resistor().down().label("R1\n1.2 kΩ", loc="bottom"))
    gnd_r1 = d.add(elm.Ground())
    d.add(elm.Line().at(fb.start).right().length(1.0))
    d.add(elm.Dot(open=True).label("FB", loc="right"))
    d.add(elm.Line().at(ic.CII).down().length(0.8))
    d.add(elm.Dot(open=True).label("FB", loc="bottom"))

    d.add(elm.Label().at((vin.start[0], gnd_r1.start[1] - 1.4)).label(
        "Vout = 1.25 V · (1 + R2/R1) = 5.00 V     f ≈ 50 kHz     Iout(max) ≈ 0.3 V / Rsc / 2 = 0.45 A\n"
        "Points marked FB are one net.  Keep the loop Cin – U1 – D1 – Co short.",
        halign="left", valign="top"))
    d.save(str(HERE / "mc34063-buck.png"), dpi=170, transparent=False)


if __name__ == "__main__":
    electronic_load()
    mc34063_buck()
    print("ok")
