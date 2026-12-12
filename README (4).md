# `robot_info2` — ROS 2 Listener & `ros1_bridge` Integration

ROS 2 (`ament_python`, Foxy) package for Part II of the Robot Programming Final Assignment. It provides `robot_info2_node`, which subscribes to `/keyboard_control` (`std_msgs/msg/String`) bridged from ROS 1 via `ros1_bridge`, and a `bag_files/` folder for `rosbag2` recordings.

---

## 1. Dependencies

- ROS 2 Foxy (`/opt/ros/foxy`) with `rclpy`, `std_msgs`, `rosbag2`
- ROS 1 Noetic (`/opt/ros/noetic`) with `robot_info` and `robotinfo_msgs` built in `~/catkin_ws`
- Bridge package:
  ```bash
  sudo apt update
  sudo apt install -y ros-foxy-ros1-bridge ros-foxy-rosbag2
  ```

---

## 2. Build & Test (`~/ros2_ws`)

Always use a **ROS 2-only** shell (never source ROS 1 in the build/test shell):

```bash
source /opt/ros/foxy/setup.bash
cd ~/ros2_ws
colcon build --packages-select robot_info2
colcon test --packages-select robot_info2 --event-handlers console_direct+
```

---

## 3. Running with ROS 1 + `ros1_bridge`

1. **Terminal 1 (ROS 1 only):**
   ```bash
   source /opt/ros/noetic/setup.bash
   source ~/catkin_ws/devel/setup.bash
   roslaunch robot_info robot_info.launch
   ```
2. **Terminal 2 (ROS 1 + ROS 2 combined for `ros1_bridge` only):**
   ```bash
   source /opt/ros/noetic/setup.bash
   source ~/catkin_ws/devel/setup.bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/setup.bash
   ros2 run ros1_bridge dynamic_bridge
   ```
3. **Terminal 3 (ROS 2 only — listener node):**
   ```bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/setup.bash
   ros2 run robot_info2 robot_info2_node
   ```
4. **Terminal 4 (ROS 2 only — record rosbag):**
   ```bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/setup.bash
   cd ~/ros2_ws/src/robot_info2/bag_files
   ros2 bag record -o robot_info2.bag /keyboard_control
   ```

Replay or inspect the recorded bag:

```bash
ros2 bag info ~/ros2_ws/src/robot_info2/bag_files/robot_info2.bag
ros2 bag play ~/ros2_ws/src/robot_info2/bag_files/robot_info2.bag
```

---

## 4. Communication Flow

- `control_node` (ROS 1, `robot_info`) publishes `LEFT`, `RIGHT`, `UP`, `DOWN` as `std_msgs/String` on `/keyboard_control`.
- `ros1_bridge` (`dynamic_bridge`) bridges `/keyboard_control` from ROS 1 to ROS 2.
- `robot_info2_node` (ROS 2, `robot_info2`) subscribes to `/keyboard_control` (`std_msgs/msg/String`) and logs every received command.
- `ros2 bag record -o robot_info2.bag /keyboard_control` records the bridged messages into `bag_files/robot_info2.bag`.

---

## 5. Extra (+1 pt): Custom Messages & Services (`ros1_bridge` from Source)

To also bridge `robotinfo_msgs/GameUserMsg`, `robotinfo_msgs/GetUserScore`, and `robotinfo_msgs/SetGameDifficulty` via `robot_info_msgs`:

1. **Terminal 2 (use the source-built `~/bridge_ws` bridge):**
   ```bash
   source /opt/ros/noetic/setup.bash
   source ~/catkin_ws/devel/setup.bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/local_setup.bash
   source ~/bridge_ws/install/local_setup.bash

   ros2 run ros1_bridge dynamic_bridge --print-pairs | grep -E "robotinfo_msgs|robot_info_msgs"
   ros2 run ros1_bridge dynamic_bridge --bridge-all-topics
   ```
2. **Test from a ROS 2-only shell:**
   ```bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/setup.bash

   ros2 topic echo /user_information
   ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"
   ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: 'player1'}"
   ```
