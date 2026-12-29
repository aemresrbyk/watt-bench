/* The simulated bench: supply 12 V, regulator 5 V, load with the 77 ms RC filter, two INA226.
 *
 *   bench <run_ms> [<at_ms> <event>]...
 *
 * Events: a line for the serial port, or !over (load current jumps to 0.9 A), !collapse (output falls to
 * 3 V), !dead (I2C stops answering), !noout (no output voltage), !swapped (IN+ and IN- of meter 2). After every change of the load the
 * program prints "@<ms> duty=<n>", so a test can see when the load really went off. */
#include <cmath>
#include <cstdlib>
#include <vector>
#include "../../firmware/watt_bench/watt_bench.ino"

FakeSerial Serial;
FakeWire Wire;
static unsigned long now_ms = 0;
static uint32_t duty_now = 0;
static double i_load = 0;
static bool over = false, collapse = false, dead = false, noout = false, swapped = false;
struct Event { unsigned long at; std::string what; };
static std::vector<Event> events;

unsigned long millis() { return now_ms; }
void delay(unsigned long ms)
{
    while (ms--) {
        now_ms++;
        i_load += (duty_now / 4095.0 * 0.767 - i_load) / 77.0;
        while (!events.empty() && events[0].at <= now_ms) {
            const std::string e = events[0].what;
            events.erase(events.begin());
            if (e == "!over") over = true;
            else if (e == "!collapse") collapse = true;
            else if (e == "!dead") dead = true;
            else if (e == "!noout") noout = true;
            else if (e == "!swapped") swapped = true;
            else Serial.in += e + "\n";
        }
    }
}
bool ledcAttach(int, int, int) { return true; }
void ledcWrite(int, uint32_t d)
{
    if (d != duty_now) printf("@%lu duty=%u\n", now_ms, d);
    duty_now = d;
}

static uint8_t addr_, reg_, buf_[2];
static int nread_ = 0, nwrite_ = 0;
void FakeWire::beginTransmission(uint8_t a) { addr_ = a; nwrite_ = 0; }
void FakeWire::write(uint8_t b) { if (nwrite_++ == 0) reg_ = b; }
int FakeWire::endTransmission(bool) { return dead ? 2 : 0; }
int FakeWire::requestFrom(int a, int n)
{
    if (dead) return 0;
    const double iout = over && duty_now ? 0.9 : i_load, vout = noout ? 0.0 : collapse ? 3.0 : 5.0 - 0.05 * iout;
    const double iin = 0.004 + vout * iout / 0.82 / 12.0;
    const bool in = a == 0x40;
    long v = 0;
    if (reg_ == 0xFE) v = 0x5449;
    else if (reg_ == 0x01) v = lround((in ? iin : swapped ? -iout : iout) * 0.1 / 2.5e-6);
    else if (reg_ == 0x02) v = lround((in ? 12.0 : vout) / 1.25e-3);
    if (reg_ == 0x01) v = v > 32767 ? 32767 : v < -32768 ? -32768 : v;      // the real chip saturates
    buf_[0] = (uint8_t)(v >> 8);
    buf_[1] = (uint8_t)v;
    nread_ = 0;
    return n;
}
int FakeWire::read() { return buf_[nread_++ & 1]; }

int main(int argc, char **argv)
{
    const unsigned long until = strtoul(argv[1], nullptr, 10);
    for (int k = 2; k + 1 < argc; k += 2) events.push_back({strtoul(argv[k], nullptr, 10), argv[k + 1]});
    setup();
    while (now_ms < until) loop();
    printf("@%lu duty=%u end\n", now_ms, duty_now);
}
