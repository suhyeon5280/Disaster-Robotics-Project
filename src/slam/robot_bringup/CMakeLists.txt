cmake_minimum_required(VERSION 3.8)
project(robot_bringup)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY config launch rviz maps
  DESTINATION share/${PROJECT_NAME}
)

# ros2 run robot_bringup go_to <x> <y> [방향(도)]
install(
  PROGRAMS scripts/go_to.py
  DESTINATION lib/${PROJECT_NAME}
  RENAME go_to
)

ament_package()
