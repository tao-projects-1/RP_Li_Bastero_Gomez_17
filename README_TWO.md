# Final Work - Second Part

This is the second-part submission of the Robot Programming final work.
It contains the ROS 1 packages, ROS 2 listener package, and a ROS 2 bag
recording for the complete game demonstration.

## Contents

```text
final/
  catkin_ws/src/
    robot_info/
    robotinfo_msgs/
  ros2_ws/src/
    robot_info2/
    robot_info_msgs/
  bag_files/
    robot_info2.bag/
  README_TWO.md
```

## ROS 1: Build

Use an Ubuntu environment with ROS 1 Noetic installed.

```bash
cd catkin_ws
catkin_make
source devel/setup.bash
```

## ROS 1: Run

Start the complete game with the launcher:

```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
roslaunch robot_info robot_info.launch
```

To enter player information in the terminal instead of the game window:

```bash
roslaunch robot_info robot_info.launch terminal_mode:=true
```

## ROS 1 Services

Set the difficulty during `phase1`:

```bash
rosservice call /difficulty "change_difficulty: 'medium'"
```

Query a player's percentage score:

```bash
rosservice call /user_score "username: 'player1'"
```

## ROS 2: Build

Use an Ubuntu environment with ROS 2 Foxy installed.

```bash
cd ros2_ws
source /opt/ros/foxy/setup.bash
colcon build --packages-select robot_info2 robot_info_msgs
source install/setup.bash
```

## ROS 1 to ROS 2 Bridge

Install the binary bridge:

```bash
sudo apt update
sudo apt install -y ros-foxy-ros1-bridge ros-foxy-rosbag2
```

In a terminal that sources both distributions:

```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run ros1_bridge dynamic_bridge
```

## ROS 2 Listener

In a ROS 2-only terminal:

```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run robot_info2 robot_info2_node
```

## Bag Recording

Record `/keyboard_control`:

```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 bag record -s sqlite3 -o bag_files/robot_info2.bag /keyboard_control
```

Inspect a bag:

```bash
ros2 bag info bag_files/robot_info2.bag
```

The submitted bag is stored at:

```text
bag_files/robot_info2.bag
```

It contains `std_msgs/msg/String` messages published on
`/keyboard_control`.
