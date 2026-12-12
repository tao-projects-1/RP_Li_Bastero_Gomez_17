# DDR Bomb: ROS 1 + ROS 2 Game Controlled by Nodes
 
A rhythm game (DDR Bomb) controlled through ROS nodes. The game is split into four ROS 1 nodes that communicate through topics, services and parameters, and a ROS 2 listener that receives the arrow-key commands through `ros1_bridge`.
 
Developed for the Robot Programming final assignment (Universidad Carlos III de Madrid).
 
## Table of Contents
 
- [Features](#features)
- [Repository Structure](#repository-structure)
- [Requirements](#requirements)
- [Installation and Build](#installation-and-build)
- [Usage](#usage)
- [Communication Overview](#communication-overview)
- [ROS 2 Bridge](#ros-2-bridge)
- [Rosbag Recording](#rosbag-recording)
- [Authors](#authors)
 
## Features
 
- Player profile input in the game window (default) or in a terminal (`terminal_mode:=true`).
- Keyboard control published as `std_msgs/String` (`LEFT`, `RIGHT`, `UP`, `DOWN`).
- Three game phases: Welcome, Game and Final, with transitions logged.
- Final score published as `std_msgs/Int64` and shown by the result node.
- Two ROS 1 services: `/user_score` (score percentage per user) and `/difficulty` (change difficulty in phase 1).
- Three ROS 1 parameters: `/user_name`, `/change_player_color`, `/screen_param`.
- One launch file that starts the complete ROS 1 game.
- ROS 2 listener node receiving `/keyboard_control` through `ros1_bridge`, with a recorded rosbag.
 
## Repository Structure
 
```
catkin_ws/src/
  robot_info/          ROS 1 package: nodes, launch file, game code
  robotinfo_msgs/      ROS 1 custom message and services
ros2_ws/src/
  robot_info2/         ROS 2 listener node (robot_info2_node)
  robot_info_msgs/     ROS 2 copy of the custom message and services
bag_files/
  robot_info2.bag/     rosbag2 recording of /keyboard_control
```
 
## Requirements
 
| Component | Version |
|---|---|
| OS | Ubuntu 20.04 |
| ROS 1 | ROS Noetic |
| ROS 2 | ROS 2 Foxy |
| Python | 3 |
 
System packages:
 
```bash
sudo apt update
sudo apt install -y python3-pygame xterm ros-foxy-ros1-bridge ros-foxy-rosbag2
```
 
`xterm` is only needed for terminal input (`terminal_mode:=true`) and `control_xterm:=true`.
 
> Do not source ROS 1 and ROS 2 in the same terminal, except the one running `ros1_bridge`.
 
## Installation and Build
 
### ROS 1 workspace
 
```bash
source /opt/ros/noetic/setup.bash
cd catkin_ws
catkin_make
source devel/setup.bash
```
 
### ROS 2 workspace
 
```bash
source /opt/ros/foxy/setup.bash
cd ros2_ws
colcon build --packages-select robot_info_msgs robot_info2
source install/setup.bash
```
 
## Usage
 
Each step runs in its own terminal.
 
### 1. Start the ROS 1 game
 
```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
roslaunch robot_info robot_info.launch
```
 
| Argument | Default | Description |
|---|---|---|
| `terminal_mode` | `false` | Enter player data in an xterm instead of the game window |
| `control_backend` | `auto` | Keyboard backend: `auto`, `x11`, `pynput` or `termios` |
| `control_xterm` | `false` | Run `control_node` in an xterm (`termios` backend) |
| `language` | `en` | Interface language: `en` or `es` |
| `language_menu` | `true` | Show the language menu |
| `welcome_seconds` | `3.0` | Time the Welcome screen stays on |
| `fps` | `60` | Game frame rate |
 
By default, the player enters name, username and age in the game window. To enter them in a terminal:
 
```bash
roslaunch robot_info robot_info.launch terminal_mode:=true
```
 
### 2. Start the ros1_bridge
 
This is the only terminal that sources both ROS 1 and ROS 2:
 
```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run ros1_bridge dynamic_bridge
```
 
### 3. Start the ROS 2 listener
 
```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run robot_info2 robot_info2_node
```
 
### 4. Record a rosbag (optional)
 
From the repository root:
 
```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 bag record -o bag_files/robot_info2.bag /keyboard_control
```
 
Inspect it with `ros2 bag info bag_files/robot_info2.bag`.
 
### Running nodes without the launch file
 
With `roscore` running:
 
```bash
rosrun robot_info info_user_node.py
rosrun robot_info game_node.py
rosrun robot_info control_node.py
rosrun robot_info result_node.py
```
 
The launch file is recommended, because it also sets the parameters.
 
### Game controls
 
- Setup screens: UP / DOWN to move, ENTER to confirm.
- Game: arrow keys.
- After GAME OVER: ENTER starts another round.
- ESC or closing the window quits.
 
### Data storage
 
Profiles and finished games are stored in SQLite at `~/.ros/ddr_bomb.sqlite3`. Set the `DDR_DB` environment variable to change the path.
 
## Communication Overview
 
| Type | Name | Message / service | Direction |
|---|---|---|---|
| Topic | `/user_information` | `robotinfo_msgs/GameUserMsg` | `info_user_node` → `game_node`, `result_game_node` |
| Topic | `/keyboard_control` | `std_msgs/String` | `control_node` → `game_node`, and → `robot_info2_node` via bridge |
| Topic | `/result_information` | `std_msgs/Int64` | `game_node` → `result_game_node` |
| Service | `/user_score` | `robotinfo_msgs/GetUserScore` | `result_game_node` (client) → `game_node` (server) |
| Service | `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | any client → `game_node` |
| Parameter | `/user_name` | string | written by `game_node` |
| Parameter | `/change_player_color` | int | 1 = Red, 2 = Purple, 3 = Blue |
| Parameter | `/screen_param` | string | `phase1`, `phase2`, `phase3` |
 
Message and service definitions:
 
```
GameUserMsg.msg:       string name / string username / int64 age
GetUserScore.srv:      string username --- int64 score
SetGameDifficulty.srv: string change_difficulty --- bool success
```
 
Examples:
 
```bash
rosservice call /difficulty "change_difficulty: 'medium'"   # only accepted in phase1
rosservice call /user_score "username: 'player1'"
rosparam get /screen_param
rosparam set /change_player_color 3
```
 
### Game phases
 
1. **Welcome:** `info_user_node` publishes the profile; `game_node` stores it and greets the player.
2. **Game:** `control_node` publishes movement commands; `game_node` moves the player.
3. **Final:** `game_node` publishes the final score on `/result_information`; `result_game_node` prints the result.
 
## ROS 2 Bridge
 
`ros1_bridge` forwards `/keyboard_control` from ROS 1 to ROS 2. `robot_info2_node` subscribes to it and logs each command.
 
`ros1_bridge` pairs interfaces by package and message name; it does not read a mapping file. Custom messages and services are bridged when `robotinfo_msgs` (ROS 1) and `robot_info_msgs` (ROS 2) are both sourced in the bridge terminal, using a `ros1_bridge` built from source. Check the pairs with:
 
```bash
ros2 run ros1_bridge dynamic_bridge --print-pairs | grep -E "robotinfo_msgs|robot_info_msgs"
```
 
## Rosbag Recording
 
`bag_files/robot_info2.bag` contains a rosbag2 recording of `/keyboard_control` (`std_msgs/String`), made with `ros2 bag record`.
 

 
