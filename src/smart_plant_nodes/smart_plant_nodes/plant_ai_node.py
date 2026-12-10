#!/usr/bin/env python3
"""
plant_ai_node —— 摄像头 → NPU 推理 → 发布 /plant_state + /plant_image/compressed
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from sensor_msgs.msg import CompressedImage

import os
import sys
import time
import cv2
import numpy as np
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_ai import YoloV5Detector, MODEL_PATH, LABELS_PATH, CAMERA_INDEX
from plant_cls import PlantClassifier

GREEN_MIN_RATIO = 0.12
DARK_V_THRESHOLD = 70
YELLOW_RATIO_MAX = 0.15


class PlantAiNode(Node):
    def __init__(self):
        super().__init__('plant_ai_node')

        self.declare_parameter('save_dataset', False)
        self.declare_parameter('dataset_dir', '/home/elf/smart_plant/data/dataset')
        self.declare_parameter('save_interval', 600.0)
        self.declare_parameter('infer_period', 1.0)
        self.declare_parameter('jpeg_quality', 70)

        self.save_dataset = self.get_parameter('save_dataset').value
        self.dataset_dir = self.get_parameter('dataset_dir').value
        self.save_interval = self.get_parameter('save_interval').value
        infer_period = self.get_parameter('infer_period').value
        self.jpeg_quality = self.get_parameter('jpeg_quality').value

        # 发布者
        self.pub_state = self.create_publisher(String, '/plant_state', 10)
        self.pub_image = self.create_publisher(
            CompressedImage, '/plant_image/compressed', 10)

        self.get_logger().info("加载 YOLOv5s 模型...")
        self.detector = YoloV5Detector(MODEL_PATH, LABELS_PATH)
        self.get_logger().info("模型加载完成")

        # 植物状态分类模型（可选）：加载失败则退回规则判断
        self.classifier = None
        try:
            self.classifier = PlantClassifier()
            self.get_logger().info(
                f"分类模型加载完成 classes={self.classifier.classes}")
        except Exception as e:
            self.get_logger().warn(f"分类模型加载失败，使用规则判断: {e}")

        self.cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'YUYV'))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        if not self.cap.isOpened():
            raise RuntimeError(f"摄像头 /dev/video{CAMERA_INDEX} 打开失败")

        self.last_save = 0.0
        if self.save_dataset:
            os.makedirs(self.dataset_dir, exist_ok=True)

        self.timer = self.create_timer(infer_period, self.timer_callback)

        self.get_logger().info(
            f"plant_ai_node 已启动 camera=/dev/video{CAMERA_INDEX} "
            f"period={infer_period}s quality={self.jpeg_quality}"
        )

    def analyze_state(self, frame, detections):
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        v_mean = float(hsv[:, :, 2].mean())
        green_mask = cv2.inRange(hsv, (35, 40, 40), (85, 255, 255))
        green_ratio = float(np.count_nonzero(green_mask)) / green_mask.size
        yellow_mask = cv2.inRange(hsv, (15, 60, 80), (35, 255, 255))
        yellow_ratio = float(np.count_nonzero(yellow_mask)) / yellow_mask.size
        plants = [d for d in detections if d["label"] == "potted plant"]

        if green_ratio < GREEN_MIN_RATIO and not plants:
            state = "wilting"
        elif yellow_ratio > YELLOW_RATIO_MAX and green_ratio < 0.25:
            state = "yellowing"
        elif v_mean < DARK_V_THRESHOLD:
            state = "dark"
        elif green_ratio >= GREEN_MIN_RATIO:
            state = "healthy"
        else:
            state = "unknown"

        return {
            "state": state,
            "green_ratio": round(green_ratio, 3),
            "yellow_ratio": round(yellow_ratio, 3),
            "brightness": round(v_mean, 1),
            "plant_count": len(plants),
        }

    def draw(self, frame, detections, info):
        for d in detections:
            x, y, w, h = d["box"]
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(frame, f'{d["label"]} {d["score"]:.2f}',
                        (x, max(y - 6, 14)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.55, (0, 255, 0), 2)
        color = (0, 255, 0) if info["state"] == "healthy" else (0, 165, 255)
        cv2.putText(frame, f'STATE: {info["state"]}', (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        cv2.putText(frame, f'green={info["green_ratio"]:.2f} bright={info["brightness"]:.0f}',
                    (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)
        return frame

    def timer_callback(self):
        ret, frame = self.cap.read()
        if not ret:
            self.get_logger().warn("读帧失败")
            return

        t0 = time.time()
        detections = self.detector.detect(frame)
        infer_ms = (time.time() - t0) * 1000
        info = self.analyze_state(frame, detections)

        # 分类模型推理（优先），规则结果保留在 info['rule_state']
        if self.classifier is not None:
            try:
                m_state, m_prob, _ = self.classifier.predict(frame)
                info['rule_state'] = info['state']
                info['model_prob'] = round(m_prob, 3)
                info['state'] = m_state
            except Exception as e:
                self.get_logger().warn(f"分类推理失败: {e}")

        # 1. 发布状态
        msg = String()
        msg.data = info["state"]
        self.pub_state.publish(msg)

        # 2. 画框 + 发布图像
        annotated = self.draw(frame, detections, info)
        ok, jpg = cv2.imencode('.jpg', annotated,
                               [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality])
        if ok:
            img_msg = CompressedImage()
            img_msg.header.stamp = self.get_clock().now().to_msg()
            img_msg.header.frame_id = "camera"
            img_msg.format = "jpeg"
            img_msg.data = jpg.tobytes()
            self.pub_image.publish(img_msg)

        if self.classifier is not None:
            self.get_logger().info(
                f"状态={info['state']} P={info.get('model_prob', 0):.2f} "
                f"规则={info.get('rule_state', '-')} "
                f"绿={info['green_ratio']:.2f} 黄={info['yellow_ratio']:.2f} "
                f"亮度={info['brightness']:.0f} 检测={len(detections)}个 "
                f"YOLO={infer_ms:.0f}ms 图={len(img_msg.data) if ok else 0}B"
            )
        else:
            self.get_logger().info(
                f"状态={info['state']} 绿={info['green_ratio']:.2f} "
                f"黄={info['yellow_ratio']:.2f} 亮度={info['brightness']:.0f} "
                f"检测={len(detections)}个 推理={infer_ms:.0f}ms "
                f"图={len(img_msg.data) if ok else 0}B"
            )

        # 3. 数据采集
        if self.save_dataset:
            now = time.time()
            if now - self.last_save >= self.save_interval:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                fn = os.path.join(self.dataset_dir, f"{ts}_{info['state']}.jpg")
                cv2.imwrite(fn, frame)
                self.last_save = now
                self.get_logger().info(f"已存盘: {fn}")

    def destroy_node(self):
        try:
            self.cap.release()
        except Exception:
            pass
        if getattr(self, 'classifier', None) is not None:
            try:
                self.classifier.release()
            except Exception:
                pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = PlantAiNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
