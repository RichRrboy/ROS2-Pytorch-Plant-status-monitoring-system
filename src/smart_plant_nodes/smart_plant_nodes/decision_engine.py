#!/usr/bin/env python3
import json, time, os, sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mock_data import MockDataGenerator

class DecisionEngine:
    def __init__(self, config):
        self.cfg = config["decision"]
        self.last_light_state = False

    def in_light_time_window(self):
        tw = self.cfg["light"].get("time_window", {})
        if not tw.get("enabled", False): return True
        now = datetime.now()
        start, end = tw.get("start_hour", 7), tw.get("end_hour", 18)
        if start <= end: return start <= now.hour < end
        return now.hour >= start or now.hour < end

    def decide_light(self, light_level):
        th = self.cfg["light"]["threshold_lux"]
        hys = self.cfg["light"]["hysteresis_lux"]
        if not self.in_light_time_window():
            self.last_light_state = False
            return False
        if not self.last_light_state:
            if light_level < th: self.last_light_state = True
        else:
            if light_level > th + hys: self.last_light_state = False
        return self.last_light_state

    def decide_water(self, soil, temp, plant_state):
        w = self.cfg["water"]
        if soil < w["soil_threshold_critical"]: return True
        if soil < w["soil_threshold"] and temp > w["high_temp"]: return True
        if soil < w["soil_threshold"] and plant_state == "wilting": return True
        return False

    def decide(self, data):
        in_window = self.in_light_time_window()
        return {
            "timestamp": data["timestamp"],
            "in_light_window": in_window,
            "need_light": self.decide_light(data["light_level"]),
            "need_water": self.decide_water(data["soil_moisture"], data["temperature"], data["plant_state"]),
        }
