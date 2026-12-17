import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():

    # Locate Café Butler package
    pkg_share = get_package_share_directory(
        'cafe_butler_description'
    )

    # Existing Gazebo launch file
    gazebo_launch = os.path.join(
        pkg_share,
        'launch',
        'gazebo.launch.py'
    )

    # Start Gazebo and spawn robot using existing launch
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(gazebo_launch)
    )

    # Start RViz2 without creating another Robot State Publisher
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        parameters=[{
            'use_sim_time': True
        }]
    )

    return LaunchDescription([
        gazebo,
        rviz
    ])

