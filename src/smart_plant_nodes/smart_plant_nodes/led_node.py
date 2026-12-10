#!/usr/bin/env python3
"""
led_node —— 订阅 /need_light 和 /control_command，控制 LED(GPIO3_B0)
发布 /led_state (std_msgs/Bool)
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from smart_plant_msgs.msg import ControlCommand

import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from actuator import GpioLED


class LedNode(Node):
    def __init__(self):
        super().__init__('led_node')

        self.led = GpioLED("gpiochip3", 8)
        self.manual_override = False
        self.manual_until = 0.0

        self.sub_auto = self.create_subscription(Bool, '/need_light', self.on_need_light, 10)
        self.sub_manual = self.create_subscription(
            ControlCommand, '/control_command', self.on_control, 10)

        # 只发布 LED 状态
        self.pub_state = self.create_publisher(Bool, '/led_state', 10)

        # 定时发布当前状态（保证 Qt 能同步）
        self.create_timer(2.0, self.publish_state)

        self.get_logger().info("led_node 已启动 (GPIO3_B0)")
        # 启动时立即发布一次
        self.publish_state()

    def publish_state(self):
        self.pub_state.publish(Bool(data=bool(self.led.state)))

    def on_control(self, msg: ControlCommand):
        if msg.target != 'led':
            return
        self.get_logger().info(f"手动命令: led={'开' if msg.enable else '关'} (来源={msg.source})")
        if msg.enable:
            self.led.on()
        else:
            self.led.off()
        self.manual_override = True
        self.manual_until = time.time() + 60.0
        self.publish_state()

    def on_need_light(self, msg: Bool):
        now = time.time()
        if self.manual_override and now < self.manual_until:
            return
        self.manual_override = False

        if msg.data and not self.led.state:
            self.led.on()
            self.publish_state()
        elif not msg.data and self.led.state:
            self.led.off()
            self.publish_state()


def main(args=None):
    rclpy.init(args=args)
    node = LedNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.led.cleanup()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
