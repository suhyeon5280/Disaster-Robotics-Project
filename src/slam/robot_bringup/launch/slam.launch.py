"""SLAM: slam_toolbox 실시간 지도 작성. 시뮬레이션과 실물에 같이 쓴다.

/scan과 TF odom→base_link를 받아 /map과 TF map→odom을 낸다.
사용 예 (시뮬레이션): ros2 launch robot_bringup slam.launch.py use_sim_time:=true rviz:=true
지도 저장: ros2 run nav2_map_server map_saver_cli -f <경로/이름>

lidar_only:=true  엔코더가 없어서 odom→base_link가 움직이지 않을 때.
  slam_toolbox는 원래 odom이 일정 거리 이상 움직여야 새 스캔을 쓰는데, 이 조건을 없애고
  일정 시간마다 스캔을 써서 위치를 스캔 비교만으로 맞춘다. 로봇을 천천히 움직여야 한다.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext, LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

BOOL_VALUES = ('true', 'false')

# lidar_only:=true 일 때 slam_toolbox.yaml 위에 덮어쓰는 값
LIDAR_ONLY_OVERRIDES = {
    'minimum_travel_distance': 0.0,   # odom 이동량과 상관없이 스캔을 쓴다
    'minimum_travel_heading': 0.0,
    'minimum_time_interval': 0.2,     # 스캔(약 5.5Hz)을 거의 다 써서 스캔 사이 이동을 작게 한다
}


def _launch_setup(context: LaunchContext) -> list[Node]:
    lidar_only = LaunchConfiguration('lidar_only').perform(context)
    if lidar_only not in BOOL_VALUES:
        raise RuntimeError(f'lidar_only:={lidar_only} 는 지원하지 않습니다. true 또는 false를 쓰세요.')

    use_sim_time = LaunchConfiguration('use_sim_time').perform(context) == 'true'
    parameters: list = [
        LaunchConfiguration('slam_params_file').perform(context),
        {'use_sim_time': use_sim_time},
    ]
    if lidar_only == 'true':
        parameters.append(LIDAR_ONLY_OVERRIDES)

    return [Node(
        package='slam_toolbox',
        executable='async_slam_toolbox_node',
        name='slam_toolbox',
        output='screen',
        parameters=parameters,
    )]


def generate_launch_description() -> LaunchDescription:
    """slam_toolbox(online async)와 RViz(선택)를 실행한다."""
    share_dir = get_package_share_directory('robot_bringup')
    use_sim_time = LaunchConfiguration('use_sim_time')

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time', default_value='false', description='Gazebo 시계 사용 (시뮬레이션이면 true)'
        ),
        DeclareLaunchArgument(
            'slam_params_file',
            default_value=os.path.join(share_dir, 'config', 'slam_toolbox.yaml'),
            description='slam_toolbox 설정 파일',
        ),
        DeclareLaunchArgument(
            'lidar_only', default_value='false',
            description='엔코더 없이 스캔 비교만으로 위치를 맞춘다 (odom이 움직이지 않을 때)',
        ),
        DeclareLaunchArgument('rviz', default_value='false', description='지도 보기용 RViz 띄우기'),
        OpaqueFunction(function=_launch_setup),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', os.path.join(share_dir, 'rviz', 'slam.rviz')],
            parameters=[{'use_sim_time': use_sim_time}],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ])
