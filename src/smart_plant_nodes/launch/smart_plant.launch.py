"""
智能植物系统 一键启动
启动: sensor_node, decision_node, led_node, pump_node, plant_ai_node
"""
import os

from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    return LaunchDescription([
        # 传感器节点（FC28 + GY-30 + DHT11）
        Node(
            package='smart_plant_nodes',
            executable='sensor_node',
            name='sensor_node',
            output='screen',
        ),

        # 决策节点
        Node(
            package='smart_plant_nodes',
            executable='decision_node',
            name='decision_node',
            output='screen',
        ),

        # LED 补光灯
        Node(
            package='smart_plant_nodes',
            executable='led_node',
            name='led_node',
            output='screen',
        ),

        # 水泵
        Node(
            package='smart_plant_nodes',
            executable='pump_node',
            name='pump_node',
            output='screen',
        ),

        # AI 视觉节点
        Node(
            package='smart_plant_nodes',
            executable='plant_ai_node',
            name='plant_ai_node',
            output='screen',
            parameters=[{
                'infer_period': 0.1,
                'jpeg_quality': 70,
                'save_dataset': False,
            }],
        ),
        Node(package='smart_plant_nodes', executable='mqtt_bridge',
             name='mqtt_bridge', output='screen'),
        
    ])
