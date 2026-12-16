# 基于 RK3588 与 ROS2 的边缘 AI 智能植物养护系统

> 一个端到端的植物养护系统：多传感器采集 + ROS2 多节点决策 + 板端 NPU 视觉推理 + 云端远程控制。

![platform](https://img.shields.io/badge/platform-RK3588-blue)
![ros2](https://img.shields.io/badge/ROS2-Humble-green)
![python](https://img.shields.io/badge/Python-3.10-blue)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

# 项目简介

面向家庭与温室场景的植物养护系统。以 RK3588 为主控，通过 DHT11、FC28、GY-30 与 USB 摄像头采集温湿度、土壤湿度、光照与图像；ROS2 多节点完成感知—决策—执行闭环；板端 NPU 部署 YOLO 检测与分类模型判断植物状态；数据经 MQTT 上云，微信小程序实现远程监测与控制。

# 功能特性

- **多传感器融合**：温湿度（DHT11）、土壤湿度（FC28）、光照（GY-30）、图像（UVC 摄像头）
- **ROS2 多节点架构**：7 个节点话题解耦，launch 一键启停
- **板端 NPU 视觉**：YOLOv5s 检测 + MobileNetV2 分类，均经 RKNN INT8 量化部署
- **多源决策引擎**：光照滞回、土壤分级、水泵保护、补光时间窗
- **云边协同**：MQTT 上云，微信小程序远程数据/控制/画面查看
- **本地上位机**：PyQt5 界面实时显示与手动控制

# 硬件清单

| 硬件 | 型号/接口 | 用途 |
|------|-----------|------|
| 主控 | 飞凌 ELF2（RK3588） | 核心计算 + NPU 推理 |
| 温湿度 | DHT11（单总线，gpiochip3 line 27） | 环境温湿度 |
| 土壤湿度 | FC28 → SARADC（in_voltage6_raw） | 土壤含水量 |
| 光照 | GY-30（BH1750，I2C-4 地址 0x23） | 光照强度 |
| 摄像头 | USB UVC（/dev/video21，YUYV） | 图像采集 |
| 补光灯 | 继电器（gpiochip3 line 8） | 补光 |
| 水泵 | 继电器（gpiochip3 line 18） | 灌溉 |

# 系统架构
```text
┌───────────── 应用层 ─────────────┐ 
 │ PyQt5 界面 微信小程序(MQTT+HTTP)│ 
 └───────────────┬───────────────┘ 
┌───────────── ROS2 层 ─────────────┐ 
    │ sensor_node decision_node │ 
       │ led_node pump_node │ 
    │ plant_ai_node mqtt_bridge │ 
  └───────────────┬───────────────┘ 
┌───────────── 视觉/AI 层 ──────────┐ 
      │ OpenCV → YOLOv5s(NPU) │ 
    │  → MobileNetV2 分类(NPU) │ 
         │ → HSV 规则(兜底) │ 
  └───────────────┬───────────────┘ 
┌───────────── Linux 接口层 ────────┐ 
   │ libgpiod I2C IIO/SARADC V4L2 │ 
  └───────────────┬───────────────┘ 
  ┌───────────── 硬件层 ──────────────┐ 
    │ RK3588 / DHT11 / FC28 / GY-30 │ 
  └──────────────────────────────────┘
```

# 目录结构
```text
smart_plant_ws/
├── src/
│   ├── smart_plant_msgs/          ← 自定义消息包
│   │   ├── CMakeLists.txt
│   │   ├── package.xml
│   │   └── msg/
│   │       ├── SensorData.msg       (温度/湿度/土壤/光照)
│   │       ├── ActuatorState.msg    (执行器状态)
│   │       └── ControlCommand.msg   (控制命令)
│   │
│   ├── smart_plant_nodes/          ← 所有节点（核心）
│   │   ├── CMakeLists.txt
│   │   ├── package.xml
│   │   ├── setup.py
│   │   ├── launch/
│   │   │   └── smart_plant.launch.py   (一键启动)
│   │   └── smart_plant_nodes/
│   │       ├── __init__.py
│   │       ├── sensor_node.py      (采集)
│   │       ├── decision_node.py    (决策)
│   │       ├── led_node.py         (灯)
│   │       ├── pump_node.py        (水泵)
│   │       ├── plant_ai.py         (YOLO 检测器)
│   │       ├── plant_ai_node.py    (视觉节点)
│   │       ├── plant_cls.py        (分类模型封装)
│   │       ├── mqtt_bridge.py      (云边桥接)
│   │       ├── image_uploader.py   (图床上传)
│   │       ├── fc28.py             (土壤)
│   │       ├── gy30.py             (光照)
│   │       ├── sensor_dht11.py     (DHT11包装)
│   │       └── mock_data.py        (模拟数据)
│   │
│   └── smart_plant_qt/             ← Qt 界面包
│       ├── CMakeLists.txt
│       ├── package.xml
│       ├── setup.py
│       └── smart_plant_qt/
│           ├── __init__.py
│           ├── qt_main.py          (主程序+窗口)
│           └── ros_thread.py       (ROS子线程)
│
├── install/                         ← 编译产物（运行时真正跑的）
├── build/                           ← 编译中间文件
└── log/

（wechat iapp）是微信小程序的代码！！！
```


# 快速开始：

# 环境要求

- 硬件：RK3588 开发板（飞凌 ELF2 或同类）
- 系统：Ubuntu 22.04
- ROS2：Humble
- 运行时：rknpu、librknnrt 2.1.0

# 编译
```text
cd /home/elf/smart_plant_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select smart_plant_nodes
source install/setup.bash
ros2 launch smart_plant_nodes smart_plant.launch.py


# 启动 Qt 界面（需 root + 显示授权）

xhost +SI:localuser:root
sudo -i
export DISPLAY=:1
export XAUTHORITY=/home/elf/.Xauthority
source /opt/ros/humble/setup.bash
source /home/elf/smart_plant_ws/install/setup.bash
QT_QPA_PLATFORM=xcb ros2 run smart_plant_qt plant_qt
```

# AI 模型链路
数据采集(边转边录) → 抽帧去重 → MobileNetV2 迁移学习(PyTorch)
→ ONNX 导出 → rknn-toolkit2 INT8 量化 → .rknn
→ rknn-toolkit-lite2 加载 → RK3588 NPU 推理

检测：YOLOv5s（COCO 预训练），单帧 33ms
分类：MobileNetV2（自训练，3 类：healthy/wilting/yellowing），单帧 3ms
兜底：HSV 绿色/黄色占比规则判断（应对情况：模型文件缺失，模型加载失败，推理抛异常，NPU 被占用）


# 云端与小程序
协议：MQTT（巴法云）
上行：每 2s 打包 JSON 发布
下行：小程序 WebSocket 发命令，mqtt_bridge 转 ROS2 消息
数据：小程序 HTTP 轮询获取

技术栈
RK3588 Ubuntu 22.04 ROS2 Humble C/C++ Python OpenCV PyTorch RKNN NPU PyQt5 MQTT libgpiod I2C IIO V4L2 微信小程序


已知问题与规划
 分类模型数据量偏小，精度有待提升
 YOLO 对固定机位特写召回率低，已用 HSV ROI 替代
 图床上传受额度限制，画面查看功能待优化


<img width="400" height="700" alt="d7068d4dfef4d60d0adda01e19d154f4(1)" src="https://github.com/user-attachments/assets/77bd6b6e-48a6-47bd-8725-77e895c74237" />
<img width="1702" height="1276" alt="7dc46db112d5abe30a19cbff5bc5a48a" src="https://github.com/user-attachments/assets/acb14e58-1cbe-45cb-b233-306c3645251e" />

