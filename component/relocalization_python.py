"""条件付きデータフローのサンプル (juiz 0.6.0 から): 走った距離を積算し、一定の距離ごとに自己位置を直す。

    odometry_python_integrate (odometry0 の ContainerProcess、10 Hz) -> Pose2D | None
        走った距離が interval を超えた周期だけ、今の推定位置 (hint) を返す。ほかの周期は None (値なし)
      --apply--> relocalize_python の hint     (2 Hz の EC で、run_on: updated なので hint が届いた周期だけ動く)
    relocalize_python -> Pose2D
        衛星測位やカメラの代わりに、模擬的な世界から本当の位置を読んで返す
      --apply--> odometry_python_integrate の correction  (次の周期で推定位置を直す)

本物のロボットの代わりに、このファイルの中の模擬的な世界 (本当の位置) を使う。
odometry_python_integrate は世界の位置も同じ速度で動かすが、推定位置には向きの誤差 (drift) が乗るので、
走るほど本当の位置からずれていき、relocalize_python が直す。

型は types/geometry.jidl から `juiz idl -g python -o gen types/geometry.jidl` で作ったもの (gen/)。
"""

import math

from juiz import juiz_container, juiz_container_process, juiz_process
from examples.geometry import Point2D, Pose2D, Twist2D

# 推定位置の向きに毎秒乗る誤差 [rad/s] (オドメトリの誤差の代わり)
DRIFT = 0.05

# 模擬的な世界: ロボットの本当の位置
truth = Pose2D()


def moved(pose: Pose2D, twist: Twist2D, dt: float, drift: float) -> Pose2D:
    distance = twist.linear * dt
    return Pose2D(position=Point2D(x=pose.position.x + distance * math.cos(pose.theta),
                                   y=pose.position.y + distance * math.sin(pose.theta)),
                  theta=pose.theta + (twist.angular + drift) * dt,
                  frame_id=pose.frame_id)


def same_pose(a: Pose2D, b: Pose2D) -> bool:
    return (a.position.x, a.position.y, a.theta) == (b.position.x, b.position.y, b.theta)


class Odometry:
    """オドメトリ: 推定位置と、前の hint から走った距離を持つ"""

    def __init__(self):
        self.pose = Pose2D()
        self.distance = 0.0
        # 前に使った補正。apply で届いた値は引数に残るので、同じ補正を 2 度使わないように覚えておく
        self.last_correction = None


@juiz_container
def odometry_python() -> Odometry:
    """オドメトリ"""
    return Odometry()


@juiz_container_process(container_type="odometry_python")
def odometry_python_integrate(odometry, twist: Twist2D = Twist2D(linear=0.5, angular=0.2), dt: float = 0.1,
                              interval: float = 1.0, correction: Pose2D | None = None) -> Pose2D | None:
    """速度 twist で dt 秒動いた位置を積算する。走った距離が interval を超えた周期だけ推定位置 (hint) を返し、
    ほかの周期は None (値なし) を返す。correction は relocalize_python からの補正"""
    global truth
    if correction is not None and (odometry.last_correction is None
                                   or not same_pose(correction, odometry.last_correction)):
        print(f"odometry_python: corrected ({odometry.pose.position.x:.2f}, {odometry.pose.position.y:.2f}) -> "
              f"({correction.position.x:.2f}, {correction.position.y:.2f})")
        odometry.pose = correction
        odometry.last_correction = correction
    truth = moved(truth, twist, dt, 0.0)
    odometry.pose = moved(odometry.pose, twist, dt, DRIFT)
    odometry.distance += abs(twist.linear * dt)
    if odometry.distance < interval:
        return None
    odometry.distance = 0.0
    print(f"odometry_python: hint ({odometry.pose.position.x:.2f}, {odometry.pose.position.y:.2f})")
    return odometry.pose


@juiz_process
def relocalize_python(hint: Pose2D = Pose2D()) -> Pose2D:
    """自己位置を直す。衛星測位やカメラの代わりに、模擬的な世界から本当の位置を読んで返す"""
    fixed = Pose2D(position=Point2D(x=truth.position.x, y=truth.position.y), theta=truth.theta,
                   frame_id=hint.frame_id)
    print(f"relocalize_python: hint ({hint.position.x:.2f}, {hint.position.y:.2f}) -> "
          f"({fixed.position.x:.2f}, {fixed.position.y:.2f})")
    return fixed
