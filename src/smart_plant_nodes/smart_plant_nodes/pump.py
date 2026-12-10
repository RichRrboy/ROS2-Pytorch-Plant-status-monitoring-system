#!/usr/bin/env python3
"""水泵控制（继电器 GPIO3_C2 = gpiochip3 line 18，高电平触发）"""
import gpiod
import time


class GpioPump:
    def __init__(self, chip_name="gpiochip3", line_num=18):
        self.chip = gpiod.Chip(chip_name)
        self.line = self.chip.get_line(line_num)
        self.line.request(consumer="smart_plant_pump", type=gpiod.LINE_REQ_DIR_OUT)
        self.state = False
        self.line.set_value(0)   # 初始关闭
        self.on_since = None

    def on(self):
        if not self.state:
            self.line.set_value(1)
            self.state = True
            self.on_since = time.time()
            print("💧 [水泵] 开")

    def off(self):
        if self.state:
            self.line.set_value(0)
            self.state = False
            self.on_since = None
            print("💧 [水泵] 关")

    def set(self, on):
        self.on() if on else self.off()

    def cleanup(self):
        try:
            self.line.set_value(0)
            self.line.release()
        except Exception:
            pass


if __name__ == "__main__":
    p = GpioPump()
    print("测试水泵（3 秒开/关循环）")
    try:
        for i in range(3):
            p.on(); time.sleep(2)
            p.off(); time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        p.cleanup()
