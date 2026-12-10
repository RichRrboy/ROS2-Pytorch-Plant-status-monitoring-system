#!/usr/bin/env python3
"""
pump_node —— 订阅 /need_water 和 /control_command，控制水泵(GPIO3_C2)
发布 /pump_state (std_msgs/Bool)
含安全保护：单次最多连续运行 MAX_ON_SECONDS 秒
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
from smart_plant_msgs.msg import ControlCommand

import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pump import GpioPump

MAX_ON_SECONDS = 60.0


class PumpNode(Node):
    def __init__(self):
        super().__init__('pump_node')

        self.pump = GpioPump("gpiochip3", 18)
        self.on_since = None
        self.manual_override = False
        self.manual_until = 0.0

        self.sub_auto = self.create_subscription(Bool, '/need_water', self.on_need_water, 10)
        self.sub_manual = self.create_subscription(
            ControlCommand, '/control_command', self.on_control, 10)

        # 只发布水泵状态
        self.pub_state = self.create_publisher(Bool, '/pump_state', 10)

        self.create_timer(1.0, self.watchdog)
        self.create_timer(2.0, self.publish_state)

        self.get_logger().info(f"pump_node 已启动 (GPIO3_C2)，上限 {MAX_ON_SECONDS}s")
        self.publish_state()

    def publish_state(self):
        self.pub_state.publish(Bool(data=bool(self.pump.state)))

    def on_control(self, msg: ControlCommand):
        if msg.target != 'pump':
            return
        self.get_logger().info(f"手动命令: pump={'开' if msg.enable else '关'} (来源={msg.source})")
        if msg.enable:
            self.pump.on()
            self.on_since = time.time()
        else:
            self.pump.off()
            self.on_since = None
        self.manual_override = True
        self.manual_until = time.time() + 60.0
        self.publish_state()

    def on_need_water(self, msg: Bool):
        now = time.time()
        if self.manual_override and now < self.manual_until:
            return
        self.manual_override = False

        if msg.data and not self.pump.state:
            self.pump.on()
            self.on_since = now
            self.publish_state()
        elif not msg.data and self.pump.state:
            self.pump.off()
            self.on_since = None
            self.publish_state()

    def watchdog(self):
        if self.pump.state and self.on_since and (time.time() - self.on_since) > MAX_ON_SECONDS:
            self.get_logger().warn(f"水泵超时 {MAX_ON_SECONDS}s，强制关闭")
            self.pump.off()
            self.on_since = None
            self.publish_state()


def main(args=None):
    rclpy.init(args=args)
    node = PumpNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.pump.cleanup()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
