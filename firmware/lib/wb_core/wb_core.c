#include "wb_core.h"
#include <math.h>

float wb_shunt_current(int16_t raw, float r_shunt)
{
    return (float)raw * WB_INA_SHUNT_LSB / r_shunt;
}

float wb_bus_voltage(uint16_t raw)
{
    return (float)raw * WB_INA_BUS_LSB;
}

/* Open-loop PWM code for a target current: I = Vset / R_load and Vset = duty * vset_max.
 * The sweep records the current it really measured, so this only needs to be close. */
uint32_t wb_duty_for_current(float i_target, float r_load, float vset_max, int bits)
{
    const uint32_t top = (1u << bits) - 1u;
    float frac = i_target * r_load / vset_max;
    if (frac <= 0.0f) return 0u;
    if (frac >= 1.0f) return top;
    return (uint32_t)(frac * (float)top + 0.5f);
}

wb_point wb_make_point(float vin, float iin, float vout, float iout, float r_load)
{
    wb_point p;
    p.vin = vin;   p.iin = iin;
    p.vout = vout; p.iout = iout;
    p.pin = vin * iin;
    p.pout = vout * iout;
    p.eff = (p.pin > 1e-6f) ? p.pout / p.pin : 0.0f;
    p.pfet = (vout - iout * r_load) * iout;
    if (p.pfet < 0.0f) p.pfet = 0.0f;
    return p;
}

unsigned wb_check(const wb_point *p, const wb_limits *lim, float vout_ref)
{
    unsigned f = WB_OK;
    /* magnitude: a meter with swapped IN+ and IN- reads negative and must not disable the limit */
    if (fabsf(p->iout) > lim->i_max)  f |= WB_OVER_CURRENT;
    if (fabsf(p->iin) > lim->iin_max) f |= WB_INPUT_CURRENT;
    if (p->pfet > lim->pfet_max) f |= WB_FET_POWER;
    if (vout_ref > 0.0f && p->vout < lim->collapse * vout_ref) f |= WB_DUT_COLLAPSE;
    return f;
}
