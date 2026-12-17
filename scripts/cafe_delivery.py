#!/usr/bin/env python3

import json
import math
import os
import tempfile
import time
from pathlib import Path

import yaml

import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.parameter import Parameter
from action_msgs.msg import GoalStatus

from ament_index_python.packages import get_package_share_directory
from nav2_msgs.action import NavigateToPose

import cafe_order_manager as manager


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PREPARATION_TIME = 25.0
KITCHEN_TIMEOUT = 25.0
CUSTOMER_TIMEOUT = 25.0

POLL_INTERVAL = 0.5

STATUS_FILE = (
    Path.home() / ".ros" / "cafe_butler" / "robot_status.json"
)


# --------------------------------------------------
# DELIVERY CONTROLLER
# --------------------------------------------------

class CafeDelivery(Node):

    def __init__(self):

        super().__init__("cafe_delivery")

        self.set_parameters([
            Parameter("use_sim_time", value=True)
        ])

        # Load café locations.
        package_path = get_package_share_directory(
            "cafe_butler_description"
        )

        yaml_path = os.path.join(
            package_path,
            "config",
            "cafe_locations.yaml"
        )

        with open(yaml_path, "r") as file:
            self.locations = yaml.safe_load(file)["locations"]

        # Nav2 action client.
        self.nav_client = ActionClient(
            self,
            NavigateToPose,
            "/navigate_to_pose"
        )

        # Controller state.
        self.state = "IDLE"

        self.batch_orders = set()
        self.delivery_queue = []

        self.current_order_id = None
        self.current_target = None
        self.current_goal_handle = None

        self.navigation_purpose = None

        self.navigation_busy = False
        self.cancel_pending = False

        self.batch_number = 0
        self.loading_started = False

        self.wait_deadline = None

        self.pending_action = None

        self.update_robot_status(
            "WAITING",
            "HOME"
        )

        self.timer = self.create_timer(
            POLL_INTERVAL,
            self.control_loop
        )

        self.get_logger().info(
            "Cafe Butler delivery controller started."
        )

    # --------------------------------------------------
    # ROBOT STATUS FILE
    # --------------------------------------------------

    def update_robot_status(self, status, location):

        STATUS_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        data = {
            "status": status,
            "location": location,
            "timestamp": time.time()
        }

        temp_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="w",
                dir=STATUS_FILE.parent,
                delete=False
            ) as file:

                json.dump(data, file, indent=4)

                file.flush()
                os.fsync(file.fileno())

                temp_path = file.name

            os.replace(temp_path, STATUS_FILE)

        finally:

            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

    # --------------------------------------------------
    # READ CURRENT ORDER
    # --------------------------------------------------

    def get_order(self, order_id):

        return manager.get_order(order_id)

    # --------------------------------------------------
    # START A NEW BATCH
    # --------------------------------------------------

    def start_batch(self):

        orders = manager.get_orders_by_status(
            "WAITING_FOR_KITCHEN"
        )

        if not orders:
            return

        self.batch_number += 1

        self.batch_orders = set()
        self.delivery_queue = []

        self.loading_started = False

        for order_id, order in orders.items():

            self.add_order_to_batch(
                order_id,
                order
            )

        if not self.batch_orders:
            return

        self.state = "TO_KITCHEN"

        self.get_logger().info(
            f"Batch {self.batch_number} started. "
            f"Orders: {sorted(self.batch_orders)}"
        )

        self.navigate_to(
            "kitchen",
            "KITCHEN"
        )

    # --------------------------------------------------
    # ADD ORDER TO CURRENT BATCH
    # --------------------------------------------------

    def add_order_to_batch(self, order_id, order):

        if order_id in self.batch_orders:
            return

        if order["status"] != "WAITING_FOR_KITCHEN":
            return

        try:

            manager.update_order_status(
                order_id,
                "PREPARING"
            )

            manager.update_order_fields(
                order_id,
                {
                    "batch_id": self.batch_number
                }
            )

            self.batch_orders.add(order_id)

            self.get_logger().info(
                f"Order {order_id} added to batch."
            )

        except ValueError as error:

            self.get_logger().warning(
                f"Could not add order {order_id}: {error}"
            )

    # --------------------------------------------------
    # COLLECT ORDERS WHILE TRAVELLING TO KITCHEN
    # --------------------------------------------------

    def collect_new_orders(self):

        if self.state != "TO_KITCHEN":
            return

        if self.loading_started:
            return

        orders = manager.get_orders_by_status(
            "WAITING_FOR_KITCHEN"
        )

        for order_id, order in orders.items():

            self.add_order_to_batch(
                order_id,
                order
            )

    # --------------------------------------------------
    # NAVIGATION GOAL
    # --------------------------------------------------

    def navigate_to(self, location_name, purpose):

        if self.navigation_busy:
            return

        if location_name not in self.locations:

            self.get_logger().error(
                f"Unknown location: {location_name}"
            )

            self.navigation_failed()
            return

        self.navigation_busy = True

        self.navigation_purpose = purpose
        self.current_target = location_name

        self.update_robot_status(
            "NAVIGATING",
            self.get_location_label()
        )

        self.get_logger().info(
            f"Navigating to {location_name}"
        )

        if not self.nav_client.server_is_ready():

            self.get_logger().info(
                "Waiting for Nav2 action server..."
            )

        future = self.nav_client.wait_for_server(
            timeout_sec=0.1
        )

        if not future:

            self.navigation_busy = False

            self.get_logger().warning(
                "Nav2 action server not available."
            )

            self.pending_action = (
                location_name,
                purpose
            )

            return

        target = self.locations[location_name]

        goal = NavigateToPose.Goal()

        goal.pose.header.frame_id = "map"

        goal.pose.header.stamp = (
            self.get_clock().now().to_msg()
        )

        goal.pose.pose.position.x = float(target["x"])
        goal.pose.pose.position.y = float(target["y"])
        goal.pose.pose.position.z = 0.0

        yaw = float(target["yaw"])

        goal.pose.pose.orientation.x = 0.0
        goal.pose.pose.orientation.y = 0.0
        goal.pose.pose.orientation.z = math.sin(yaw / 2.0)
        goal.pose.pose.orientation.w = math.cos(yaw / 2.0)

        send_future = self.nav_client.send_goal_async(
            goal
        )

        send_future.add_done_callback(
            self.goal_response_callback
        )

    # --------------------------------------------------
    # GOAL ACCEPTANCE
    # --------------------------------------------------

    def goal_response_callback(self, future):

        try:

            goal_handle = future.result()

        except Exception as error:

            self.get_logger().error(
                f"Goal response error: {error}"
            )

            self.navigation_failed()
            return

        if not goal_handle.accepted:

            self.get_logger().error(
                "Navigation goal rejected."
            )

            self.navigation_failed()
            return

        self.current_goal_handle = goal_handle

        self.get_logger().info(
            f"Navigation goal accepted: {self.current_target}"
        )

        result_future = goal_handle.get_result_async()

        result_future.add_done_callback(
            self.navigation_result_callback
        )

    # --------------------------------------------------
    # NAVIGATION RESULT
    # --------------------------------------------------

    def navigation_result_callback(self, future):

        try:

            result = future.result()

        except Exception as error:

            self.get_logger().error(
                f"Navigation result error: {error}"
            )

            self.navigation_failed()
            return

        purpose = self.navigation_purpose

        self.navigation_busy = False
        self.current_goal_handle = None

        if result.status == GoalStatus.STATUS_SUCCEEDED:

            self.get_logger().info(
                f"Reached {self.current_target}"
            )

            self.navigation_succeeded(purpose)

        elif result.status == GoalStatus.STATUS_CANCELED:

            self.get_logger().warning(
                "Navigation goal cancelled."
            )

            self.handle_cancelled_navigation(purpose)

        else:

            self.get_logger().error(
                f"Navigation failed. Status: {result.status}"
            )

            self.navigation_failed()

    # --------------------------------------------------
    # NAVIGATION SUCCESS
    # --------------------------------------------------

    def navigation_succeeded(self, purpose):

        if purpose == "KITCHEN":

            self.update_robot_status(
                "WAITING",
                "KITCHEN"
            )

            self.state = "WAIT_PREPARATION"

            self.loading_started = True

            self.get_logger().info(
                "Robot reached kitchen. "
                "Waiting for food preparation."
            )

        elif purpose == "TABLE":

            self.update_robot_status(
                "WAITING_FOR_CUSTOMER",
                self.get_location_label()
            )

            self.state = "WAIT_CUSTOMER"

            order = self.get_order(
                self.current_order_id
            )

            if order is None:
                self.finish_current_table()
                return

            if order["status"] == "CANCELLED":
                self.finish_current_table()
                return

            try:

                if order["status"] == "READY":

                    manager.update_order_status(
                        self.current_order_id,
                        "DELIVERING"
                    )

                    self.get_logger().info(
                        f"Order {self.current_order_id} "
                        f"arrived at Table {order['table']}."
                    )

            except ValueError as error:

                self.get_logger().error(str(error))

            self.wait_deadline = time.time() + CUSTOMER_TIMEOUT

        elif purpose == "RETURN_KITCHEN":

            self.update_robot_status(
                "WAITING",
                "KITCHEN"
            )

            self.state = "RETURN_HOME"

            self.navigate_to(
                "home",
                "HOME"
            )

        elif purpose == "HOME":

            self.update_robot_status(
                "WAITING",
                "HOME"
            )

            self.get_logger().info(
                "Delivery batch completed. Robot returned Home."
            )

            self.reset_batch()

    # --------------------------------------------------
    # PREPARATION AND KITCHEN CONFIRMATION
    # --------------------------------------------------

    def check_kitchen_orders(self):

        if self.state != "WAIT_PREPARATION":
            return

        now = time.time()

        all_ready = True

        for order_id in list(self.batch_orders):

            order = self.get_order(order_id)

            if order is None:
                continue

            if order["status"] == "CANCELLED":
                continue

            if order["status"] != "PREPARING":
                continue

            ready_at = order.get(
                "food_ready_at",
                order.get("created_at", now) + PREPARATION_TIME
            )

            if now < ready_at:

                all_ready = False
                continue

            try:

                manager.update_order_status(
                    order_id,
                    "READY"
                )

                manager.update_order_fields(
                    order_id,
                    {
                        "kitchen_confirmation_deadline": (
                            now + KITCHEN_TIMEOUT
                        ),
                        "kitchen_confirmation_timed_out": False
                    }
                )

                self.get_logger().info(
                    f"Order {order_id} is READY."
                )

            except ValueError as error:

                self.get_logger().warning(str(error))

        # Wait until all non-cancelled food is ready.
        for order_id in self.batch_orders:

            order = self.get_order(order_id)

            if order is None:
                continue

            if order["status"] in {
                "PREPARING",
                "WAITING_FOR_KITCHEN"
            }:

                all_ready = False

        if not all_ready:
            return

        self.state = "WAIT_KITCHEN_CONFIRM"

        self.get_logger().info(
            "All available batch orders are ready. "
            "Waiting for kitchen staff confirmation."
        )

    # --------------------------------------------------
    # CHECK KITCHEN CONFIRMATION
    # --------------------------------------------------

    def check_kitchen_confirmation(self):

        if self.state != "WAIT_KITCHEN_CONFIRM":
            return

        now = time.time()

        waiting = False

        for order_id in list(self.batch_orders):

            order = self.get_order(order_id)

            if order is None:
                continue

            if order["status"] == "CANCELLED":
                continue

            if order["status"] != "READY":
                continue

            if order.get("kitchen_confirmed", False):
                continue

            deadline = order.get(
                "kitchen_confirmation_deadline"
            )

            if deadline is None:
                continue

            if now >= deadline:

                manager.update_order_fields(
                    order_id,
                    {
                        "kitchen_confirmation_timed_out": True,
                        "kitchen_confirmation_timeout_at": now
                    }
                )

                self.get_logger().warning(
                    f"Kitchen confirmation timed out for "
                    f"order {order_id}."
                )

            else:

                waiting = True

        if waiting:
            return

        # Deliver only confirmed, non-cancelled orders.
        self.delivery_queue = []

        for order_id in self.batch_orders:

            order = self.get_order(order_id)

            if order is None:
                continue

            if (
                order["status"] == "READY"
                and order.get("kitchen_confirmed", False)
            ):

                self.delivery_queue.append(order_id)

        self.delivery_queue.sort(
            key=lambda oid: self.get_order(oid)["table"]
        )

        if not self.delivery_queue:

            self.get_logger().warning(
                "No orders received kitchen confirmation. "
                "Returning Home."
            )

            self.navigate_to(
                "home",
                "HOME"
            )

            return

        self.state = "DELIVERING_BATCH"

        self.deliver_next_table()

    # --------------------------------------------------
    # DELIVER NEXT TABLE
    # --------------------------------------------------

    def deliver_next_table(self):

        if self.navigation_busy:
            return

        while self.delivery_queue:

            order_id = self.delivery_queue.pop(0)

            order = self.get_order(order_id)

            if order is None:
                continue

            if order["status"] == "CANCELLED":
                continue

            if order["status"] != "READY":
                continue

            self.current_order_id = order_id

            table_location = f"table_{order['table']}"

            self.state = "NAVIGATING_TO_TABLE"

            self.navigate_to(
                table_location,
                "TABLE"
            )

            return

        # No more tables. Return through Kitchen.
        self.current_order_id = None

        self.state = "RETURN_KITCHEN"

        self.navigate_to(
            "kitchen",
            "RETURN_KITCHEN"
        )

    # --------------------------------------------------
    # CUSTOMER CONFIRMATION
    # --------------------------------------------------

    def check_customer_confirmation(self):

        if self.state != "WAIT_CUSTOMER":
            return

        order = self.get_order(
            self.current_order_id
        )

        if order is None:
            self.finish_current_table()
            return

        if order["status"] == "CANCELLED":

            self.get_logger().warning(
                f"Order {self.current_order_id} cancelled."
            )

            self.finish_current_table()
            return

        if order["status"] in {
            "DELIVERED",
            "COMPLETED"
        }:

            self.get_logger().info(
                f"Customer accepted order {self.current_order_id}."
            )

            self.finish_current_table()
            return

        deadline = order.get(
            "customer_confirmation_deadline"
        )

        if deadline is None:
            deadline = self.wait_deadline

        if deadline is None:
            return

        if time.time() >= deadline:

            manager.update_order_fields(
                self.current_order_id,
                {
                    "customer_confirmation_timed_out": True,
                    "customer_confirmation_timeout_at": time.time()
                }
            )

            self.get_logger().warning(
                f"Customer confirmation timed out for "
                f"order {self.current_order_id}."
            )

            self.finish_current_table()

    # --------------------------------------------------
    # FINISH CURRENT TABLE
    # --------------------------------------------------

    def finish_current_table(self):

        self.current_order_id = None
        self.wait_deadline = None

        self.state = "DELIVERING_BATCH"

        self.deliver_next_table()

    # --------------------------------------------------
    # CANCELLATION DURING NAVIGATION
    # --------------------------------------------------

    def check_navigation_cancellation(self):

        if not self.navigation_busy:
            return

        if self.cancel_pending:
            return

        if self.current_goal_handle is None:
            return

        if self.navigation_purpose == "KITCHEN":

            valid_orders = [
                oid
                for oid in self.batch_orders
                if (
                    self.get_order(oid) is not None
                    and self.get_order(oid)["status"] != "CANCELLED"
                )
            ]

            if not valid_orders:

                self.cancel_pending = True

                self.current_goal_handle.cancel_goal_async()

                self.get_logger().warning(
                    "All batch orders cancelled while travelling "
                    "to kitchen. Cancelling navigation."
                )

        elif self.navigation_purpose == "TABLE":

            order = self.get_order(
                self.current_order_id
            )

            if order is None or order["status"] == "CANCELLED":

                self.cancel_pending = True

                self.current_goal_handle.cancel_goal_async()

                self.get_logger().warning(
                    "Current table order cancelled. "
                    "Cancelling navigation."
                )

    # --------------------------------------------------
    # HANDLE CANCELLED NAVIGATION
    # --------------------------------------------------

    def handle_cancelled_navigation(self, purpose):

        self.cancel_pending = False

        if purpose == "KITCHEN":

            self.update_robot_status(
                "WAITING",
                "UNKNOWN"
            )

            self.navigate_to(
                "home",
                "HOME"
            )

        elif purpose == "TABLE":

            self.finish_current_table()

    # --------------------------------------------------
    # NAVIGATION FAILURE
    # --------------------------------------------------

    def navigation_failed(self):

        self.navigation_busy = False

        self.current_goal_handle = None

        self.get_logger().error(
            "Navigation failed. Delivery controller is stopping "
            "this batch to avoid incorrect delivery."
        )

        self.update_robot_status(
            "NAVIGATION_FAILED",
            self.get_location_label()
        )

        self.state = "ERROR"

    # --------------------------------------------------
    # MAIN CONTROL LOOP
    # --------------------------------------------------

    def control_loop(self):

        if self.state == "ERROR":
            return

        if self.pending_action is not None:

            location, purpose = self.pending_action

            if self.nav_client.server_is_ready():

                self.pending_action = None

                self.navigate_to(
                    location,
                    purpose
                )

        if self.state == "IDLE":

            self.start_batch()

        elif self.state == "TO_KITCHEN":

            self.collect_new_orders()

        elif self.state == "WAIT_PREPARATION":

            self.check_kitchen_orders()

        elif self.state == "WAIT_KITCHEN_CONFIRM":

            self.check_kitchen_confirmation()

        elif self.state == "WAIT_CUSTOMER":

            self.check_customer_confirmation()

        self.check_navigation_cancellation()

    # --------------------------------------------------
    # LOCATION LABEL
    # --------------------------------------------------

    def get_location_label(self):

        if self.current_target is not None:
            return self.current_target.upper()

        return "UNKNOWN"

    # --------------------------------------------------
    # RESET BATCH
    # --------------------------------------------------

    def reset_batch(self):

        self.batch_orders = set()

        self.delivery_queue = []

        self.current_order_id = None

        self.current_target = None

        self.navigation_purpose = None

        self.loading_started = False

        self.wait_deadline = None

        self.pending_action = None

        self.cancel_pending = False

        self.state = "IDLE"

    # --------------------------------------------------
    # SHUTDOWN
    # --------------------------------------------------

    def destroy_node(self):

        self.update_robot_status(
            "CONTROLLER_STOPPED",
            self.get_location_label()
        )

        super().destroy_node()


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main(args=None):

    rclpy.init(args=args)

    node = CafeDelivery()

    try:

        rclpy.spin(node)

    except KeyboardInterrupt:

        node.get_logger().info(
            "Delivery controller interrupted."
        )

    finally:

        node.destroy_node()

        rclpy.shutdown()


if __name__ == "__main__":

    main()
