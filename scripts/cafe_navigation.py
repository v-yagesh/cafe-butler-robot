#!/usr/bin/env python3

import sys
import math
import yaml

import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient

from ament_index_python.packages import get_package_share_directory
from nav2_msgs.action import NavigateToPose


class CafeNavigation(Node):

    def __init__(self, location_name):

        super().__init__('cafe_navigation')

        self.location_name = location_name

        # Load the saved café locations
        package_path = get_package_share_directory(
            'cafe_butler_description'
        )

        yaml_path = package_path + '/config/cafe_locations.yaml'

        with open(yaml_path, 'r') as file:
            data = yaml.safe_load(file)

        self.locations = data['locations']

        # Check whether the requested location exists
        if location_name not in self.locations:
            self.get_logger().error(
                f'Unknown location: {location_name}'
            )
            self.get_logger().info(
                f'Available locations: {list(self.locations.keys())}'
            )
            return

        self.target = self.locations[location_name]

        # Connect to Nav2 navigation action
        self.nav_client = ActionClient(
            self,
            NavigateToPose,
            '/navigate_to_pose'
        )

    def navigate(self):

        self.get_logger().info(
            f'Navigating to: {self.location_name}'
        )

        self.get_logger().info(
            'Waiting for Nav2 action server...'
        )

        if not self.nav_client.wait_for_server(timeout_sec=20.0):
            self.get_logger().error(
                'Nav2 action server not available!'
            )
            return False

        # Create navigation goal
        goal = NavigateToPose.Goal()

        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()

        goal.pose.pose.position.x = float(self.target['x'])
        goal.pose.pose.position.y = float(self.target['y'])
        goal.pose.pose.position.z = 0.0

        yaw = float(self.target['yaw'])

        goal.pose.pose.orientation.x = 0.0
        goal.pose.pose.orientation.y = 0.0
        goal.pose.pose.orientation.z = math.sin(yaw / 2.0)
        goal.pose.pose.orientation.w = math.cos(yaw / 2.0)

        self.get_logger().info(
            f'Goal coordinates: x={self.target["x"]}, '
            f'y={self.target["y"]}'
        )

        # Send goal to Nav2
        send_future = self.nav_client.send_goal_async(goal)

        rclpy.spin_until_future_complete(self, send_future)

        goal_handle = send_future.result()

        if goal_handle is None or not goal_handle.accepted:
            self.get_logger().error('Navigation goal rejected!')
            return False

        self.get_logger().info('Goal accepted by Nav2!')

        # Wait for navigation result
        result_future = goal_handle.get_result_async()

        rclpy.spin_until_future_complete(self, result_future)

        result = result_future.result()

        if result is not None and result.status == 4:
            self.get_logger().info(
                f'Reached {self.location_name} successfully!'
            )
            return True

        self.get_logger().error(
            f'Navigation to {self.location_name} failed!'
        )
        return False


def main(args=None):

    if len(sys.argv) < 2:
        print(
            'Usage: ros2 run cafe_butler_description '
            'cafe_navigation.py <location_name>'
        )
        print('Available: home, kitchen, table_1, table_2, table_3')
        return

    location_name = sys.argv[1]

    rclpy.init(args=args)

    node = CafeNavigation(location_name)

    if location_name in node.locations:
        node.navigate()

    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
