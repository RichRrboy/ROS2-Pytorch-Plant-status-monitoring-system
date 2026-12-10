#!/usr/bin/env python3
"""
ros_thread.py —— ROS2 后台线程
订阅 /sensors /plant_state /plant_image/compressed /led_state /pump_state
发布 /control_command
"""
import threading
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
from sensor_msgs.msg import CompressedImage

from PyQt5.QtCore import QObject, pyqtSignal
import numpy as np
import cv2

from smart_plant_msgs.msg import SensorData, ControlCommand


class RosSignals(QObject):
    sensors_updated = pyqtSignal(float, float, float, float)
    plant_state_updated = pyqtSignal(str)
    image_updated = pyqtSignal(object)
    led_updated = pyqtSignal(bool)
    pump_updated = pyqtSignal(bool)
    log_message = pyqtSignal(str)


class RosThread(threading.Thread):
    def __init__(self, signals: RosSignals):
        super().__init__(daemon=True)
        self.signals = signals
        self.node = None
        self.running = True
        self.frame_count = 0
        self.last_fps_time = time.time()
        self.fps = 0.0

    def run(self):
        rclpy.init()
        self.node = Node('qt_gui')

        self.node.create_subscription(SensorData, '/sensors', self.on_sensors, 10)
        self.node.create_subscription(String, '/plant_state', self.on_plant_state, 10)
        self.node.create_subscription(
            CompressedImage, '/plant_image/compressed', self.on_image, 10)
        self.node.create_subscription(Bool, '/led_state', self.on_led, 10)
        self.node.create_subscription(Bool, '/pump_state', self.on_pump, 10)

        self.pub_control = self.node.create_publisher(
            ControlCommand, '/control_command', 10)

        self.signals.log_message.emit("ROS2 线程已启动")
        print("[ROS] 线程已启动", flush=True)

        while rclpy.ok() and self.running:
            rclpy.spin_once(self.node, timeout_sec=0.1)

        self.node.destroy_node()
        rclpy.shutdown()

    def on_sensors(self, msg: SensorData):
        self.signals.sensors_updated.emit(
            float(msg.temperature), float(msg.humidity),
            float(msg.soil_moisture), float(msg.light_level))

    def on_plant_state(self, msg: String):
        self.signals.plant_state_updated.emit(msg.data)

    def on_image(self, msg: CompressedImage):
        try:
            img = cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                self.signals.image_updated.emit(img)
                self.frame_count += 1
                now = time.time()
                if now - self.last_fps_time >= 1.0:
                    self.fps = self.frame_count / (now - self.last_fps_time)
                    self.frame_count = 0
                    self.last_fps_time = now
        except Exception as e:
            print(f"[ROS] 图像解码失败: {e}", flush=True)

    def on_led(self, msg: Bool):
        self.signals.led_updated.emit(bool(msg.data))

    def on_pump(self, msg: Bool):
        self.signals.pump_updated.emit(bool(msg.data))

    def send_control(self, target: str, enable: bool, source: str = "qt"):
        if self.node is None:
            return
        msg = ControlCommand()
        msg.stamp = self.node.get_clock().now().to_msg()
        msg.target = target
        msg.enable = enable
        msg.source = source
        self.pub_control.publish(msg)
        print(f"[ROS] 发送控制: {target}={'开' if enable else '关'}", flush=True)

    def stop(self):
        self.running = False
