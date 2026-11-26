/* wb_core: the hardware-free part of the watt-bench firmware, in plain C99.
 *
 * Unit conversions, one measurement point, and the safety check. No Arduino code here, so the same
 * file compiles on the ESP32 and on the laptop, where tests/test_core.py checks it against the Python
 * reference in src/bench.py.
 */
#ifndef WB_CORE_H
#define WB_CORE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* INA226 register LSBs (datasheet) */
#define WB_INA_SHUNT_LSB 2.5e-6f   /* V per count, shunt-voltage register */
#define WB_INA_BUS_LSB   1.25e-3f  /* V per count, bus-voltage register   */

/* Safety flags, OR-ed together. Any flag stops the sweep and switches the load off. */
#define WB_OK             0u
#define WB_OVER_CURRENT   1u  /* load current above the limit                 */
#define WB_FET_POWER      2u  /* MOSFET dissipation above the limit           */
#define WB_DUT_COLLAPSE   4u  /* output fell: DUT is current-limiting or hot  */
#define WB_INPUT_CURRENT  8u  /* input current above the limit                */

typedef struct {
    float vin, iin;     /* measured by INA226 #1 (between bench supply and DUT) */
    float vout, iout;   /* measured by INA226 #2 (between DUT and electronic load) */
    float pin, pout;    /* W */
    float eff;          /* pout / pin, 0 when pin is ~0 */
    float pfet;         /* W burned in the load MOSFET = (vout - iout*r_load) * iout */
} wb_point;

typedef struct {
    float i_max;        /* A, load current limit */
    float iin_max;      /* A, input current limit */
    float pfet_max;     /* W */
    float collapse;     /* fraction: vout below collapse * vout_ref -> WB_DUT_COLLAPSE */
} wb_limits;

float    wb_shunt_current(int16_t raw, float r_shunt);   /* A */
float    wb_bus_voltage(uint16_t raw);                   /* V */
uint32_t wb_duty_for_current(float i_target, float r_load, float vset_max, int bits);
wb_point wb_make_point(float vin, float iin, float vout, float iout, float r_load);
unsigned wb_check(const wb_point *p, const wb_limits *lim, float vout_ref);

#ifdef __cplusplus
}
#endif

#endif /* WB_CORE_H */
