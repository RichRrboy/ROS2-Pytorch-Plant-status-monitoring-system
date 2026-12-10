#!/usr/bin/env python3
import time
try:
    import gpiod
    HAS_GPIOD = True
except ImportError:
    HAS_GPIOD = False

class GpioLED:
    def __init__(self, chip_name="gpiochip3", line_num=8):
        if not HAS_GPIOD: raise RuntimeError("gpiod 未安装")
        self.chip = gpiod.Chip(chip_name)
        self.line = self.chip.get_line(line_num)
        self.line.request(consumer="smart_plant_led", type=gpiod.LINE_REQ_DIR_OUT)
        self.state = False
        self.line.set_value(0)

    def on(self):
        if not self.state:
            self.line.set_value(1); self.state = True
            print("💡 [LED] 补光灯 开")

    def off(self):
        if self.state:
            self.line.set_value(0); self.state = False
            print("💡 [LED] 补光灯 关")

    def set(self, on): self.on() if on else self.off()

    def cleanup(self):
        try:
            self.line.set_value(0); self.line.release()
        except: pass

class SimulatedPump:
    def __init__(self): self.state = False
    def on(self):
        if not self.state: self.state = True; print("💧 [模拟水泵] 开")
    def off(self):
        if self.state: self.state = False; print("💧 [模拟水泵] 关")
    def set(self, on): self.on() if on else self.off()
    def cleanup(self): pass
