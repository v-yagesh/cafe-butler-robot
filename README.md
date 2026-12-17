# Café Butler – ROS 2 Based Autonomous Café Delivery Robot

A ROS 2-based autonomous café delivery robot simulation prototype designed to automate food ordering, kitchen coordination, and table-side delivery using autonomous mobile robot navigation.

## Project Overview

Café Butler is a simulation-based autonomous delivery system developed using **ROS 2 Humble, Gazebo, and Nav2**.

The system allows customers to place food orders through a touchscreen interface, enables kitchen staff to manage and confirm orders, and coordinates autonomous robot navigation to deliver orders to designated tables.

The project integrates robot simulation, autonomous navigation, order management, and graphical user interfaces into a single workflow.

**Note:** This project is a simulation prototype. The robot and café environment use simplified 3D models. Physical robot fabrication and real-world deployment are outside the current project scope.

## Project Demonstration

### 1. Customer Ordering and Kitchen Dashboard

![Customer Ordering and Kitchen Dashboard](<images/Screenshot from 2026-12-12 22-53-15.webp>)

### 2. Multiple Order Delivery

![Multiple Order Delivery](<images/Screenshot from 2026-12-13 00-00-11.webp>)

### 3. Café Map and Navigation using RViz2

![Café Map and Navigation](<images/Screenshot from 2026-12-13 09-51-58.webp>)

### 4. Customer Table Selection and Kitchen Dashboard

![Customer Table Selection and Kitchen Dashboard](<images/Screenshot from 2026-12-13 10-38-42.webp>)

## Key Features

- **Customer Touchscreen Interface:** Customers can browse the menu, select food items, choose a table, place orders, track order status, and confirm delivery.
- **Kitchen Dashboard:** Kitchen staff can view incoming orders, manage food preparation, and confirm orders when they are ready.
- **Order Management:** Handles order creation, unique order IDs, order status updates, cancellation, and persistent order storage.
- **Autonomous Navigation:** Uses ROS 2 Nav2 and AMCL for robot localization and navigation between predefined café locations.
- **Multi-Order Delivery:** Supports multiple orders and sequential delivery to different tables.
- **Delivery Confirmation:** Waits for kitchen and customer confirmation before proceeding with the delivery workflow.
- **Cancellation Handling:** Handles order cancellation during the delivery process.
- **Timeout Handling:** Manages unattended kitchen and customer confirmations using timeout mechanisms.

## System Workflow

1. Customer places an order through the touchscreen interface.
2. The order manager generates an order ID and stores the order.
3. Kitchen staff receive the order through the kitchen dashboard.
4. Once the food is prepared, kitchen staff confirm the order.
5. The robot navigates to the kitchen.
6. After collecting the order, the robot navigates to the designated table.
7. The customer confirms receipt of the order.
8. The robot proceeds with remaining deliveries or returns to its home position.

## System Architecture

| Component | Responsibility |
|---|---|
| Customer GUI | Food selection and order placement |
| Kitchen Dashboard | Order preparation and confirmation |
| Order Manager | Order storage, status management, and cancellation |
| Delivery Controller | Coordinates the delivery workflow |
| Navigation Node | Sends navigation goals to Nav2 |
| Nav2 | Autonomous navigation and path planning |
| AMCL | Robot localization |
| Gazebo | Robot and café environment simulation |
| RViz2 | Robot visualization and navigation monitoring |

## Technologies Used

| Category | Technologies |
|---|---|
| Operating System | Ubuntu 22.04 LTS |
| Robotics Middleware | ROS 2 Humble |
| Simulation | Gazebo |
| Navigation | Nav2, AMCL |
| Visualization | RViz2 |
| Robot Description | URDF, Xacro |
| Programming | Python |
| GUI Development | Tkinter |
| Configuration | YAML, JSON |
| Build System | CMake, Colcon |

## Project Structure

```text
cafe-butler-robot/
│
├── config/
│   ├── cafe_butler_nav2.yaml
│   ├── cafe_locations.yaml
│   └── cafe_orders.json
│
├── images/
│   ├── Screenshot from 2026-12-12 22-53-15.webp
│   ├── Screenshot from 2026-12-13 00-00-11.webp
│   ├── Screenshot from 2026-12-13 09-51-58.webp
│   └── Screenshot from 2026-12-13 10-38-42.webp
│
├── launch/
│   ├── cafe_butler.launch.py
│   ├── display.launch.py
│   ├── gazebo.launch.py
│   └── navigation.launch.py
│
├── maps/
│   ├── cafe_map.pgm
│   └── cafe_map.yaml
│
├── meshes/
├── rviz/
│
├── scripts/
│   ├── cafe_delivery.py
│   ├── cafe_kitchen_dashboard.py
│   ├── cafe_navigation.py
│   ├── cafe_order_manager.py
│   └── cafe_touchscreen.py
│
├── urdf/
│   ├── Butler.urdf.xacro
│   ├── Butler_core.xacro
│   ├── camera.xacro
│   ├── lidar.xacro
│   ├── inertial_macros.xacro
│   ├── gazebo_control.xacro
│   └── ros2_control.xacro
│
├── worlds/
│   └── cafe.world
│
├── CMakeLists.txt
├── package.xml
├── README.md
├── .gitignore
└── LICENSE
```

## Tested Simulation Scenarios

The delivery workflow was tested using the following scenarios:

1. **Single Order Delivery:** Robot travels from home to the kitchen, delivers the order to the designated table, and returns home.
2. **Kitchen Confirmation Timeout:** Robot handles an order that is not confirmed by kitchen staff within the configured timeout.
3. **Customer Confirmation Timeout:** Robot handles a delivery when the customer does not confirm receipt within the configured timeout.
4. **Cancellation During Navigation:** Handles order cancellation while the robot is navigating.
5. **Multiple Successful Orders:** Robot delivers multiple orders to different tables sequentially.
6. **Unattended Table:** Skips a table where the customer does not respond and continues with remaining deliveries.
7. **Multiple Orders with Cancellation:** Skips a cancelled order and continues delivering the remaining orders.

## Installation and Execution

### Prerequisites

- Ubuntu 22.04 LTS
- ROS 2 Humble
- Gazebo and required ROS-Gazebo integration packages
- Nav2
- AMCL
- RViz2
- Colcon build tools
- Python 3

### 1. Create a ROS 2 Workspace

```bash
mkdir -p ~/cafe_butler_ws/src
cd ~/cafe_butler_ws/src
```

### 2. Clone the Repository

```bash
git clone https://github.com/v-yagesh/cafe-butler-robot.git
```

### 3. Install Dependencies

```bash
cd ~/cafe_butler_ws

source /opt/ros/humble/setup.bash

rosdep install --from-paths src --ignore-src -r -y
```

### 4. Build the Package

```bash
colcon build --symlink-install
```

### 5. Source the Workspace

```bash
source ~/cafe_butler_ws/install/setup.bash
```

### 6. Launch the Simulation

```bash
ros2 launch cafe_butler_description cafe_butler.launch.py
```

**Note:** The launch command assumes all required dependencies are installed and the launch file is configured for the complete system. Additional GUI or process startup steps may be required depending on the launch configuration.

## Future Improvements

- Improve the robot's 3D model and café environment.
- Integrate real-time sensors for obstacle detection.
- Improve dynamic obstacle avoidance.
- Implement more advanced multi-order scheduling.
- Explore deployment on a physical mobile robot.
- Improve the customer and kitchen interfaces.

## License

This project is licensed under the Apache License 2.0. See the [LICENSE](LICENSE) file for details.

## Author

**Yagesh V.**

M.Tech – Robotics

GitHub: [@v-yagesh](https://github.com/v-yagesh)

---

*Developed as a ROS 2 autonomous mobile robot simulation project.*
