#!/usr/bin/env python3
"""
qt_main.py —— 智能植物系统 Qt 界面
左侧：数据 + 控制，右侧：AI 视频
"""
import sys
import numpy as np
import cv2

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QGroupBox, QGridLayout
)
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtCore import Qt

from smart_plant_qt.ros_thread import RosSignals, RosThread


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("智能植物系统")
        self.resize(1280, 720)
        self.setStyleSheet("""
            QMainWindow { background-color: #1e1e1e; }
            QGroupBox { color: #e0e0e0; border: 1px solid #3c3c3c;
                        border-radius: 6px; margin-top: 10px; padding-top: 8px;
                        font-weight: bold; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; }
            QLabel { color: #e0e0e0; }
            QPushButton { background-color: #3c3c3c; color: #ffffff;
                          border: none; padding: 10px; border-radius: 5px;
                          font-size: 15px; }
            QPushButton:hover { background-color: #4a4a4a; }
            QPushButton:pressed { background-color: #2a2a2a; }
        """)

        self.signals = RosSignals()
        self.ros = None

        self._build_ui()
        self._connect_signals()
        self._start_ros()

    # ---------- UI 构建 ----------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # ===== 左列：控制面板 =====
        left = QVBoxLayout()
        left.setSpacing(10)

        # --- 环境数据 ---
        box_data = QGroupBox("环境数据")
        grid = QGridLayout()
        grid.setVerticalSpacing(10)

        self.lbl_temp = QLabel("-- °C")
        self.lbl_humid = QLabel("-- %")
        self.lbl_soil = QLabel("-- %")
        self.lbl_light = QLabel("-- lux")
        self.lbl_plant = QLabel("--")

        for i, (name, lbl) in enumerate([
            ("空气温度", self.lbl_temp),
            ("空气湿度", self.lbl_humid),
            ("土壤湿度", self.lbl_soil),
            ("光照强度", self.lbl_light),
            ("植物状态", self.lbl_plant),
        ]):
            n = QLabel(name)
            n.setStyleSheet("color: #9e9e9e; font-size: 14px;")
            lbl.setStyleSheet("color: #4fc3f7; font-size: 20px; font-weight: bold;")
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            grid.addWidget(n, i, 0)
            grid.addWidget(lbl, i, 1)

        box_data.setLayout(grid)
        left.addWidget(box_data)

        # --- 手动控制 ---
        box_ctrl = QGroupBox("手动控制")
        ctrl = QVBoxLayout()
        ctrl.setSpacing(8)

        row1 = QHBoxLayout()
        self.btn_led_on = QPushButton("补光灯 开")
        self.btn_led_off = QPushButton("补光灯 关")
        row1.addWidget(self.btn_led_on)
        row1.addWidget(self.btn_led_off)

        row2 = QHBoxLayout()
        self.btn_pump_on = QPushButton("水泵 开")
        self.btn_pump_off = QPushButton("水泵 关")
        row2.addWidget(self.btn_pump_on)
        row2.addWidget(self.btn_pump_off)

        ctrl.addLayout(row1)
        ctrl.addLayout(row2)
        box_ctrl.setLayout(ctrl)
        left.addWidget(box_ctrl)

        # --- 执行器状态 ---
        box_state = QGroupBox("执行器状态")
        st = QGridLayout()
        self.lbl_led_state = QLabel("关")
        self.lbl_pump_state = QLabel("关")
        for i, (name, lbl) in enumerate([("补光灯", self.lbl_led_state),
                                          ("水泵", self.lbl_pump_state)]):
            n = QLabel(name)
            n.setStyleSheet("color: #9e9e9e; font-size: 14px;")
            lbl.setStyleSheet("color: #ef5350; font-size: 18px; font-weight: bold;")
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            st.addWidget(n, i, 0)
            st.addWidget(lbl, i, 1)
        box_state.setLayout(st)
        left.addWidget(box_state)

        left.addStretch()

        # --- 日志 ---
        self.lbl_log = QLabel("等待 ROS2 数据...")
        self.lbl_log.setStyleSheet("color: #757575; font-size: 11px;")
        self.lbl_log.setWordWrap(True)
        left.addWidget(self.lbl_log)

        # ===== 右列：AI 视频 =====
        right = QVBoxLayout()

        box_video = QGroupBox("AI 检测画面")
        vlay = QVBoxLayout()

        self.lbl_video = QLabel("等待视频流...")
        self.lbl_video.setAlignment(Qt.AlignCenter)
        self.lbl_video.setMinimumSize(640, 480)
        self.lbl_video.setStyleSheet(
            "background-color: #000000; color: #757575; font-size: 16px;")
        vlay.addWidget(self.lbl_video)

        box_video.setLayout(vlay)
        right.addWidget(box_video, 1)

        box_info = QGroupBox("运行信息")
        info = QHBoxLayout()
        self.lbl_fps = QLabel("帧率: -- Hz")
        self.lbl_res = QLabel("分辨率: --")
        for lbl in (self.lbl_fps, self.lbl_res):
            lbl.setStyleSheet("color: #9e9e9e; font-size: 13px;")
            info.addWidget(lbl)
        info.addStretch()
        box_info.setLayout(info)
        right.addWidget(box_info)

        root.addLayout(left, 1)
        root.addLayout(right, 2)

    # ---------- 信号连接 ----------
    def _connect_signals(self):
        self.signals.sensors_updated.connect(self.on_sensors)
        self.signals.plant_state_updated.connect(self.on_plant_state)
        self.signals.image_updated.connect(self.on_image)
        self.signals.led_updated.connect(self.on_led)
        self.signals.pump_updated.connect(self.on_pump)
        self.signals.log_message.connect(self.on_log)

        self.btn_led_on.clicked.connect(lambda: self.ros.send_control("led", True))
        self.btn_led_off.clicked.connect(lambda: self.ros.send_control("led", False))
        self.btn_pump_on.clicked.connect(lambda: self.ros.send_control("pump", True))
        self.btn_pump_off.clicked.connect(lambda: self.ros.send_control("pump", False))

    def _start_ros(self):
        self.ros = RosThread(self.signals)
        self.ros.start()

    # ---------- 槽函数 ----------
    def on_sensors(self, temp, humid, soil, light):
        self.lbl_temp.setText(f"{temp:.1f} °C")
        self.lbl_humid.setText(f"{humid:.1f} %")
        self.lbl_soil.setText(f"{soil:.1f} %")
        self.lbl_light.setText(f"{light:.0f} lux")

    def on_plant_state(self, state):
        mapping = {
            "healthy": ("健康", "#66bb6a"),
            "wilting": ("萎蔫", "#ffa726"),
            "yellowing": ("发黄", "#ff7043"),
            "dark": ("缺光", "#42a5f5"),
            "unknown": ("未知", "#9e9e9e"),
        }
        text, color = mapping.get(state, (state, "#9e9e9e"))
        self.lbl_plant.setText(text)
        self.lbl_plant.setStyleSheet(
            f"color: {color}; font-size: 20px; font-weight: bold;")

    def on_image(self, img):
        h, w = img.shape[:2]
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        qimg = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg).scaled(
            self.lbl_video.width(), self.lbl_video.height(),
            Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.lbl_video.setPixmap(pix)
        self.lbl_res.setText(f"分辨率: {w}x{h}")
        if self.ros:
            self.lbl_fps.setText(f"帧率: {self.ros.fps:.1f} Hz")

    def on_led(self, on):
        self.lbl_led_state.setText("开" if on else "关")
        self.lbl_led_state.setStyleSheet(
            f"color: {'#66bb6a' if on else '#ef5350'}; "
            "font-size: 18px; font-weight: bold;")

    def on_pump(self, on):
        self.lbl_pump_state.setText("开" if on else "关")
        self.lbl_pump_state.setStyleSheet(
            f"color: {'#42a5f5' if on else '#ef5350'}; "
            "font-size: 18px; font-weight: bold;")

    def on_log(self, msg):
        self.lbl_log.setText(msg)

    def closeEvent(self, event):
        if self.ros:
            self.ros.stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
