# `robot_info_msgs` — ROS 2 Custom Interfaces & `ros1_bridge` Mapping

ROS 2 (`ament_cmake`, Foxy) interface package for the **+1 pt Extra** requirement of Part II. It defines ROS 2 equivalents of the ROS 1 `robotinfo_msgs` interfaces and supplies `mapping_rules.yaml` so a source-built `ros1_bridge` can bridge them between ROS 1 (`robotinfo_msgs`) and ROS 2 (`robot_info_msgs`).

---

## 1. Interfaces & Mapping

| ROS 1 (`robotinfo_msgs`) | ROS 2 (`robot_info_msgs`) | Kind | Fields |
| --- | --- | --- | --- |
| `robotinfo_msgs/GameUserMsg` | `robot_info_msgs/msg/GameUserMsg` | Message | `string name`, `string username`, `int64 age` |
| `robotinfo_msgs/GetUserScore` | `robot_info_msgs/srv/GetUserScore` | Service | `string username` --- `int64 score` |
| `robotinfo_msgs/SetGameDifficulty` | `robot_info_msgs/srv/SetGameDifficulty` | Service | `string change_difficulty` --- `bool success` |

Mapping rules are declared in [mapping_rules.yaml](mapping_rules.yaml) and exported in [package.xml](package.xml) via `<ros1_bridge mapping_rules="mapping_rules.yaml"/>`.

---

## 2. Build & Verify `robot_info_msgs` (ROS 2-Only Shell)

```bash
source /opt/ros/foxy/setup.bash
cd ~/ros2_ws
colcon build --packages-select robot_info_msgs
source ~/ros2_ws/install/setup.bash

ros2 interface show robot_info_msgs/msg/GameUserMsg
ros2 interface show robot_info_msgs/srv/GetUserScore
ros2 interface show robot_info_msgs/srv/SetGameDifficulty
```

---

## 3. Build `ros1_bridge` from Source (`~/bridge_ws`)

Source **both** ROS 1 (`~/catkin_ws`) and ROS 2 (`~/ros2_ws`) in order, then build `ros1_bridge`:

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ~/ros2_ws/install/local_setup.bash

cd ~/bridge_ws
MAKEFLAGS="-j4" colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure
```

Verify all custom mappings are compiled into the bridge:

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ~/ros2_ws/install/local_setup.bash
source ~/bridge_ws/install/local_setup.bash

ros2 run ros1_bridge dynamic_bridge --print-pairs | grep -E "robotinfo_msgs|robot_info_msgs"
```
