import os

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():

    # Get package directories
    pkg_share = get_package_share_directory('cafe_butler_description')
    nav2_share = get_package_share_directory('nav2_bringup')

    # Map and Nav2 configuration files
    map_file = os.path.join(
        pkg_share, 'maps', 'cafe_map.yaml'
    )

    params_file = os.path.join(
        pkg_share, 'config', 'cafe_butler_nav2.yaml'
    )

    # Include Nav2 bringup
    nav2_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2_share, 'launch', 'bringup_launch.py')
        ),
        launch_arguments={
            'map': map_file,
            'use_sim_time': 'True',
            'params_file': params_file,
            'autostart': 'True'
        }.items()
    )

    return LaunchDescription([
        nav2_launch
    ])

