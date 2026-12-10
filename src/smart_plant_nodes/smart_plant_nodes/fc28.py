#!/usr/bin/env python3
"""
FC28 土壤湿度传感器（SARADC VIN6 = in_voltage6_raw）
- 12 位 ADC（0~4095）
- 干燥：~4095，插水：~3100
- 多次采样取平均，消除噪声
"""
import time

ADC_BASE = "/sys/bus/iio/devices/iio:device0"
CHANNEL = 6

# 标定参数（根据实测调整）
ADC_DRY = 4095    # 完全干燥
ADC_WET = 2700    # 完全泡水（实测）

SAMPLES = 10      # 每次读 10 次取平均


def read_adc_raw(channel=CHANNEL):
    """读单次 ADC 原始值"""
    path = f"{ADC_BASE}/in_voltage{channel}_raw"
    with open(path) as f:
        return int(f.read().strip())


def read_adc_avg(channel=CHANNEL, samples=SAMPLES):
    """读多次取平均（消除噪声）"""
    vals = [read_adc_raw(channel) for _ in range(samples)]
    return sum(vals) / len(vals)


def adc_to_moisture(adc_value, adc_dry=ADC_DRY, adc_wet=ADC_WET):
    """ADC 值 → 湿度百分比（0~100%）"""
    if adc_value >= adc_dry:
        return 0.0
    if adc_value <= adc_wet:
        return 100.0
    moisture = (adc_dry - adc_value) / (adc_dry - adc_wet) * 100.0
    return round(max(0.0, min(100.0, moisture)), 1)


def read_soil_moisture():
    """返回 (湿度百分比, 原始ADC值)"""
    raw = read_adc_avg()
    moisture = adc_to_moisture(raw)
    return moisture, raw


if __name__ == "__main__":
    print("FC28 土壤湿度传感器（ch6）")
    print(f"标定: 干={ADC_DRY}, 湿={ADC_WET}")
    print("=" * 50)
    try:
        while True:
            m, raw = read_soil_moisture()
            print(f"土壤湿度: {m:5.1f}%  (ADC={raw:.0f})")
            time.sleep(2)
    except KeyboardInterrupt:
        print("\n停止")
