"""VNS邻域结构模块。

N1 - 删除：随机移除一个任务
N2 - 插入：将未调度任务插入最佳位置
N3 - 时间窗切换：将任务切换到另一个可用时间窗
N4 - 交换：交换两个任务的序列位置
N5 - 时间微调：在有效区间内调整开始时间优化质量
N6 - 破坏-重建：移除k个连续任务，重新贪心插入
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import random
from typing import Optional
from vns.solution import Solution, ScheduledTask
from vns.chain_repair import chain_repair, forward_repair
from transition import get_transition_time
from quality_preprocessing import quality_function


def neighborhood_remove(sol: Solution, rng: random.Random) -> Optional[Solution]:
    """N1 - 随机移除一个已调度任务。"""
    if not sol.scheduled_task_ids:
        return None

    new_sol = sol.copy()
    # 随机选一条非空轨道
    non_empty = [(k, seq) for k, seq in new_sol.orbits.items() if seq]
    if not non_empty:
        return None

    orbit_id, seq = rng.choice(non_empty)
    idx = rng.randrange(len(seq))
    removed = seq.pop(idx)
    new_sol.scheduled_task_ids.discard(removed.task_id)
    return new_sol


def neighborhood_insert(sol: Solution, rng: random.Random,
                         beta: float = 0.1) -> Optional[Solution]:
    """N2 - 将一个未调度任务插入最佳可行位置。"""
    unscheduled = [
        t for t in sol.tasks.values()
        if t.task_id not in sol.scheduled_task_ids and t.time_windows
    ]
    if not unscheduled:
        return None

    task = rng.choice(unscheduled)
    new_sol = sol.copy()

    best_gain = -1.0
    best_insert = None

    for tw_idx, tw in enumerate(task.time_windows):
        orbit_id = tw.orbit_id
        if orbit_id < 0:
            continue
        seq = new_sol.orbits[orbit_id]

        for pos in range(len(seq) + 1):
            start = _try_insert_start(new_sol, orbit_id, pos, task.task_id, tw_idx)
            if start is None:
                continue

            tc = start + tw.obs_duration / 2.0
            tc_min = tw.start + tw.obs_duration / 2.0
            tc_max = tw.end - tw.obs_duration / 2.0
            q = quality_function(tc, tw.t_star, tc_min, tc_max)
            gain = task.priority * (1.0 + beta * q / 10.0)

            if gain > best_gain:
                best_gain = gain
                best_insert = (orbit_id, pos, tw_idx, start)

    if best_insert is None:
        return None

    orbit_id, pos, tw_idx, start = best_insert
    st = ScheduledTask(task.task_id, tw_idx, start)
    new_sol.orbits[orbit_id].insert(pos, st)
    new_sol.scheduled_task_ids.add(task.task_id)

    if not forward_repair(new_sol, orbit_id, pos + 1):
        return None

    return new_sol


def neighborhood_switch_tw(sol: Solution, rng: random.Random) -> Optional[Solution]:
    """N3 - 将已调度任务切换到另一个可用时间窗。"""
    candidates = []
    for k, seq in sol.orbits.items():
        for idx, st in enumerate(seq):
            task = sol.tasks[st.task_id]
            if len(task.time_windows) > 1:
                candidates.append((k, idx))

    if not candidates:
        return None

    orbit_id, idx = rng.choice(candidates)
    new_sol = sol.copy()
    st = new_sol.orbits[orbit_id][idx]
    task = new_sol.tasks[st.task_id]

    # 选一个不同的时间窗
    other_tws = [w for w in range(len(task.time_windows)) if w != st.tw_index]
    if not other_tws:
        return None

    new_tw_idx = rng.choice(other_tws)
    new_tw = task.time_windows[new_tw_idx]

    # 先移除
    new_sol.orbits[orbit_id].pop(idx)

    # 在新时间窗的轨道中找最佳位置
    new_orbit_id = new_tw.orbit_id
    if new_orbit_id < 0:
        return None

    best_start = None
    best_pos = None
    seq = new_sol.orbits[new_orbit_id]

    for pos in range(len(seq) + 1):
        start = _try_insert_start(new_sol, new_orbit_id, pos, task.task_id, new_tw_idx)
        if start is not None:
            if best_start is None:
                best_start = start
                best_pos = pos

    if best_pos is None:
        return None

    st_new = ScheduledTask(task.task_id, new_tw_idx, best_start)
    new_sol.orbits[new_orbit_id].insert(best_pos, st_new)

    if not forward_repair(new_sol, new_orbit_id, best_pos + 1):
        return None

    return new_sol


def neighborhood_swap(sol: Solution, rng: random.Random) -> Optional[Solution]:
    """N4 - 交换同一轨道内两个任务的位置。"""
    candidates = [(k, seq) for k, seq in sol.orbits.items() if len(seq) >= 2]
    if not candidates:
        return None

    orbit_id, seq = rng.choice(candidates)
    new_sol = sol.copy()
    seq = new_sol.orbits[orbit_id]

    i, j = sorted(rng.sample(range(len(seq)), 2))
    seq[i], seq[j] = seq[j], seq[i]

    # 重新计算开始时间
    for idx in range(len(seq)):
        task = new_sol.tasks[seq[idx].task_id]
        tw = task.time_windows[seq[idx].tw_index]
        earliest = tw.s_eff_min if tw.s_eff_min is not None else tw.start
        if idx > 0:
            prev_st = seq[idx - 1]
            prev_task = new_sol.tasks[prev_st.task_id]
            prev_tw = prev_task.time_windows[prev_st.tw_index]
            for _ in range(10):
                trans = get_transition_time(
                    prev_tw.ra, prev_tw.rb, prev_tw.pa, prev_tw.pb, prev_st.start_time,
                    tw.ra, tw.rb, tw.pa, tw.pb, earliest
                )
                new_earliest = max(earliest, prev_st.start_time + prev_tw.obs_duration + trans)
                if new_earliest - earliest < 0.001:
                    break
                earliest = new_earliest
            earliest = earliest + 0.1

        s_max = tw.s_eff_max if tw.s_eff_max is not None else tw.end - tw.obs_duration
        if earliest > s_max + 1e-6:
            return None
        if task.deadline is not None and earliest + tw.obs_duration > task.deadline + 1e-6:
            return None
        seq[idx].start_time = earliest

    if not new_sol._check_orbit_feasibility(orbit_id):
        return None

    return new_sol


def neighborhood_time_adjust(sol: Solution, rng: random.Random,
                              beta: float = 0.1) -> Optional[Solution]:
    """N5 - 时间微调：在有效区间内调整开始时间优化质量。

    将任务开始时间向星下点时刻方向微调。
    """
    candidates = []
    for k, seq in sol.orbits.items():
        for idx, st in enumerate(seq):
            candidates.append((k, idx))

    if not candidates:
        return None

    orbit_id, idx = rng.choice(candidates)
    new_sol = sol.copy()
    seq = new_sol.orbits[orbit_id]
    st = seq[idx]
    task = new_sol.tasks[st.task_id]
    tw = task.time_windows[st.tw_index]

    # 目标：将开始时间移向使tc更接近t_star
    t_star = tw.t_star
    ideal_start = t_star - tw.obs_duration / 2.0

    s_min = tw.s_eff_min if tw.s_eff_min is not None else tw.start
    s_max = tw.s_eff_max if tw.s_eff_max is not None else tw.end - tw.obs_duration
    new_start = max(s_min, min(s_max, ideal_start))

    if abs(new_start - st.start_time) < 1e-6:
        return None

    st.start_time = new_start
    if not chain_repair(new_sol, orbit_id, idx):
        return None

    return new_sol


def neighborhood_destroy_rebuild(sol: Solution, rng: random.Random,
                                  k: int = 3, beta: float = 0.1) -> Optional[Solution]:
    """N6 - 破坏-重建：移除k个连续任务，重新贪心插入。"""
    candidates = [(oid, seq) for oid, seq in sol.orbits.items() if len(seq) >= k]
    if not candidates:
        # 降低k
        candidates = [(oid, seq) for oid, seq in sol.orbits.items() if len(seq) >= 2]
        k = 2
    if not candidates:
        return None

    orbit_id, seq = rng.choice(candidates)
    new_sol = sol.copy()
    seq = new_sol.orbits[orbit_id]

    start_idx = rng.randrange(max(1, len(seq) - k + 1))
    end_idx = min(start_idx + k, len(seq))

    # 移除
    removed_tasks = []
    for i in range(start_idx, end_idx):
        removed_tasks.append(seq[i])
    del seq[start_idx:end_idx]
    for rt in removed_tasks:
        new_sol.scheduled_task_ids.discard(rt.task_id)

    # 重新插入（按优先级排序）
    removed_tasks.sort(key=lambda st: new_sol.tasks[st.task_id].priority, reverse=True)

    for rt in removed_tasks:
        task = new_sol.tasks[rt.task_id]
        best_gain = -1.0
        best_insert = None

        for tw_idx, tw in enumerate(task.time_windows):
            oid = tw.orbit_id
            if oid < 0:
                continue
            s = new_sol.orbits[oid]
            for pos in range(len(s) + 1):
                start = _try_insert_start(new_sol, oid, pos, task.task_id, tw_idx)
                if start is None:
                    continue

                tc = start + tw.obs_duration / 2.0
                tc_min = tw.start + tw.obs_duration / 2.0
                tc_max = tw.end - tw.obs_duration / 2.0
                q = quality_function(tc, tw.t_star, tc_min, tc_max)
                gain = task.priority * (1.0 + beta * q / 10.0)

                if gain > best_gain:
                    best_gain = gain
                    best_insert = (oid, pos, tw_idx, start)

        if best_insert is not None:
            oid, pos, tw_idx, start = best_insert
            st_new = ScheduledTask(task.task_id, tw_idx, start)
            new_sol.orbits[oid].insert(pos, st_new)
            new_sol.scheduled_task_ids.add(task.task_id)
            forward_repair(new_sol, oid, pos + 1)

    return new_sol


# ---- 辅助函数 ----

def _try_insert_start(sol: Solution, orbit_id: int, pos: int,
                       task_id: int, tw_index: int) -> Optional[float]:
    """计算在指定位置插入的最早可行开始时间。"""
    task = sol.tasks[task_id]
    tw = task.time_windows[tw_index]
    seq = sol.orbits[orbit_id]

    earliest = tw.s_eff_min if tw.s_eff_min is not None else tw.start

    if pos > 0:
        prev_st = seq[pos - 1]
        prev_task = sol.tasks[prev_st.task_id]
        prev_tw = prev_task.time_windows[prev_st.tw_index]
        for _ in range(10):
            trans = get_transition_time(
                prev_tw.ra, prev_tw.rb, prev_tw.pa, prev_tw.pb, prev_st.start_time,
                tw.ra, tw.rb, tw.pa, tw.pb, earliest
            )
            new_earliest = max(earliest, prev_st.start_time + prev_tw.obs_duration + trans)
            if new_earliest - earliest < 0.001:
                break
            earliest = new_earliest
        earliest = earliest + 0.1

    s_max = tw.s_eff_max if tw.s_eff_max is not None else tw.end - tw.obs_duration
    if earliest > s_max + 1e-6:
        return None
    if task.deadline is not None and earliest + tw.obs_duration > task.deadline + 1e-6:
        return None

    # 检查后继兼容性
    if pos < len(seq):
        next_st = seq[pos]
        next_task = sol.tasks[next_st.task_id]
        next_tw = next_task.time_windows[next_st.tw_index]
        trans = get_transition_time(
            tw.ra, tw.rb, tw.pa, tw.pb, earliest,
            next_tw.ra, next_tw.rb, next_tw.pa, next_tw.pb, next_st.start_time
        )
        if earliest + tw.obs_duration + trans > next_st.start_time + 1e-6:
            next_s_max = next_tw.s_eff_max if next_tw.s_eff_max is not None else next_tw.end - next_tw.obs_duration
            needed = earliest + tw.obs_duration + trans
            if needed > next_s_max + 1e-6:
                return None

    return earliest


# 邻域列表(有序)
NEIGHBORHOODS = [
    neighborhood_remove,
    neighborhood_insert,
    neighborhood_switch_tw,
    neighborhood_swap,
    neighborhood_time_adjust,
    neighborhood_destroy_rebuild,
]
