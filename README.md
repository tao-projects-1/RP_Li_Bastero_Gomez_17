# DDR Bomb: ROS 1 + ROS 2 Game Controlled by Nodes

A rhythm game (DDR Bomb) controlled through ROS nodes. The game is split into four ROS 1 nodes that communicate through topics, services and parameters. A ROS 2 listener receives the arrow-key commands through `ros1_bridge`.

Developed for the Robot Programming final assignment (Universidad Carlos III de Madrid).

## Table of Contents

- [Features](#features)
- [Repository Structure](#repository-structure)
- [Requirements](#requirements)
- [Installation and Build](#installation-and-build)
- [Building ros1_bridge with custom mappings](#building-ros1_bridge-with-custom-mappings)
- [Usage](#usage)
- [Communication Overview](#communication-overview)
- [Data Storage](#data-storage)
- [ROS 2 Bridge](#ros-2-bridge)
- [Rosbag Recording](#rosbag-recording)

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
  robot_info_msgs/     ROS 2 copy of the custom message and services,
                       plus mapping_rules.yaml for ros1_bridge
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

- `ros-foxy-ros1-bridge` is the pre-built (binary) bridge. It is enough for `/keyboard_control` (`std_msgs/String`). It does **not** include the custom message and service mappings of this project. For those, follow [Building ros1_bridge with custom mappings](#building-ros1_bridge-with-custom-mappings).
- `xterm` is only needed for terminal input (`terminal_mode:=true`) and `control_xterm:=true`.

> Do not source ROS 1 and ROS 2 in the same terminal, except the terminal that runs `ros1_bridge`.

## Installation and Build

### ROS 1 workspace

```bash
source /opt/ros/noetic/setup.bash
cd catkin_ws
catkin_make
source devel/setup.bash
cd ..
```

### ROS 2 workspace

```bash
source /opt/ros/foxy/setup.bash
cd ros2_ws
colcon build --packages-select robot_info_msgs robot_info2
source install/setup.bash
cd ..
```

Build `robot_info_msgs` before building the bridge, because the bridge reads its mapping file at build time.

## Building ros1_bridge with custom mappings

This section is needed only for the custom message and service bridging (the extra part of the assignment). The mapping rules in `ros2_ws/src/robot_info_msgs/mapping_rules.yaml` are read **when the bridge is compiled**, not at run time. A bridge that was installed as a binary package does not contain them, so it must be built from source.

Build order: ROS 1 workspace, then ROS 2 workspace, then the bridge. Both workspaces must be sourced before the bridge is built.

```bash
# 1. ROS 1 workspace (provides robotinfo_msgs)
source /opt/ros/noetic/setup.bash
cd catkin_ws && catkin_make && source devel/setup.bash && cd ..

# 2. ROS 2 workspace (provides robot_info_msgs and robot_info2)
source /opt/ros/foxy/setup.bash
cd ros2_ws && colcon build --packages-select robot_info_msgs robot_info2 && source install/setup.bash && cd ..

# 3. Bridge source (official ros1_bridge, foxy branch)
mkdir -p ~/bridge_ws/src
git clone -b foxy https://github.com/ros2/ros1_bridge.git ~/bridge_ws/src/ros1_bridge

# 4. Build the bridge from source, with steps 1 and 2 sourced in this terminal
cd ~/bridge_ws
MAKEFLAGS="-j4" colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure
source install/local_setup.bash
cd ..
```

Verify that the custom mappings were compiled in:

```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/local_setup.bash
source ~/bridge_ws/install/local_setup.bash

ros2 run ros1_bridge dynamic_bridge --print-pairs | grep -E "robotinfo_msgs|robot_info_msgs"
```

The output should list `GameUserMsg`, `GetUserScore` and `SetGameDifficulty`. If nothing is printed, the bridge was not built from source with both workspaces sourced.

> If you rebuild `robot_info_msgs`, rebuild the bridge too (`--cmake-force-configure`).

## Usage

Each step runs in its own terminal.

### 1. Start the ROS 1 game

```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
roslaunch robot_info robot_info.launch
```

`roslaunch` starts `roscore` automatically.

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
source ros2_ws/install/local_setup.bash
source ~/bridge_ws/install/local_setup.bash
ros2 run ros1_bridge dynamic_bridge
```

If you only need `/keyboard_control`, the binary bridge also works:

```bash
ros2 run ros1_bridge dynamic_bridge
```

### 3. Start the ROS 2 listener

```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run robot_info2 robot_info2_node
```

Each received command is logged with a counter.

### 4. Record a rosbag (optional)

Run this from the repository root, while the bridge is running. A bag directory with the same name must not exist, so remove the old one first:

```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
rm -rf bag_files/robot_info2.bag
ros2 bag record -o bag_files/robot_info2.bag /keyboard_control
```

Stop with Ctrl-C. Inspect the result with:

```bash
ros2 bag info bag_files/robot_info2.bag
```

### Alternative: run_game.py

`run_game.py` starts `roscore` (if needed) and all four nodes in one command, without the launch file:

```bash
rosrun robot_info run_game.py
```

Useful options:

- `--name "Ana" --username an --age 21`: skip the window input and use a profile from the command line.
- `--keep-data`: keep the database when the program closes (see [Data Storage](#data-storage)).
- `--language es`, `--keys none`, `--fps 60`, `--terminal-input`.

### Running nodes manually

With `roscore` running and the workspace sourced:

```bash
rosrun robot_info info_user_node.py
rosrun robot_info game_node.py
rosrun robot_info control_node.py
rosrun robot_info result_node.py
```

Without the launch file, the parameters `/user_name`, `/change_player_color` and `/screen_param` are not set in advance. `game_node` creates them when it starts.

### Game controls

- Setup screens: UP / DOWN to move, ENTER to confirm.
- Game: arrow keys.
- After GAME OVER: ENTER starts another round.
- ESC or closing the window quits.

## Communication Overview

| Type | Name | Message / service | Direction |
|---|---|---|---|
| Topic | `/user_information` | `robotinfo_msgs/GameUserMsg` | `info_user_node` → `game_node`, `result_game_node` |
| Topic | `/keyboard_control` | `std_msgs/String` | `control_node` → `game_node`, and → `robot_info2_node` via bridge |
| Topic | `/result_information` | `std_msgs/Int64` | `game_node` → `result_game_node` |
| Service | `/user_score` | `robotinfo_msgs/GetUserScore` | `result_game_node` (client) → `game_node` (server) |
| Service | `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | any client → `game_node` |
| Service (internal) | `/info_user_node/submit_profile` | `std_srvs/Trigger` | `game_node` (client) → `info_user_node` (server) |
| Parameter | `/user_name` | string | written by `game_node` |
| Parameter | `/change_player_color` | int | 1 = Red, 2 = Purple, 3 = Blue |
| Parameter | `/screen_param` | string | `phase1`, `phase2`, `phase3` |

Message and service definitions:

```
GameUserMsg.msg:       string name / string username / int64 age
GetUserScore.srv:      string username --- int64 score
SetGameDifficulty.srv: string change_difficulty --- bool success
```

Notes:

- `/difficulty` accepts `easy`, `medium` or `hard`. It only works in phase 1 (the setup and welcome screens). Otherwise it returns `success: false`.
- `/user_score` returns a percentage. For the player currently in the game, it is the live score percentage. For other players, it is their best score compared with the best score of all players in the database. Unknown usernames return `0`.

Examples:

```bash
rosservice call /difficulty "change_difficulty: 'medium'"
rosservice call /user_score "username: 'player1'"
rosparam get /screen_param
rosparam set /change_player_color 3
```

### Game phases

1. **Welcome:** `info_user_node` publishes the profile; `game_node` stores it and greets the player.
2. **Game:** `control_node` publishes movement commands; `game_node` moves the player.
3. **Final:** `game_node` publishes the final score on `/result_information`; `result_game_node` prints the result.

`game_node` logs these messages when the phases change: `Welcome phase started.`, `Game phase started.`, `Final phase reached, calculating score.`

## Data Storage

Profiles and finished games are stored in SQLite. The default file is `~/.ros/ddr_bomb.sqlite3`. To change it:

- set the environment variable `DDR_DB`, or
- pass the ROS parameter `_db_path:=<file>` to a node, or
- pass `--db <file>` to `run_game.py`.

Behaviour differs by launcher:

- `roslaunch robot_info robot_info.launch` keeps the database between runs.
- `run_game.py` wipes the database when the program is closed (window closed, ESC or Ctrl-C), unless `--keep-data` is given.

## ROS 2 Bridge

`ros1_bridge` forwards `/keyboard_control` from ROS 1 to ROS 2. `robot_info2_node` subscribes to it and logs each command.

Custom messages and services are bridged with the mappings in `ros2_ws/src/robot_info_msgs/mapping_rules.yaml`:

- The file is exported in `robot_info_msgs/package.xml` with `<ros1_bridge mapping_rules="mapping_rules.yaml"/>`.
- It is installed by `robot_info_msgs/CMakeLists.txt`.
- The bridge reads it when it is compiled. The bridge must therefore be built from source, after both workspaces are built and sourced (see [Building ros1_bridge with custom mappings](#building-ros1_bridge-with-custom-mappings)).

The three ROS 1 and ROS 2 interface pairs (`GameUserMsg`, `GetUserScore`, `SetGameDifficulty`) are identical, so the bridge would also pair them automatically by name. The mapping file makes the pairing explicit.

## Rosbag Recording

`bag_files/robot_info2.bag` contains a rosbag2 recording of `/keyboard_control` (`std_msgs/String`), made with `ros2 bag record`. It was recorded from ROS 2 through the bridge.

To record a new bag, see [Rosbag Recording step 4](#4-record-a-rosbag-optional).
