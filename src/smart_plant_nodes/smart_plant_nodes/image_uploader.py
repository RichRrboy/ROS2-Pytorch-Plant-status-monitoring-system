#!/usr/bin/env python3
"""
image_uploader —— 定时把带检测框的画面上传到巴法云图床
小程序端用 imagesTopicList 接口按主题取最新图
"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage

import os
import time
import json
import traceback
import urllib.request

import cv2
import numpy as np

# ===== 巴法云配置 =====
UID = "输入自己的密钥"  # 例如 "1234567890abcdef"
IMG_TOPIC = "PlantImage"                      # 图片主题（与控制台图存储里的主题一致）
UPLOAD_URL = "https://apis.bemfa.com/vb/api/v1/imagesUploadBin"

MAX_BYTES = 28000        # 单图上限，官方约 35KB，留余量
TARGET_W = 480           # 超限时缩到 480 宽


class ImageUploader(Node):
    def __init__(self):
        super().__init__('image_uploader')

        self.declare_parameter('upload_interval', 30.0)   # 30 秒一张
        self.interval = float(self.get_parameter('upload_interval').value)

        self.latest = None          # 最新的 JPEG 字节
        self.last_upload = 0.0
        self.upload_count = 0
        self.fail_count = 0

        self.create_subscription(
            CompressedImage, '/plant_image/compressed', self.on_image, 10)
        self.create_timer(2.0, self.tick)

        self.get_logger().info(
            f"image_uploader 已启动：每 {self.interval}s 上传到图主题 [{IMG_TOPIC}]")

    # ---------- 缓存最新帧 ----------
    def on_image(self, msg: CompressedImage):
        try:
            self.latest = bytes(msg.data)
        except Exception:
            self.get_logger().error(f"缓存图像失败:\n{traceback.format_exc()}")

    # ---------- 定时上传 ----------
    def tick(self):
        try:
            now = time.time()
            if self.latest is None:
                return
            if now - self.last_upload < self.interval:
                return
            self.last_upload = now
            self.upload(self.latest)
        except Exception:
            self.get_logger().error(f"tick 异常:\n{traceback.format_exc()}")

    # ---------- 压缩（超限时）----------
    def shrink(self, jpg_bytes):
        data = np.frombuffer(jpg_bytes, np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if img is None:
            return jpg_bytes
        h, w = img.shape[:2]
        scale = TARGET_W / float(w)
        img = cv2.resize(img, (TARGET_W, int(h * scale)), interpolation=cv2.INTER_AREA)
        ok, out = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 50])
        return out.tobytes() if ok else jpg_bytes

    # ---------- 上传 ----------
    def upload(self, jpg_bytes):
        try:
            payload = jpg_bytes
            if len(payload) > MAX_BYTES:
                payload = self.shrink(payload)

            req = urllib.request.Request(
                UPLOAD_URL,
                data=payload,
                method='POST',
                headers={
                    'Content-Type': 'image/jpeg',
                    'Authorization': UID,
                    'Authtopic': IMG_TOPIC,
                },
            )

            with urllib.request.urlopen(req, timeout=20) as resp:
                body = resp.read().decode('utf-8', errors='ignore')

            self.upload_count += 1
            url = ""
            try:
                obj = json.loads(body)
                url = obj.get("url", "") or (obj.get("data") or {}).get("url", "")
            except Exception:
                pass

            if url:
                self.get_logger().info(
                    f"✓ 上传成功 #{self.upload_count} ({len(payload)}B) {url}")
            else:
                self.get_logger().warn(f"上传返回异常: {body[:200]}")
        except Exception as e:
            self.fail_count += 1
            body = ""
            try:
                body = e.read().decode('utf-8', errors='ignore')[:300]
            except Exception:
                pass
            self.get_logger().error(f"上传失败 #{self.fail_count}: {e} {body}")


def main(args=None):
    rclpy.init(args=args)
    node = ImageUploader()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
