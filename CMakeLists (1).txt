cmake_minimum_required(VERSION 3.0.2)
project(robotinfo_msgs)

## Find catkin and any packages the messages depend on.
find_package(catkin REQUIRED COMPONENTS
  message_generation
  std_msgs
)

## Declare the messages shipped by this package.
add_message_files(
  FILES
  GameUserMsg.msg
)

## Declare the services shipped by this package.
add_service_files(
  FILES
  GetUserScore.srv
  SetGameDifficulty.srv
)

## Message generation must run after the dependencies are resolved.
generate_messages(
  DEPENDENCIES
  std_msgs
)

catkin_package(
  CATKIN_DEPENDS message_runtime std_msgs
)
