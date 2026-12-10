#!/usr/bin/env python3
import random, time, json
from datetime import datetime

class MockDataGenerator:
    def __init__(self, seed=None):
        if seed is not None: random.seed(seed)
    def generate(self):
        return {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "temperature": round(random.uniform(20.0, 32.0), 1),
            "humidity": round(random.uniform(40.0, 80.0), 1),
            "soil_moisture": round(random.uniform(15.0, 80.0), 1),
            "light_level": round(random.uniform(50, 1200), 0),
            "plant_state": random.choices(["healthy","wilting","yellowing","unknown"], weights=[0.6,0.2,0.15,0.05])[0],
        }

if __name__ == "__main__":
    gen = MockDataGenerator()
    while True:
        print(json.dumps(gen.generate(), ensure_ascii=False))
        time.sleep(1)
