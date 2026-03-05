"""转换时间计算模块。"""

import math


def compute_transition_angle(ra_i, rb_i, pa_i, pb_i, start_i,
                              ra_j, rb_j, pa_j, pb_j, start_j) -> float:
    """计算两个任务间的转换角度T。

    roll_i = ra_i * start_i + rb_i
    roll_j = ra_j * start_j + rb_j
    pitch_i = pa_i * start_i + pb_i
    pitch_j = pa_j * start_j + pb_j
    T = |roll_i - roll_j| + |pitch_i - pitch_j|
    """
    roll_i = ra_i * start_i + rb_i
    roll_j = ra_j * start_j + rb_j
    pitch_i = pa_i * start_i + pb_i
    pitch_j = pa_j * start_j + pb_j
    T = abs(roll_i - roll_j) + abs(pitch_i - pitch_j)
    return T


def compute_transition_time(T: float) -> float:
    """根据转换角度T计算转换时间(秒)。

    分段线性函数：
    T > 90:     T/3 + 22
    60 < T ≤ 90: T/2.5 + 16
    30 < T ≤ 60: T/2 + 10
    10 < T ≤ 30: T/1.5 + 5
    T ≤ 10:     35/3
    """
    if T > 90:
        return T / 3.0 + 22.0
    elif T > 60:
        return T / 2.5 + 16.0
    elif T > 30:
        return T / 2.0 + 10.0
    elif T > 10:
        return T / 1.5 + 5.0
    else:
        return 35.0 / 3.0


def get_transition_time(ra_i, rb_i, pa_i, pb_i, start_i,
                         ra_j, rb_j, pa_j, pb_j, start_j) -> float:
    """计算两个任务间的完整转换时间。"""
    T = compute_transition_angle(ra_i, rb_i, pa_i, pb_i, start_i,
                                  ra_j, rb_j, pa_j, pb_j, start_j)
    return compute_transition_time(T)
