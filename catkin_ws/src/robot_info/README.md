# DDR Bomb — ROS 1 + ROS 2 Final Assignment (Part I & Part II)

This repository contains the ROS 1 packages (`robot_info` and `robotinfo_msgs`) for the **DDR Bomb** rhythm game and integrates Part II: custom ROS 1 services (`/user_score`, `/difficulty`), dynamic ROS 1 parameters (`/user_name`, `/change_player_color`, `/screen_param`), the unified launcher (`robot_info.launch`), and ROS 2 bridging via `ros1_bridge` to `robot_info2`.

---

## 1. Dependencies

- **OS:** Ubuntu 20.04 (WSL2 supported with X11/WSLg)
- **ROS 1:** ROS Noetic (`/opt/ros/noetic`)
- **ROS 2:** ROS Foxy (`/opt/ros/foxy`)
- **Additional packages:**
  ```bash
  sudo apt update
  sudo apt install -y python3-pygame xterm ros-foxy-ros1-bridge ros-foxy-rosbag2
  ```

> **Shell Sourcing Rule:** Never source ROS 1 and ROS 2 in the same terminal, **except** in the dedicated terminal running `ros1_bridge`.

---

## 2. Build Instructions

### ROS 1 Workspace (`~/catkin_ws`)

```bash
source /opt/ros/noetic/setup.bash
cd ~/catkin_ws
catkin_make
source ~/catkin_ws/devel/setup.bash
```

Verify the custom services:

```bash
rossrv show robotinfo_msgs/GetUserScore
rossrv show robotinfo_msgs/SetGameDifficulty
```

### ROS 2 Workspace (`~/ros2_ws`)

```bash
source /opt/ros/foxy/setup.bash
cd ~/ros2_ws
colcon build --packages-select robot_info2
colcon test --packages-select robot_info2 --event-handlers console_direct+
```

---

## 3. Running the Complete System (Terminal-by-Terminal)

### Terminal 1 — ROS 1 Launcher (All 4 ROS 1 Nodes)

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
roslaunch robot_info robot_info.launch
```

Optional launch arguments:
- `terminal_mode:=true` — launches `info_user_node.py` in `xterm` to enter the player profile in the terminal instead of the game window.
- `control_xterm:=true` — launches `control_node.py` in `xterm` using the `termios` keyboard backend (default uses the non-TTY X11 global hook).
- `language:=es` / `language_menu:=false` — skip or configure the initial language menu.

### Terminal 2 — `ros1_bridge` (Dynamic Bridge)

This is the **only** terminal that sources both ROS 1 and ROS 2:

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 run ros1_bridge dynamic_bridge
```

### Terminal 3 — ROS 2 Listener (`robot_info2_node`)

```bash
source /opt/ros/foxy/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 run robot_info2 robot_info2_node
```

### Terminal 4 — ROS 2 Bag Recording & Replay

Record `/keyboard_control` into `~/ros2_ws/src/robot_info2/bag_files/robot_info2.bag`:

```bash
source /opt/ros/foxy/setup.bash
source ~/ros2_ws/install/setup.bash
cd ~/ros2_ws/src/robot_info2/bag_files
ros2 bag record -o robot_info2.bag /keyboard_control
```

Press `Ctrl-C` after playing a round to finish writing the bag, then inspect or replay it:

```bash
ros2 bag info ~/ros2_ws/src/robot_info2/bag_files/robot_info2.bag
ros2 bag play ~/ros2_ws/src/robot_info2/bag_files/robot_info2.bag
```

### Terminal 5 — ROS 1 Services & Parameters

Change difficulty (only allowed during `phase1` — language/player selection or Welcome screen):

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash

rosservice call /difficulty "change_difficulty: 'easy'"
rosservice call /difficulty "change_difficulty: 'medium'"
rosservice call /difficulty "change_difficulty: 'hard'"
```

Query a player's percentage score:

```bash
rosservice call /user_score "username: 'player1'"
```

Inspect and dynamically update ROS 1 parameters:

```bash
rosparam get /user_name
rosparam get /screen_param
rosparam get /change_player_color

# Change player avatar & target arrow color live (1=Red, 2=Purple, 3=Blue)
rosparam set /change_player_color 1
rosparam set /change_player_color 2
rosparam set /change_player_color 3
```

---

## 4. Individual Node Commands (Without Launcher)

If running ROS 1 nodes individually across separate terminals (after `roscore`):

```bash
# Always source ROS 1 first:
source /opt/ros/noetic/setup.bash && source ~/catkin_ws/devel/setup.bash

rosrun robot_info info_user_node.py
rosrun robot_info game_node.py
rosrun robot_info control_node.py
rosrun robot_info result_node.py
```

---

## 5. Node-to-Node Communication Overview

| Kind | Name / Topic | Type | Direction / Owner |
| --- | --- | --- | --- |
| Topic | `/user_information` | `robotinfo_msgs/GameUserMsg` | `info_user_node` -> `game_node`, `result_game_node` |
| Topic | `/keyboard_control` | `std_msgs/String` | `control_node` -> `game_node`, `ros1_bridge` -> `robot_info2_node` |
| Topic | `/result_information` | `std_msgs/Int64` | `game_node` -> `result_game_node` |
| Service | `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | Caller -> `game_node` (succeeds only in `phase1`) |
| Service | `/user_score` | `robotinfo_msgs/GetUserScore` | `result_game_node` -> `game_node` (returns `%` score) |
| Service | `/info_user_node/submit_profile` | `std_srvs/Trigger` | `game_node` -> `info_user_node` (GUI form/player select) |
| Parameter | `/user_name` | `string` | Written by `game_node` |
| Parameter | `/change_player_color` | `int64` | Polled by `game_node` (`1`=Red, `2`=Purple, `3`=Blue) |
| Parameter | `/screen_param` | `string` | Updated by `game_node` (`phase1`, `phase2`, `phase3`) |

```
[info_user_node] --(/user_information: GameUserMsg)--> [game_node]
                 \                                     ^    |    \
                  \------------------------------> [result_game_node]
                                                       ^    |
                   <--(/user_score: GetUserScore)------+    | (/result_information: Int64)
                                                            v
[control_node] --(/keyboard_control: std_msgs/String)--> [game_node]
               \
                +--> [ros1_bridge] --(/keyboard_control: std_msgs/String)--> [robot_info2_node]
                                                                          \-> [ros2 bag record]
```

---

## 6. Extra (+1 pt): Bridging Custom Messages & Services (`ros1_bridge` from Source)

To bridge `robotinfo_msgs/GameUserMsg`, `robotinfo_msgs/GetUserScore`, and `robotinfo_msgs/SetGameDifficulty` between ROS 1 (`robotinfo_msgs`) and ROS 2 (`robot_info_msgs`), build `robot_info_msgs` in `~/ros2_ws` and `ros1_bridge` (`foxy` branch) from source in `~/bridge_ws`:

1. **Build `robot_info_msgs` (ROS 2-only shell):**
   ```bash
   source /opt/ros/foxy/setup.bash
   cd ~/ros2_ws
   colcon build --packages-select robot_info_msgs
   ```
2. **Build `ros1_bridge` from source (combined shell, exact order):**
   ```bash
   source /opt/ros/noetic/setup.bash
   source ~/catkin_ws/devel/setup.bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/local_setup.bash
   cd ~/bridge_ws
   MAKEFLAGS="-j4" colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure
   ```
3. **Verify mapped pairs & run the source-built bridge (Terminal 2):**
   ```bash
   source /opt/ros/noetic/setup.bash
   source ~/catkin_ws/devel/setup.bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/local_setup.bash
   source ~/bridge_ws/install/local_setup.bash

   ros2 run ros1_bridge dynamic_bridge --print-pairs | grep -E "robotinfo_msgs|robot_info_msgs"
   ros2 run ros1_bridge dynamic_bridge --bridge-all-topics
   ```
4. **Test bridged topics & services from a ROS 2-only shell:**
   ```bash
   source /opt/ros/foxy/setup.bash
   source ~/ros2_ws/install/setup.bash

   ros2 topic echo /user_information
   ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"
   ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: 'player1'}"
   ```
