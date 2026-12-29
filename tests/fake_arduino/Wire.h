#pragma once
#include <cstdint>
struct FakeWire {
    void begin(int, int, int) {}
    void beginTransmission(uint8_t a);
    void write(uint8_t b);
    int endTransmission(bool stop = true);
    int requestFrom(int addr, int n);
    int read();
};
extern FakeWire Wire;
