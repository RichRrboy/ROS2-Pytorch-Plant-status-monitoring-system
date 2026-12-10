#!/usr/bin/env python3
"""
sensor_node —— 读 FC28 + GY-30 + DHT11，发布 /sensors
"""
import rclpy
from rclpy.node import Node
from builtin_interfaces.msg import Time
from smart_plant_msgs.msg import SensorData

import os
import sys
import time

# 让同目录的模块能被 import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gy30 import GY30
from fc28 import read_soil_moisture
from sensor_dht11 import read_dht11


class SensorNode(Node):
    def __init__(self):
        super().__init__('sensor_node')

        # 发布者
        self.pub = self.create_publisher(SensorData, '/sensors', 10)

        # 初始化 GY-30
        try:
            self.light_sensor = GY30(i2c_bus=4, addr=0x23)
            self.get_logger().info("GY-30 光照传感器已连接")
        except Exception as e:
            self.light_sensor = None
            self.get_logger().error(f"GY-30 初始化失败: {e}")

        # 定时器：每 2 秒采集一次
        self.timer = self.create_timer(2.0, self.timer_callback)

        # 防止 DHT11 读太频繁（至少间隔 2 秒）
        self.last_dht_time = 0.0
        self.cached_temp = 25.0
        self.cached_humid = 50.0

        self.get_logger().info("sensor_node 已启动，发布话题 /sensors")

    def timer_callback(self):
        msg = SensorData()

        # 时间戳
        now = self.get_clock().now().to_msg()
        msg.stamp = now

        # 1. 光照（GY-30）
        if self.light_sensor:
            try:
                msg.light_level = float(self.light_sensor.read_lux())
            except Exception as e:
                self.get_logger().warn(f"光照读取失败: {e}")
                msg.light_level = 0.0
        else:
            msg.light_level = 0.0

        # 2. 土壤湿度（FC28）
        try:
            moisture, adc = read_soil_moisture()
            msg.soil_moisture = float(moisture)
            msg.soil_adc_raw = float(adc)
        except Exception as e:
            self.get_logger().warn(f"土壤读取失败: {e}")
            msg.soil_moisture = 0.0
            msg.soil_adc_raw = 0.0

        # 3. 温湿度（DHT11，节流到 2 秒一次）
        now_t = time.time()
        if now_t - self.last_dht_time >= 2.0:
            dht = read_dht11()
            if dht:
                self.cached_temp, self.cached_humid = dht
                self.last_dht_time = now_t
        msg.temperature = float(self.cached_temp)
        msg.humidity = float(self.cached_humid)

        # 4. 植物状态（先占位，后面由 AI 节点发布）
        msg.plant_state = "unknown"

        self.pub.publish(msg)
        self.get_logger().info(
            f"发布: 温度={msg.temperature:.1f}°C 湿度={msg.humidity:.1f}% "
            f"土壤={msg.soil_moisture:.1f}% 光照={msg.light_level:.1f}lux"
        )


def main(args=None):
    rclpy.init(args=args)
    node = SensorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
