"""모터부 실행: robot_base 노드.

사용 예: ros2 launch robot_base base.launch.py [port:=/dev/pts/3] [encoders:=false]

encoders:=false  엔코더를 연결하지 않고 조종만 할 때.
  펌웨어의 속도 피드백(kp, ki)을 0으로 끄고, 목표 속도에 비례한 세기(kff × 목표 tick/s)로만 돌린다.
  엔코더가 없는데 피드백을 켜 두면 측정 속도가 계속 0이라 출력이 최대까지 올라간다.
  이때 /odom과 TF odom→base_link는 움직이지 않는다 (엔코더 tick이 변하지 않으므로).
  세기 계수는 open_loop_kff 인자로 주고, 실행 중에는 ros2 param set /robot_base kff 0.1 로 바꾼다.
  기본 0.075: tick/rev 1980 기준 무부하 최대(듀티 255, 0.46 m/s) 비례값 약 0.06에 정지 마찰 여유를 더했다.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchContext, LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

BOOL_VALUES = ('true', 'false')


def _launch_setup(context: LaunchContext) -> list[Node]:
    encoders = LaunchConfiguration('encoders').perform(context)
    if encoders not in BOOL_VALUES:
        raise RuntimeError(f'encoders:={encoders} 는 지원하지 않습니다. true 또는 false를 쓰세요.')

    params_file = os.path.join(
        get_package_share_directory('robot_base'), 'config', 'robot_base.yaml'
    )
    parameters: list = [params_file, {'port': LaunchConfiguration('port').perform(context)}]
    if encoders == 'false':
        open_loop_kff = float(LaunchConfiguration('open_loop_kff').perform(context))
        parameters.append({'kff': open_loop_kff, 'kp': 0.0, 'ki': 0.0})

    return [Node(
        package='robot_base',
        executable='diff_drive_bridge',
        name='robot_base',
        parameters=parameters,
        output='screen',
        respawn=True,
        respawn_delay=2.0,
    )]


def generate_launch_description() -> LaunchDescription:
    """robot_base 노드를 yaml 파라미터와 launch 인자로 실행한다. 시리얼 오류로 죽으면 2초 뒤 재시작."""
    return LaunchDescription([
        DeclareLaunchArgument(
            'port', default_value='/dev/ttyACM0', description='32u4 시리얼 포트'
        ),
        DeclareLaunchArgument(
            'encoders', default_value='true',
            description='엔코더 연결 여부. false면 속도 피드백을 끄고 세기만으로 돌린다',
        ),
        DeclareLaunchArgument(
            'open_loop_kff', default_value='0.075',
            description='encoders:=false 일 때 세기 계수 (듀티 = kff × 목표 tick/s). '
                        '로봇이 느리거나 제자리 회전이 안 되면 올린다',
        ),
        OpaqueFunction(function=_launch_setup),
    ])
