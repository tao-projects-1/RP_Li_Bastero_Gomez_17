cmake_minimum_required(VERSION 3.0.2)
project(robot_info)

## Option 1 structure (PDF recommended): the reusable modules live in
## src/robot_info and the four ROS nodes live in scripts/.
find_package(catkin REQUIRED COMPONENTS
  rospy
  std_msgs
  robotinfo_msgs
)

catkin_python_setup()

catkin_package(
  CATKIN_DEPENDS rospy std_msgs robotinfo_msgs
)

catkin_install_python(PROGRAMS
  scripts/run_game.py
  scripts/info_user_node.py
  scripts/game_node.py
  scripts/control_node.py
  scripts/result_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)

include_directories(${catkin_INCLUDE_DIRS})
