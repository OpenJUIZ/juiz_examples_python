"""接続の case のサンプル (juiz 0.7.0 から): 巡回するロボットが「次にすること」を返し、接続が流し先を選ぶ。

    patrol_python_step (patrol0 の ContainerProcess、10 Hz) -> Action | None (= union { null, Relocalize, Hold })
        1 m 走るごとに Relocalize、模擬的な障害物が前にいる周期は Hold、ほかの周期は None (値なし)
      --push, case: examples.navigation.Relocalize--> relocalize_action_python の hint  (Relocalize のときだけ動く)
      --push, case: examples.navigation.Hold      --> hold_action_python の hold        (Hold のときだけ動く)

patrol_python_step はどの種類の結果かを値で返すだけで、どこを動かすかは接続の case が決める。
case の接続には包みを外した中身 (Relocalize や Hold のレコード) が届く。

型は types/navigation.jidl から `juiz idl -g python -o gen types/navigation.jidl` で作ったもの (gen/)。
Action は生成された `Relocalize | Hold` で、null を含むので戻り値は `Action | None`。
"""

import math

from juiz import juiz_container, juiz_container_process, juiz_process
from examples.geometry import Point2D, Pose2D, Twist2D
from examples.navigation import Action, Hold, Relocalize

# 模擬的な障害物が前を横切る間隔 (周期の数)
OBSTACLE_EVERY = 30


class Patrol:
    """巡回するロボット: 推定位置と、前の Relocalize から走った距離と、周期の数を持つ"""

    def __init__(self):
        self.pose = Pose2D()
        self.distance = 0.0
        self.step = 0


@juiz_container
def patrol_python() -> Patrol:
    """巡回するロボット"""
    return Patrol()


@juiz_container_process(container_type="patrol_python")
def patrol_python_step(patrol, twist: Twist2D = Twist2D(linear=0.5, angular=0.2), dt: float = 0.1,
                       interval: float = 1.0) -> Action | None:
    """1 周期ぶん進み、次にすることを返す。
    障害物が前にいる周期は止まって Hold、1 m 走るごとに Relocalize、ほかの周期は None (値なし)"""
    patrol.step += 1
    if patrol.step % OBSTACLE_EVERY == 0:
        print(f"patrol_python: blocked at step {patrol.step}")
        return Hold(reason=f"obstacle ahead (step {patrol.step})")
    d = twist.linear * dt
    p = patrol.pose
    p.position.x += d * math.cos(p.theta)
    p.position.y += d * math.sin(p.theta)
    p.theta += twist.angular * dt
    patrol.distance += abs(d)
    if patrol.distance < interval:
        return None
    patrol.distance = 0.0
    print(f"patrol_python: relocalize at ({p.position.x:.2f}, {p.position.y:.2f})")
    return Relocalize(hint=Pose2D(position=Point2D(x=p.position.x, y=p.position.y), theta=p.theta,
                                  frame_id=p.frame_id))


@juiz_process
def relocalize_action_python(hint: Relocalize = Relocalize(hint=Pose2D())) -> str:
    """Relocalize のときだけ動く (case: examples.navigation.Relocalize の接続の先)。
    引数は union ではなく、包みを外した Relocalize のレコード"""
    message = f"relocalize_action_python: hint ({hint.hint.position.x:.2f}, {hint.hint.position.y:.2f})"
    print(message)
    return message


@juiz_process
def hold_action_python(hold: Hold = Hold()) -> str:
    """Hold のときだけ動く (case: examples.navigation.Hold の接続の先)"""
    message = f"hold_action_python: {hold.reason}"
    print(message)
    return message
