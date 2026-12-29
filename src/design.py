"""Design numbers for every block of watt-bench.

Every value used on the schematics and in the docs comes from here, so a change of target
(input voltage, output current...) is one edit and one re-run:

    python src/design.py          # prints all design tables

Sources for the formulas are cited next to each function. Assumptions (typical values, not
guarantees) are named constants at the top so they are easy to question.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

# ---------------------------------------------------------------- assumptions (typical values)
VREF = 1.25            # LM317 and MC34063 internal reference (V)
MC_VSAT = 1.0          # MC34063 output switch saturation, Darlington connection (V), datasheet typ.
VF_SCHOTTKY = 0.4      # 1N5819 forward drop near 0.5 A (V)
INDUCTOR = 100e-6      # buck inductor (H), see mc34063_buck
MC_IQ = 0.004          # MC34063 supply current with the switch running (A), datasheet typ. 2.5-4 mA
LM317_IADJ = 50e-6     # LM317 adjust-pin current (A), datasheet typ.
TO220_RJA = 50.0       # TO-220 junction-to-air without heatsink (°C/W), conservative rule of thumb
TO220_RJC = 1.5        # junction-to-case (°C/W), order of magnitude for IRLZ44N / LM317
SMALL_HS = 15.0        # small clip-on heatsink + pad (°C/W)
T_AMB = 25.0           # ambient (°C)
TJ_LIMIT = 100.0       # junction temperature we allow ourselves (°C), well below the 150-175 °C max

INA_LSB_SHUNT = 2.5e-6     # INA226 shunt-voltage LSB (V)
INA_LSB_BUS = 1.25e-3      # INA226 bus-voltage LSB (V)
INA_VSHUNT_MAX = 0.08192   # INA226 full-scale shunt voltage (V)
INA_GAIN_ERR = 0.001       # INA226 gain error limit, shunt and bus
INA_OFFSET_SHUNT = 10e-6   # INA226 shunt offset limit (V)
INA_OFFSET_BUS = 7.5e-3    # INA226 bus offset limit (V)
SHUNT_TOL = 0.01           # module shunt as bought
SHUNT_TOL_CAL = 0.002      # after comparison with the multimeter (docs/04)
ESP32_PWM_HIGH = 3.3       # PWM high level (V); the real value is measured during calibration


# ---------------------------------------------------------------- MC34063 step-down
@dataclass
class BuckDesign:
    vin_min: float
    vin_nom: float
    vout: float
    iout: float
    f_sw: float
    ton_toff: float
    ton_us: float
    toff_us: float
    duty: float
    ct_pf: float
    ipk: float
    rsc_ohm: float
    ipk_actual: float
    iout_max: float
    l_min_uh: float
    l_chosen_uh: float
    co_min_uf: float
    co_chosen_uf: float
    r1: float
    r2: float
    vout_from_divider: float


def mc34063_buck(vin_min=10.0, vin_nom=12.0, vout=5.0, iout=0.4, f_sw=50e3,
                 v_ripple=0.05, r1=1200.0, rsc_chosen=0.33, l_chosen_uh=INDUCTOR * 1e6,
                 co_chosen_uf=220.0) -> BuckDesign:
    """Step-down design equations from the MC34063 datasheet / ON Semi AN920 design table.

    ton/toff = (Vout + Vf) / (Vin(min) - Vsat - Vout)
    Ct       = 4.0e-5 * ton            (ton in seconds, Ct in farads)
    Ipk      = 2 * Iout(max)
    Rsc      = 0.3 / Ipk
    L(min)   = (Vin(min) - Vsat - Vout) / Ipk * ton(max)
    Co       = Ipk * (ton + toff) / (8 * Vripple)
    Vout     = 1.25 * (1 + R2/R1)
    """
    ratio = (vout + VF_SCHOTTKY) / (vin_min - MC_VSAT - vout)
    period = 1.0 / f_sw
    toff = period / (1 + ratio)
    ton = period - toff
    ct = 4.0e-5 * ton
    ipk = 2 * iout
    rsc = 0.3 / ipk
    ipk_actual = 0.3 / rsc_chosen          # the current limit we really get with a standard resistor
    l_min = (vin_min - MC_VSAT - vout) / ipk * ton
    co = ipk * period / (8 * v_ripple)
    r2 = r1 * (vout / VREF - 1)
    return BuckDesign(
        vin_min=vin_min, vin_nom=vin_nom, vout=vout, iout=iout, f_sw=f_sw,
        ton_toff=ratio, ton_us=ton * 1e6, toff_us=toff * 1e6, duty=ton / period,
        ct_pf=ct * 1e12, ipk=ipk, rsc_ohm=rsc, ipk_actual=ipk_actual,
        iout_max=ipk_actual / 2, l_min_uh=l_min * 1e6, l_chosen_uh=l_chosen_uh,
        co_min_uf=co * 1e6, co_chosen_uf=co_chosen_uf, r1=r1, r2=r2,
        vout_from_divider=VREF * (1 + r2 / r1),
    )


# ---------------------------------------------------------------- LM317 as device under test
@dataclass
class LinearDesign:
    vin: float
    vout: float
    r1: float
    r2_for_vout: float
    divider_current_ma: float
    eff_ceiling: float
    i_max_no_heatsink: float
    i_max_small_heatsink: float


def lm317(vin=12.0, vout=5.0, r1=330.0) -> LinearDesign:
    """LM317: Vout = 1.25 (1 + R2/R1) + Iadj*R2. Dissipation = (Vin - Vout) * I.

    The efficiency ceiling Vout/Vin is the whole story of a linear regulator: the missing power
    becomes heat in the pass transistor, no matter how good the chip is.
    """
    r2 = (vout - VREF) / (VREF / r1 + LM317_IADJ)
    p_allowed_free = (TJ_LIMIT - T_AMB) / TO220_RJA
    p_allowed_hs = (TJ_LIMIT - T_AMB) / (TO220_RJC + SMALL_HS)
    return LinearDesign(
        vin=vin, vout=vout, r1=r1, r2_for_vout=r2,
        divider_current_ma=VREF / r1 * 1e3, eff_ceiling=vout / vin,
        i_max_no_heatsink=p_allowed_free / (vin - vout),
        i_max_small_heatsink=p_allowed_hs / (vin - vout),
    )


# ---------------------------------------------------------------- electronic load
@dataclass
class LoadDesign:
    r_shunt: float
    r_top: float
    r_bot: float
    c_filter_uf: float
    vset_max: float
    i_max: float
    i_resolution_ma: float
    tau_ms: float
    settle_ms: float
    pwm_freq: float
    pwm_bits: int
    ripple_ma: float
    p_shunt_max_w: float
    p_fet_max_w: float
    fet_rise_no_hs_c: float
    fet_rise_small_hs_c: float


def electronic_load(r_shunt=1.0, r_top=33e3, r_bot=10e3, c_filter=10e-6, pwm_freq=10e3,
                    pwm_bits=12, v_dut_max=5.5) -> LoadDesign:
    """Op-amp constant-current sink: the op-amp drives the MOSFET until V(shunt) = Vset,
    so I = Vset / Rshunt.

    Vset comes from ESP32 PWM -> divider (r_top / r_bot) -> capacitor. The divider scales the
    3.3 V PWM down to the current range we want, and its Thevenin resistance with the capacitor
    is the RC low-pass that turns PWM into a DC level.
    """
    vset_max = ESP32_PWM_HIGH * r_bot / (r_top + r_bot)
    i_max = vset_max / r_shunt
    r_th = r_top * r_bot / (r_top + r_bot)
    tau = r_th * c_filter
    f_c = 1 / (2 * 3.141592653589793 * tau)
    # worst-case ripple at 50 % duty: fundamental of a square wave is (4/pi) * A/2, attenuated by f_c/f
    ripple_v = (4 / 3.141592653589793) * (vset_max / 2) * (f_c / pwm_freq)
    p_fet = v_dut_max * i_max               # worst case: shunt drop ignored
    return LoadDesign(
        r_shunt=r_shunt, r_top=r_top, r_bot=r_bot, c_filter_uf=c_filter * 1e6,
        vset_max=vset_max, i_max=i_max, i_resolution_ma=i_max / (2 ** pwm_bits) * 1e3,
        tau_ms=tau * 1e3, settle_ms=5 * tau * 1e3, pwm_freq=pwm_freq, pwm_bits=pwm_bits,
        ripple_ma=ripple_v / r_shunt * 1e3, p_shunt_max_w=i_max ** 2 * r_shunt,
        p_fet_max_w=p_fet, fet_rise_no_hs_c=p_fet * 62.0,          # IRLZ44N RthJA = 62 °C/W
        fet_rise_small_hs_c=p_fet * (TO220_RJC + SMALL_HS),
    )


def duty_for_current(i_target: float, load: LoadDesign, v_pwm_high=ESP32_PWM_HIGH) -> int:
    """PWM code that should give i_target (open loop). The sweep measures the real current anyway."""
    vset = i_target * load.r_shunt
    frac = vset / (v_pwm_high * load.r_bot / (load.r_top + load.r_bot))
    return max(0, min(2 ** load.pwm_bits - 1, round(frac * (2 ** load.pwm_bits - 1))))


# ---------------------------------------------------------------- INA226 measurement
@dataclass
class MeterDesign:
    r_shunt_module: float
    i_full_scale: float
    i_lsb_ma: float
    v_lsb_mv: float
    eff_error_uncalibrated: float      # +-U (k = 2) at 12 V in, 5 V / 0.4 A out
    eff_error_calibrated: float
    eff_error_calibrated_10ma: float   # the same at 10 mA, where offsets take over


def eff_uncertainty(vin, iin, vout, iout, shunt_tol=SHUNT_TOL, r_shunt=0.1):
    """Expanded uncertainty (k = 2, about 95 %) of eta = Vout*Iout / (Vin*Iin), as an absolute number.

    A datasheet limit says "somewhere inside", not "one standard deviation": its standard uncertainty is
    limit / sqrt(3) (rectangular distribution, GUM 4.3.7). Relative contributions add in quadrature.
    Offsets do not shrink with the reading, so at light load they matter more than the shunt.
    """
    eta = vout * iout / (vin * iin)
    u2 = 0.0
    for v, i in ((vin, iin), (vout, iout)):
        i_offset = (INA_OFFSET_SHUNT + INA_LSB_SHUNT / 2) / r_shunt
        v_offset = INA_OFFSET_BUS + INA_LSB_BUS / 2
        for limit in (shunt_tol, INA_GAIN_ERR, i_offset / i, INA_GAIN_ERR, v_offset / v):
            u2 = u2 + limit ** 2 / 3
    return 2 * u2 ** 0.5 * eta


def ina226(r_shunt_module=0.1) -> MeterDesign:
    """INA226 breakout boards usually carry a 0.1 ohm (R100) shunt -> 81.92 mV / 0.1 = 0.82 A full scale.

    The shunt tolerance (1 % on cheap modules) dominates at normal load; measuring the real shunt value
    against a multimeter (calibration, docs/04) brings it down to ~0.2 %.
    """
    full, light = (12.0, 0.207, 5.0, 0.4), (12.0, 0.0097, 5.0, 0.01)      # operating points of the buck model
    return MeterDesign(
        r_shunt_module=r_shunt_module, i_full_scale=INA_VSHUNT_MAX / r_shunt_module,
        i_lsb_ma=INA_LSB_SHUNT / r_shunt_module * 1e3, v_lsb_mv=INA_LSB_BUS * 1e3,
        eff_error_uncalibrated=eff_uncertainty(*full, SHUNT_TOL, r_shunt_module),
        eff_error_calibrated=eff_uncertainty(*full, SHUNT_TOL_CAL, r_shunt_module),
        eff_error_calibrated_10ma=eff_uncertainty(*light, SHUNT_TOL_CAL, r_shunt_module),
    )


def _table(title, obj):
    print(f"\n== {title}")
    for k, v in asdict(obj).items():
        print(f"  {k:24s} {v:.4g}" if isinstance(v, float) else f"  {k:24s} {v}")


def _selfcheck():
    b = mc34063_buck()
    assert abs(b.vout_from_divider - 5.0) < 1e-9 and abs(b.r2 - 3600) < 1e-6
    assert 400 < b.ct_pf < 500 and 50 < b.l_min_uh < 65 and b.l_chosen_uh >= b.l_min_uh
    assert b.co_chosen_uf >= b.co_min_uf and b.duty < 6 / 7          # MC34063 max on-time ratio
    load = electronic_load()
    meter = ina226()
    assert load.i_max < meter.i_full_scale, "load can exceed what the INA226 can measure"
    assert abs(duty_for_current(load.i_max, load) - 4095) <= 1 and duty_for_current(0, load) == 0
    lin = lm317()
    assert 0.40 < lin.eff_ceiling < 0.43


if __name__ == "__main__":
    _selfcheck()
    _table("MC34063 buck (DUT 2)", mc34063_buck())
    _table("LM317 linear (DUT 1)", lm317())
    _table("Electronic load", electronic_load())
    _table("INA226 meters", ina226())
    print("\nok")
