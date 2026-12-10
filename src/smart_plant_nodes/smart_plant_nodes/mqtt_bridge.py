#!/usr/bin/env python3
"""
mqtt_bridge v6 —— 保证可用版
策略：每 15 秒无条件重建一次连接（重建后立刻重新订阅）
用途：绕过 NAT 静默断连；代价是每 15 秒有 1~2 秒空白
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String

import json
import time
import traceback
import paho.mqtt.client as mqtt

from smart_plant_msgs.msg import SensorData, ControlCommand

MQTT_HOST = "bemfa.com"
MQTT_PORT = 9501
MQTT_UID = "输入自己的密钥"  # 例如 "1234567890abcdef"
MQTT_TOPIC = "PlantDataControl"
KEEPALIVE = 30
REBUILD_SEC = 45.0      # 每 15 秒强制重建


class MqttBridge(Node):
    def __init__(self):
        super().__init__('mqtt_bridge')

        self.temp = self.humid = self.soil = self.light = 0.0
        self.plant_state = "unknown"
        self.led = self.pump = False

        self.client = None
        self.connected = False
        self.born = 0.0
        self.rebuild_count = 0

        self.create_subscription(SensorData, '/sensors', self.on_sensors, 10)
        self.create_subscription(String, '/plant_state', self.on_plant, 10)
        self.create_subscription(Bool, '/led_state', self.on_led, 10)
        self.create_subscription(Bool, '/pump_state', self.on_pump, 10)
        self.pub_control = self.create_publisher(ControlCommand, '/control_command', 10)

        self.rebuild("首次")

        self.create_timer(2.0, self.publish_data)
        self.create_timer(1.0, self.ticker)
        self.get_logger().info(f"mqtt_bridge 已启动（v6，每 {REBUILD_SEC}s 重建）")

    # ---------------- 连接 ----------------
    def _new_client(self):
        try:
            c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, MQTT_UID)
        except (AttributeError, TypeError):
            c = mqtt.Client(MQTT_UID)
        c.username_pw_set(MQTT_UID, MQTT_UID)
        c.on_connect = self.on_connect
        c.on_message = self.on_message
        c.on_disconnect = self.on_disconnect
        return c

    def rebuild(self, why=""):
        self.connected = False
        if self.client is not None:
            try:
                self.client.loop_stop()
            except Exception:
                pass
            try:
                self.client.disconnect()
            except Exception:
                pass

        try:
            self.client = self._new_client()
            self.rebuild_count += 1
            self.get_logger().info(f"[重建#{self.rebuild_count}] {why}")
            self.client.connect(MQTT_HOST, MQTT_PORT, KEEPALIVE)
            self.client.loop_start()
            self.born = time.time()
        except Exception as e:
            self.get_logger().warn(f"[重建失败] {e}")
            self.born = time.time()   # 下轮再试

    def ticker(self):
        """每 1 秒检查，到点就重建"""
        if time.time() - self.born >= REBUILD_SEC:
            self.rebuild("定时重建")

    # ---------------- 回调 ----------------
    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        try:
            ok = (not reason_code.is_failure) if hasattr(reason_code, "is_failure") else (reason_code == 0)
            if ok:
                self.connected = True
                self.get_logger().info("✓ 连接成功，订阅 PlantDataControl/set")
                client.subscribe(MQTT_TOPIC, qos=1)
                client.subscribe(MQTT_TOPIC + "/set", qos=1)
            else:
                self.connected = False
                self.get_logger().error(f"连接被拒: {reason_code}")
        except Exception:
            self.get_logger().error(f"on_connect 异常:\n{traceback.format_exc()}")

    def on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        self.connected = False

    def on_message(self, client, userdata, msg):
        try:
            cmd = msg.payload.decode('utf-8', errors='ignore').strip()
            try:
                obj = json.loads(cmd)
                if isinstance(obj, dict) and obj.get("type") == "data":
                    return
            except (json.JSONDecodeError, ValueError):
                pass

            self.get_logger().info(f"收到命令: {cmd}")
            time.sleep(0)
            if cmd == "ledon":
                t, e = "led", True
            elif cmd == "ledoff":
                t, e = "led", False
            elif cmd == "pumpon":
                t, e = "pump", True
            elif cmd == "pumpoff":
                t, e = "pump", False
            else:
                return

            m = ControlCommand()
            m.stamp = self.get_clock().now().to_msg()
            m.target, m.enable, m.source = t, e, "bemfa"
            self.pub_control.publish(m)
            self.get_logger().info(f"已下发: {t}={'开' if e else '关'}")
        except Exception:
            self.get_logger().error(f"on_message 异常:\n{traceback.format_exc()}")

    # ---------------- 数据 ----------------
    def on_sensors(self, msg: SensorData):
        self.temp, self.humid = msg.temperature, msg.humidity
        self.soil, self.light = msg.soil_moisture, msg.light_level

    def on_plant(self, msg: String):
        self.plant_state = msg.data

    def on_led(self, msg: Bool):
        self.led = msg.data

    def on_pump(self, msg: Bool):
        self.pump = msg.data

    def publish_data(self):
        try:
            if not self.connected or self.client is None:
                return
            payload = json.dumps({
                "type": "data",
                "temp": round(self.temp, 1),
                "humid": round(self.humid, 1),
                "soil": round(self.soil, 1),
                "light": round(self.light),
                "plant": self.plant_state,
                "led": self.led,
                "pump": self.pump,
            }, ensure_ascii=False)
            self.client.publish(MQTT_TOPIC, payload, qos=0)
        except Exception:
            self.get_logger().error(f"publish 异常:\n{traceback.format_exc()}")

    def destroy_node(self):
        try:
            if self.client:
                self.client.loop_stop()
                self.client.disconnect()
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MqttBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
