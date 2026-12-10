#!/usr/bin/env python3
import subprocess

DHT11_BIN = "/home/elf/smart_plant/src/dht11_read"

def read_dht11():
    try:
        r = subprocess.run([DHT11_BIN], capture_output=True, text=True, timeout=5)
        out = r.stdout.strip()
        if out.startswith("OK "):
            parts = out.split()
            return float(parts[1]), float(parts[2])
        return None
    except Exception as e:
        print(f"DHT11 读取异常: {e}")
        return None
