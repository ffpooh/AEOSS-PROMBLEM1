"""质量预处理裁剪模块。

实现非对称分段线性质量函数，根据q_min裁剪无效时间窗。
"""

from typing import Dict, Optional, Tuple
from data_parser import Task, TimeWindow


def quality_function(tc: float, t_star: float, tc_min: float, tc_max: float) -> float:
    """计算中心时刻tc对应的观测质量。

    质量函数：星下点t*处质量=10，两端(tc_min, tc_max)处质量=1。
    - tc ≤ t*: q(tc) = 10 - kL * (t* - tc), kL = 9/(t* - tc_min)
    - tc > t*: q(tc) = 10 - kR * (tc - t*), kR = 9/(tc_max - t*)
    """
    if tc_max - tc_min < 1e-6:
        # 区间极小，质量取决于tc是否接近t_star
        return 10.0 if abs(tc - t_star) < 1.0 else 1.0

    # 将t_star限制在[tc_min, tc_max]内
    t_star_clamped = max(tc_min, min(tc_max, t_star))

    if tc <= t_star_clamped:
        span = t_star_clamped - tc_min
        if span < 1e-6:
            return 10.0 if abs(tc - t_star_clamped) < 1.0 else 1.0
        kL = 9.0 / span
        return 10.0 - kL * (t_star_clamped - tc)
    else:
        span = tc_max - t_star_clamped
        if span < 1e-6:
            return 10.0 if abs(tc - t_star_clamped) < 1.0 else 1.0
        kR = 9.0 / span
        return 10.0 - kR * (tc - t_star_clamped)


def compute_effective_interval(tw: TimeWindow, q_min: float,
                                obs_duration: float = None) -> Optional[Tuple[float, float]]:
    """计算单个时间窗经质量裁剪后的有效中心时刻区间。

    参数:
        tw: 时间窗
        q_min: 最低质量要求
        obs_duration: 观测持续时间（来自Task.duration），若为None则使用tw.obs_duration

    返回 (tc_eff_min, tc_eff_max) 或 None(若有效区间为空)。
    """
    dur = obs_duration if obs_duration is not None else tw.obs_duration
    tc_min = tw.start + dur / 2.0
    tc_max = tw.end - dur / 2.0

    if tc_max < tc_min:
        return None  # 时间窗太短，无法执行观测

    t_star = tw.t_star
    # 将t_star限制在[tc_min, tc_max]
    t_star_clamped = max(tc_min, min(tc_max, t_star))

    # 最大质量是10(在t_star处)
    if q_min > 10.0:
        return None
    if q_min <= 1.0:
        return (tc_min, tc_max)  # 所有位置都满足

    # 由 q(tc) >= q_min 求解有效区间
    # 左侧: tc ≤ t_star, q = 10 - kL*(t_star - tc) >= q_min
    # => tc >= t_star - (10 - q_min)/kL
    left_span = t_star_clamped - tc_min
    if left_span > 1e-6:
        kL = 9.0 / left_span
        tc_eff_left = t_star_clamped - (10.0 - q_min) / kL
    else:
        tc_eff_left = t_star_clamped

    # 右侧: tc > t_star, q = 10 - kR*(tc - t_star) >= q_min
    # => tc <= t_star + (10 - q_min)/kR
    right_span = tc_max - t_star_clamped
    if right_span > 1e-6:
        kR = 9.0 / right_span
        tc_eff_right = t_star_clamped + (10.0 - q_min) / kR
    else:
        tc_eff_right = t_star_clamped

    # 裁剪到[tc_min, tc_max]
    tc_eff_min = max(tc_min, tc_eff_left)
    tc_eff_max = min(tc_max, tc_eff_right)

    if tc_eff_max < tc_eff_min:
        return None

    return (tc_eff_min, tc_eff_max)


def preprocess_quality(tasks: Dict[int, Task]) -> int:
    """对所有任务的时间窗进行质量预处理裁剪。

    计算有效开始时间区间 [s_eff_min, s_eff_max]，
    删除不满足质量要求的时间窗。

    返回被删除的时间窗数量。
    """
    removed = 0
    for task in tasks.values():
        valid_tws = []
        obs_dur = task.duration  # 使用任务的观测持续时间
        for tw in task.time_windows:
            result = compute_effective_interval(tw, task.q_min, obs_duration=obs_dur)
            if result is not None:
                tc_eff_min, tc_eff_max = result
                tw.s_eff_min = tc_eff_min - obs_dur / 2.0
                tw.s_eff_max = tc_eff_max - obs_dur / 2.0
                valid_tws.append(tw)
            else:
                removed += 1
        task.time_windows = valid_tws
    return removed
