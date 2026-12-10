import os
from glob import glob
from setuptools import setup

package_name = 'smart_plant_nodes'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='elf',
    maintainer_email='elf@example.com',
    description='Smart plant ROS2 nodes',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'sensor_node = smart_plant_nodes.sensor_node:main',
            'led_node = smart_plant_nodes.led_node:main',
            'pump_node = smart_plant_nodes.pump_node:main',
            'decision_node = smart_plant_nodes.decision_node:main',
            'plant_ai_node = smart_plant_nodes.plant_ai_node:main',
            'mqtt_bridge = smart_plant_nodes.mqtt_bridge:main',
            'image_uploader = smart_plant_nodes.image_uploader:main',
        ],
    },
)
