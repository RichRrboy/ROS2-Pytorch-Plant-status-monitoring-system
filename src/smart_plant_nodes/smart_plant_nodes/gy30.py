#!/usr/bin/env python3
import time
try:
    import smbus2
except ImportError:
    import smbus as smbus2

class GY30:
    POWER_ON = 0x01
    ONE_TIME_H_RES = 0x20
    def __init__(self, i2c_bus=4, addr=0x23):
        self.bus = smbus2.SMBus(i2c_bus)
        self.addr = addr
        self.bus.write_byte(self.addr, self.POWER_ON)
        time.sleep(0.01)

    def read_lux(self):
        self.bus.write_byte(self.addr, self.ONE_TIME_H_RES)
        time.sleep(0.18)
        data = self.bus.read_i2c_block_data(self.addr, 0, 2)
        return round(((data[0] << 8) | data[1]) / 1.2, 1)

if __name__ == "__main__":
    s = GY30()
    while True:
        print(f"光照 = {s.read_lux():.1f} lux")
        time.sleep(1)
