/* Just enough Arduino to run watt_bench.ino on the laptop, with a simulated bench behind it. Tests only. */
#pragma once
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

struct String {
    std::string s;
    void trim() { while (!s.empty() && isspace((unsigned char)s.back())) s.pop_back(); }
    bool operator==(const char *o) const { return s == o; }
    const char *c_str() const { return s.c_str(); }
    size_t length() const { return s.size(); }
};

struct FakeSerial {
    std::string in;
    void begin(long) {}
    void setTimeout(long) {}
    int available() { return (int)in.size(); }
    String readStringUntil(char end)
    {
        size_t n = in.find(end);
        String r{in.substr(0, n)};
        in = n == std::string::npos ? "" : in.substr(n + 1);
        return r;
    }
    void println(const char *t) { printf("%s\n", t); }
    void printf(const char *f, ...) __attribute__((format(printf, 2, 3)))
    {
        va_list a;
        va_start(a, f);
        vprintf(f, a);
        va_end(a);
    }
};
extern FakeSerial Serial;
unsigned long millis();
void delay(unsigned long ms);
bool ledcAttach(int pin, int freq, int bits);
void ledcWrite(int pin, uint32_t duty);
