/* watt-bench firmware (ESP32, Arduino-ESP32 core 2.x or 3.x)
 *
 * Drives the electronic load with a filtered PWM setpoint, reads two INA226 power monitors over I2C,
 * and prints one CSV line per sweep step. All math lives in lib/wb_core (tested on the laptop).
 *
 * Serial commands (115200 baud, newline-terminated):
 *   id                               firmware version + which INA226 chips answered
 *   read                             one measurement at the current setpoint (for calibration)
 *   set <mA>                         hold a fixed load current (0 = off); off by itself after HOLD_MS without a command
 *   sweep <dut> <imax_mA> <steps>    0 -> imax in <steps> steps, CSV out, load off at the end
 *   stop                             load off immediately, also in the middle of a sweep step
 *
 * While the load is on, both meters are read about every 40 ms and every limit is checked, also while a
 * step settles. A failed read counts as a fault. This is a second line of defence, not a protection
 * device: the current limit of the bench supply comes first.
 *
 * STATUS: compiles, not yet run on hardware. Bench-check step by step (docs/04).
 */
#include <Arduino.h>
#include <Wire.h>
#include <esp_arduino_version.h>
#include "wb_core.h"

// ------------------------------------------------------------------ pins (ESP32 DevKit defaults)
#define PIN_SDA      21
#define PIN_SCL      22
#define PIN_PWM      25          // -> 33k -> Vset node (10k + 10 uF to GND) -> LM358 +IN

// ------------------------------------------------------------------ hardware constants (docs/03)
#define PWM_FREQ     10000
#define PWM_BITS     12
#define R_LOAD       1.0f        // electronic load shunt (ohm); measure yours and update
#define VSET_MAX     0.767f      // V at 100 % duty = 3.3 * 10k / (33k + 10k); measure and update
#define R_INA_IN     0.100f      // shunt on INA226 #1 module; calibrate (docs/04)
#define R_INA_OUT    0.100f      // shunt on INA226 #2 module; calibrate (docs/04)
#define ADDR_IN      0x40        // INA226 #1: A0 = A1 = GND
#define ADDR_OUT     0x41        // INA226 #2: A0 = VS

#define SETTLE_MS    1000        // RC filter settles in 5 tau ~ 0.4 s, plus thermal settling
#define N_AVG        8
#define GUARD_MS     40          // time between two safety checks; one INA226 result takes ~35 ms
#define HOLD_MS      120000UL    // `set` switches off after this time without a command
#define VOUT_MIN     1.0f        // V; below this there is no regulator to test and no collapse to detect
#define FW_ID        "# watt-bench fw 0.2  INA226 in:%s out:%s\n"

static const wb_limits LIMITS = { 0.76f, 0.80f, 3.0f, 0.90f };

// Why a wait or a measurement ended early
enum Halt { RUN = 0, USER_STOP, READ_FAILED, LIMIT };
static unsigned last_flags = 0;

static bool holding = false;                 // load switched on by `set`
static unsigned long hold_since = 0;
static float hold_ref = 0.0f;

// ------------------------------------------------------------------ INA226 over I2C
static bool ina_write(uint8_t addr, uint8_t reg, uint16_t v)
{
    Wire.beginTransmission(addr);
    Wire.write(reg);
    Wire.write((uint8_t)(v >> 8));
    Wire.write((uint8_t)(v & 0xFF));
    return Wire.endTransmission() == 0;
}

static bool ina_read(uint8_t addr, uint8_t reg, uint16_t *out)
{
    Wire.beginTransmission(addr);
    Wire.write(reg);
    if (Wire.endTransmission(false) != 0) return false;
    if (Wire.requestFrom((int)addr, 2) != 2) return false;
    const uint16_t hi = Wire.read();       // two statements: C++ does not fix the order inside one expression
    const uint16_t lo = Wire.read();
    *out = (uint16_t)((hi << 8) | lo);
    return true;
}

static bool ina_init(uint8_t addr)
{
    uint16_t id = 0;
    if (!ina_read(addr, 0xFE, &id) || id != 0x5449) return false;   // "TI"
    // AVG = 16, VBUSCT = VSHCT = 1.1 ms, continuous shunt + bus: 0x4527
    return ina_write(addr, 0x00, 0x4527);
}

static bool ina_measure(uint8_t addr, float r_shunt, float *v, float *i)
{
    uint16_t sh, bus;
    if (!ina_read(addr, 0x01, &sh) || !ina_read(addr, 0x02, &bus)) return false;
    *i = wb_shunt_current((int16_t)sh, r_shunt);
    *v = wb_bus_voltage(bus);
    return true;
}

// ------------------------------------------------------------------ load control
// LEDC API changed in Arduino-ESP32 core 3.0: pin-based instead of channel-based.
#if ESP_ARDUINO_VERSION_MAJOR >= 3
static void pwm_begin() { ledcAttach(PIN_PWM, PWM_FREQ, PWM_BITS); }
static void load_set_duty(uint32_t duty) { ledcWrite(PIN_PWM, duty); }
#else
#define PWM_CH 0
static void pwm_begin() { ledcSetup(PWM_CH, PWM_FREQ, PWM_BITS); ledcAttachPin(PIN_PWM, PWM_CH); }
static void load_set_duty(uint32_t duty) { ledcWrite(PWM_CH, duty); }
#endif
static void load_off() { load_set_duty(0); holding = false; }

static bool read_once(wb_point *p)
{
    float vi, ii, vo, io;
    if (!ina_measure(ADDR_IN, R_INA_IN, &vi, &ii) || !ina_measure(ADDR_OUT, R_INA_OUT, &vo, &io)) return false;
    *p = wb_make_point(vi, ii, vo, io, R_LOAD);
    return true;
}

static bool user_stop()
{
    if (!Serial.available()) return false;
    String s = Serial.readStringUntil('\n');
    s.trim();
    return s == "stop";
}

/* One safety check. Switches the load off itself, so no caller can forget it. */
static Halt guard(float vout_ref, wb_point *p)
{
    if (!read_once(p)) { load_off(); return READ_FAILED; }
    last_flags = wb_check(p, &LIMITS, vout_ref);
    if (last_flags != WB_OK) { load_off(); return LIMIT; }
    if (user_stop()) { load_off(); return USER_STOP; }
    return RUN;
}

static Halt wait_guarded(unsigned long ms, float vout_ref)
{
    const unsigned long t0 = millis();
    while (millis() - t0 < ms) {
        wb_point p;
        Halt h = guard(vout_ref, &p);
        if (h != RUN) return h;
        delay(GUARD_MS);
    }
    return RUN;
}

static Halt measure(wb_point *mean, float vout_ref)
{
    float vi = 0, ii = 0, vo = 0, io = 0;
    for (int k = 0; k < N_AVG; k++) {
        wb_point p;
        Halt h = guard(vout_ref, &p);
        if (h != RUN) { *mean = p; return h; }
        vi += p.vin; ii += p.iin; vo += p.vout; io += p.iout;
        delay(GUARD_MS);
    }
    *mean = wb_make_point(vi / N_AVG, ii / N_AVG, vo / N_AVG, io / N_AVG, R_LOAD);
    return RUN;
}

static void report(Halt h)
{
    if (h == READ_FAILED)    Serial.println("# ERROR: INA226 read failed, load off");
    else if (h == LIMIT)     Serial.printf("# STOP: safety flags 0x%x, load off\n", last_flags);
    else if (h == USER_STOP) Serial.println("# STOP: by user, load off");
}

static void print_csv(unsigned long t, const char *dut, int step, float i_t, const wb_point *p, unsigned f)
{
    Serial.printf("%lu,%s,%d,%.5f,%.4f,%.5f,%.4f,%.5f,%.5f,%.5f,%.5f,%.5f,%u\n",
                  t, dut, step, i_t, p->vin, p->iin, p->vout, p->iout,
                  p->pin, p->pout, p->eff, p->pfet, f);
}

static void sweep(const char *dut, float i_max, int steps)
{
    Serial.println("t_ms,dut,step,i_target_a,vin_v,iin_a,vout_v,iout_a,pin_w,pout_w,eff,pfet_w,flags");
    const unsigned long t0 = millis();
    float vout_ref = 0.0f;                    // 0 = no reference yet, collapse is not checked
    for (int k = 0; k < steps; k++) {
        const float i_t = i_max * k / (steps - 1);
        load_set_duty(wb_duty_for_current(i_t, R_LOAD, VSET_MAX, PWM_BITS));
        Halt h = wait_guarded(SETTLE_MS, vout_ref);
        if (h != RUN) { report(h); return; }
        wb_point p;
        h = measure(&p, vout_ref);
        if (h != RUN && h != LIMIT) { report(h); return; }
        // a point that tripped a limit is printed with its flags, so the CSV says why it ends here
        print_csv(millis() - t0, dut, k, i_t, &p, h == LIMIT ? last_flags : WB_OK);
        if (h != RUN) { report(h); return; }
        if (k == 0) {
            if (p.vout < VOUT_MIN) { load_off(); Serial.println("# STOP: no output voltage, load off"); return; }
            vout_ref = p.vout;
        }
    }
    load_off();
    Serial.println("# DONE, load off");
}

static void print_id()
{
    uint16_t x;
    const bool a = ina_read(ADDR_IN, 0xFE, &x), b = ina_read(ADDR_OUT, 0xFE, &x);
    Serial.printf(FW_ID, a ? "ok" : "MISSING", b ? "ok" : "MISSING");
    Serial.printf("# cal R_LOAD=%.4f VSET_MAX=%.4f R_INA_IN=%.5f R_INA_OUT=%.5f\n",
                  R_LOAD, VSET_MAX, R_INA_IN, R_INA_OUT);
}

// ------------------------------------------------------------------ setup / loop
void setup()
{
    Serial.begin(115200);
    Serial.setTimeout(50);                    // half a line must not block the safety checks for a second
    pwm_begin();
    load_off();
    Wire.begin(PIN_SDA, PIN_SCL, 400000);
    const bool a = ina_init(ADDR_IN), b = ina_init(ADDR_OUT);
    Serial.printf(FW_ID, a ? "ok" : "MISSING", b ? "ok" : "MISSING");
}

/* The load stays on between commands only here, so this is where it is watched. */
static void watch_hold()
{
    wb_point p;
    if (!read_once(&p)) { load_off(); report(READ_FAILED); return; }
    last_flags = wb_check(&p, &LIMITS, hold_ref);
    if (last_flags != WB_OK) { load_off(); report(LIMIT); return; }
    if (millis() - hold_since > HOLD_MS) { load_off(); Serial.println("# STOP: no command for too long, load off"); }
}

void loop()
{
    if (!Serial.available()) {
        if (holding) watch_hold();
        delay(holding ? GUARD_MS : 10);
        return;
    }
    String line = Serial.readStringUntil('\n');
    line.trim();
    hold_since = millis();
    char dut[16];
    int ma = 0, steps = 0;

    if (line == "id") {
        print_id();
    } else if (line == "read") {
        wb_point p;
        const Halt h = measure(&p, holding ? hold_ref : 0.0f);
        if (h == RUN || h == LIMIT) print_csv(0, "read", 0, 0, &p, h == LIMIT ? last_flags : WB_OK);
        report(h);
    } else if (sscanf(line.c_str(), "set %d", &ma) == 1) {
        const float i = ma / 1000.0f;
        if (ma < 0 || i > LIMITS.i_max) { Serial.println("# refused: outside 0..i_max"); return; }
        if (ma == 0) { load_off(); Serial.println("# load off"); return; }
        wb_point p;
        if (!read_once(&p)) { load_off(); report(READ_FAILED); return; }     // blind: do not switch on
        if (!holding) hold_ref = p.vout >= VOUT_MIN ? p.vout : 0.0f;
        holding = true;
        load_set_duty(wb_duty_for_current(i, R_LOAD, VSET_MAX, PWM_BITS));
        Serial.printf("# load set to %d mA (open loop), off after %lu s without a command\n", ma, HOLD_MS / 1000UL);
    } else if (sscanf(line.c_str(), "sweep %15s %d %d", dut, &ma, &steps) == 3) {
        const float i = ma / 1000.0f;
        if (ma <= 0 || i > LIMITS.i_max || steps < 2 || steps > 200) { Serial.println("# refused: check imax / steps"); return; }
        load_off();
        sweep(dut, i, steps);
    } else if (line == "stop") {
        load_off();
        Serial.println("# load off");
    } else if (line.length()) {
        Serial.println("# commands: id | read | set <mA> | sweep <dut> <imax_mA> <steps> | stop");
    }
}
