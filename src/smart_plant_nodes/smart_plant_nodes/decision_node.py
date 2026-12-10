#!/usr/bin/env python3
"""
decision_node —— 订阅 /sensors 和 /plant_state，发布 /need_light 和 /need_water
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
from smart_plant_msgs.msg import SensorData

import os
import sys
import json
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decision_engine import DecisionEngine

CONFIG_PATH = "/home/elf/smart_plant/config/config.json"
PLANT_STATE_TIMEOUT = 10.0   # 超过 10 秒没收到 AI 状态就用 unknown


class DecisionNode(Node):
    def __init__(self):
        super().__init__('decision_node')

        with open(CONFIG_PATH) as f:
            cfg = json.load(f)
        self.engine = DecisionEngine(cfg)

        self.pub_light = self.create_publisher(Bool, '/need_light', 10)
        self.pub_water = self.create_publisher(Bool, '/need_water', 10)

        self.sub_sensors = self.create_subscription(
            SensorData, '/sensors', self.on_sensors, 10)
        self.sub_plant = self.create_subscription(
            String, '/plant_state', self.on_plant_state, 10)

        # AI 状态缓存
        self.plant_state = "unknown"
        self.plant_state_time = 0.0

        self.get_logger().info("decision_node 已启动，订阅 /sensors + /plant_state")

    def on_plant_state(self, msg: String):
        self.plant_state = msg.data
        self.plant_state_time = time.time()
        self.get_logger().info(f"AI 状态更新: {self.plant_state}")

    def on_sensors(self, msg: SensorData):
        # AI 状态超时则退回 unknown
        if time.time() - self.plant_state_time > PLANT_STATE_TIMEOUT:
            plant_state = "unknown"
        else:
            plant_state = self.plant_state

        data = {
            "timestamp": "now",
            "temperature": msg.temperature,
            "humidity": msg.humidity,
            "soil_moisture": msg.soil_moisture,
            "light_level": msg.light_level,
            "plant_state": plant_state,
        }
        d = self.engine.decide(data)

        self.pub_light.publish(Bool(data=bool(d["need_light"])))
        self.pub_water.publish(Bool(data=bool(d["need_water"])))

        self.get_logger().info(
            f"决策: 光照={msg.light_level:.0f}lux 土壤={msg.soil_moisture:.0f}% "
            f"植物={plant_state} "
            f"→ LED={'开' if d['need_light'] else '关'} 水泵={'开' if d['need_water'] else '关'}"
        )


def main(args=None):
    rclpy.init(args=args)
    node = DecisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
