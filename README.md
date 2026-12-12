# DDR Bomb: ROS 1 + ROS 2 Robot Programming Final Assignment

A rhythm game (DDR Bomb) controlled through ROS nodes. The game is split into
four ROS 1 nodes that communicate through topics, services and parameters, and
a ROS 2 listener that receives the arrow-key commands through `ros1_bridge`.

```
catkin_ws/src/
  robot_info/          ROS 1 package: nodes, launcher, game code
  robotinfo_msgs/      ROS 1 custom message and services
ros2_ws/src/
  robot_info2/         ROS 2 listener node (robot_info2_node)
  robot_info_msgs/     ROS 2 copy of the custom interfaces + ros1_bridge mapping
bag_files/
  robot_info2.bag/     rosbag2 recording of /keyboard_control
README_TWO.md          Part II notes
```

---

## 1. Dependencies

| Component | Version |
|---|---|
| OS | Ubuntu 20.04 |
| ROS 1 | ROS Noetic (`/opt/ros/noetic`) |
| ROS 2 | ROS 2 Foxy (`/opt/ros/foxy`) |
| Python | 3 |

Install the system packages:

```bash
sudo apt update
sudo apt install -y python3-pygame xterm ros-foxy-ros1-bridge ros-foxy-rosbag2
```

`xterm` is only used by the optional `terminal_mode` and `control_xterm`
launch arguments.

> **Shell rule:** do not source ROS 1 and ROS 2 in the same terminal, except in
> the one terminal that runs `ros1_bridge`.

---

## 2. Build

### ROS 1 workspace

```bash
source /opt/ros/noetic/setup.bash
cd catkin_ws
catkin_make
source devel/setup.bash
```

`catkin_make` creates the top-level `src/CMakeLists.txt` link by itself.

Check the custom services:

```bash
rossrv show robotinfo_msgs/GetUserScore
rossrv show robotinfo_msgs/SetGameDifficulty
```

### ROS 2 workspace

```bash
source /opt/ros/foxy/setup.bash
cd ros2_ws
colcon build --packages-select robot_info2
source install/setup.bash
```

---

## 3. Running the game

Run each step in its own terminal.

### Terminal 1: ROS 1 launcher (starts the four ROS 1 nodes)

```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
roslaunch robot_info robot_info.launch
```

Optional launch arguments:

| Argument | Default | Meaning |
|---|---|---|
| `terminal_mode:=true` | `false` | Enter name, username and age in an xterm instead of the game window |
| `control_backend:=auto` | `auto` | Keyboard backend of `control_node`: `auto`, `x11`, `pynput` or `termios` |
| `control_xterm:=true` | `false` | Run `control_node` in an xterm with the `termios` backend |
| `language:=en` | `en` | Interface language (`en` or `es`) |
| `language_menu:=false` | `true` | Skip the language menu |
| `welcome_seconds:=3.0` | `3.0` | How long the Welcome screen stays on |
| `fps:=60` | `60` | Game frame rate |

Example with terminal input:

```bash
roslaunch robot_info robot_info.launch terminal_mode:=true
```

### Terminal 2: ros1_bridge (the only terminal that sources both ROS 1 and ROS 2)

```bash
source /opt/ros/noetic/setup.bash
source catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run ros1_bridge dynamic_bridge
```

### Terminal 3: ROS 2 listener

```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run robot_info2 robot_info2_node
```

It logs every `/keyboard_control` command it receives.

### Terminal 4: ROS 2 rosbag recording (optional)

```bash
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
cd ros2_ws/src/robot_info2/bag_files
ros2 bag record -o robot_info2.bag /keyboard_control
```

Press `Ctrl-C` after playing to finish the recording. Inspect it with:

```bash
ros2 bag info robot_info2.bag
```

### Game controls

- Setup screens (language, player, profile form): UP / DOWN to move, ENTER to confirm.
- Game: arrow keys (LEFT, DOWN, UP, RIGHT).
- After GAME OVER: ENTER starts another round.
- ESC or closing the window quits.

---

## 4. Running the nodes individually (without the launcher)

With `roscore` running, in separate terminals:

```bash
rosrun robot_info info_user_node.py
rosrun robot_info game_node.py
rosrun robot_info control_node.py
rosrun robot_info result_node.py
```

`control_node` also accepts `_backend:=auto|x11|termios|pynput`.

---

## 5. Node-to-node communication

| Kind | Name | Type | Direction |
|---|---|---|---|
| Topic | `/user_information` | `robotinfo_msgs/GameUserMsg` | `info_user_node` → `game_node`, `result_game_node` |
| Topic | `/keyboard_control` | `std_msgs/String` | `control_node` → `game_node`, and via `ros1_bridge` → `robot_info2_node` |
| Topic | `/result_information` | `std_msgs/Int64` | `game_node` → `result_game_node` |
| Service | `/user_score` | `robotinfo_msgs/GetUserScore` | `result_game_node` (client) → `game_node` (server) |
| Service | `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | any caller → `game_node` |
| Service | `/info_user_node/submit_profile` | `std_srvs/Trigger` | `game_node` → `info_user_node` |
| Parameter | `/user_name` | string | written by `game_node` |
| Parameter | `/change_player_color` | int | set on `game_node`; 1 = Red, 2 = Purple, 3 = Blue |
| Parameter | `/screen_param` | string | written by `game_node`: `phase1`, `phase2`, `phase3` |

Message definitions:

```
GameUserMsg.msg:       string name / string username / int64 age
GetUserScore.srv:      string username --- int64 score
SetGameDifficulty.srv: string change_difficulty --- bool success
```

### Game phases

- **Phase 1 (Welcome):** `info_user_node` publishes the profile on `/user_information`. `game_node` stores it and shows the player's name.
- **Phase 2 (Game):** `control_node` publishes LEFT, RIGHT, UP or DOWN on `/keyboard_control`, and `game_node` moves the player.
- **Phase 3 (Final):** `game_node` publishes the final score as `Int64` on `/result_information`, and `result_game_node` prints the result.

### Calling the services

Change the difficulty. It is accepted while the game is in `phase1`:

```bash
rosservice call /difficulty "change_difficulty: 'medium'"
```

Get a player's percentage score:

```bash
rosservice call /user_score "username: 'player1'"
```

Read and change parameters:

```bash
rosparam get /user_name
rosparam get /screen_param
rosparam set /change_player_color 3
```

---

## 6. ROS 2 bridge

`ros1_bridge` forwards `/keyboard_control` from ROS 1 to ROS 2, and the ROS 2
node `robot_info2_node` subscribes to it.

The custom messages and services can be bridged too. `robot_info_msgs`
contains the ROS 2 definitions, and `mapping_rules.yaml` maps them to the ROS 1
`robotinfo_msgs` package. This part needs a `ros1_bridge` built from source.

Check the mappings:

```bash
ros2 run ros1_bridge dynamic_bridge --print-pairs | grep -E "robotinfo_msgs|robot_info_msgs"
```
