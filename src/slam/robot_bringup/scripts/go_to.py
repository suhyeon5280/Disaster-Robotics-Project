#!/usr/bin/env python3
"""지도 좌표로 Nav2 목표를 보내고 도착할 때까지 기다린다.

사용: ros2 run robot_bringup go_to <x> <y> [방향(도)]
  지도 원점 (0, 0) = 지도를 만들 때 로봇이 출발한 위치.
  x: 그때 로봇의 앞쪽이 +, y: 왼쪽이 +, 단위 m.
  방향: 도착했을 때 바라볼 방향. 0 = +x쪽, 90 = +y쪽 (시계 반대 방향이 +). 생략하면 0.
  Ctrl+C: 목표를 취소하고 로봇을 멈춘다.
"""

import argparse
import math
import sys
import time

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.action.client import ClientGoalHandle
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from rclpy.utilities import remove_ros_args

ACTION_NAME = 'navigate_to_pose'
MAP_FRAME = 'map'
SERVER_WAIT_S = 10.0
CANCEL_WAIT_S = 5.0
FEEDBACK_PRINT_PERIOD_S = 1.0


def yaw_to_quaternion_zw(yaw_deg: float) -> tuple[float, float]:
    """z축 회전 각도(도)를 쿼터니언의 (z, w)로 바꾼다."""
    half_rad = math.radians(yaw_deg) / 2
    return math.sin(half_rad), math.cos(half_rad)


class GoToClient(Node):
    """NavigateToPose 액션으로 목표 하나를 보내고 결과를 기다린다."""

    def __init__(self) -> None:
        super().__init__('go_to')
        self._client = ActionClient(self, NavigateToPose, ACTION_NAME)
        self._last_print_s = 0.0

    def run(self, x_m: float, y_m: float, yaw_deg: float) -> int:
        """목표를 보내고 끝날 때까지 기다린다. 도착하면 0, 그 밖에는 1을 반환한다."""
        if not self._client.wait_for_server(timeout_sec=SERVER_WAIT_S):
            print('Nav2에 연결할 수 없습니다. 자율주행(mode:=nav 또는 navigation.launch.py)이 '
                  '켜져 있는지 확인하세요.')
            return 1

        goal = NavigateToPose.Goal()
        # 시각(stamp)을 비워 두면 Nav2가 가장 최근 위치 기준으로 처리한다 (시뮬레이션/실물 공통).
        goal.pose.header.frame_id = MAP_FRAME
        goal.pose.pose.position.x = x_m
        goal.pose.pose.position.y = y_m
        goal.pose.pose.orientation.z, goal.pose.pose.orientation.w = yaw_to_quaternion_zw(yaw_deg)

        send_future = self._client.send_goal_async(goal, feedback_callback=self._on_feedback)
        rclpy.spin_until_future_complete(self, send_future)
        goal_handle: ClientGoalHandle = send_future.result()
        if not goal_handle.accepted:
            print('Nav2가 목표를 거부했습니다.')
            return 1
        print(f'출발 → ({x_m:.2f}, {y_m:.2f}), 도착 방향 {yaw_deg:.0f}°  (Ctrl+C: 취소)', flush=True)

        start_s = time.monotonic()
        # 출발 직후 피드백에는 이전 목표의 남은 거리가 들어 있을 수 있어 1초 뒤부터 출력한다.
        self._last_print_s = start_s
        result_future = goal_handle.get_result_async()
        try:
            rclpy.spin_until_future_complete(self, result_future)
        except KeyboardInterrupt:
            print('\n취소 중...', flush=True)
            cancel_future = goal_handle.cancel_goal_async()
            rclpy.spin_until_future_complete(self, cancel_future, timeout_sec=CANCEL_WAIT_S)
            print('취소했습니다. 로봇이 멈춥니다.')
            return 1

        elapsed_s = time.monotonic() - start_s
        status = result_future.result().status
        if status == GoalStatus.STATUS_SUCCEEDED:
            print(f'도착 ({elapsed_s:.1f}초)')
            return 0
        if status == GoalStatus.STATUS_CANCELED:
            print(f'취소됨 ({elapsed_s:.1f}초): 다른 목표가 들어왔거나 RViz에서 취소했습니다.')
            return 1
        print(f'실패 ({elapsed_s:.1f}초): 경로를 찾지 못했거나 막혔습니다. '
              '목표가 벽이나 장애물 위, 또는 그 30cm 안인지 확인하세요.')
        return 1

    def _on_feedback(self, message: NavigateToPose.Impl.FeedbackMessage) -> None:
        now_s = time.monotonic()
        if now_s - self._last_print_s < FEEDBACK_PRINT_PERIOD_S:
            return
        self._last_print_s = now_s
        feedback = message.feedback
        print(f'  남은 거리 {feedback.distance_remaining:.2f} m, '
              f'복구 동작 {feedback.number_of_recoveries}회', flush=True)


def main() -> None:
    """명령줄 인자를 읽어 목표를 보낸다."""
    parser = argparse.ArgumentParser(
        prog='go_to',
        description='지도 좌표로 이동한다. (0, 0) = 지도를 만들 때 출발한 위치, x = 그때의 앞, y = 왼쪽',
    )
    parser.add_argument('x', type=float, help='x [m]')
    parser.add_argument('y', type=float, help='y [m]')
    parser.add_argument('yaw', type=float, nargs='?', default=0.0,
                        help='도착 방향 [도], 0 = +x쪽, 90 = +y쪽 (생략하면 0)')
    args = parser.parse_args(remove_ros_args(sys.argv)[1:])

    # Ctrl+C 뒤에도 취소 요청을 보낼 수 있도록 rclpy의 기본 SIGINT 처리를 끈다.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = GoToClient()
    try:
        exit_code = node.run(args.x, args.y, args.yaw)
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    sys.exit(exit_code)


if __name__ == '__main__':
    main()
