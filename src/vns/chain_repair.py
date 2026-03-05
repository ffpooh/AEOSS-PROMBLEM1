"""链式可行性检查与修复模块。

当邻域操作改变某任务的开始时间后，前向/后向传播修复。
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from typing import Optional
from vns.solution import Solution
from transition import get_transition_time


def forward_repair(sol: Solution, orbit_id: int, from_pos: int) -> bool:
    """前向传播修复：从from_pos开始，检查后续任务的转换时间。

    若不满足则尝试推迟后续任务的开始时间。
    返回True表示修复成功。
    """
    seq = sol.orbits[orbit_id]
    for idx in range(from_pos, len(seq)):
        if idx == 0:
            continue
        prev_st = seq[idx - 1]
        curr_st = seq[idx]
        prev_task = sol.tasks[prev_st.task_id]
        prev_tw = prev_task.time_windows[prev_st.tw_index]
        curr_task = sol.tasks[curr_st.task_id]
        curr_tw = curr_task.time_windows[curr_st.tw_index]

        # 迭代计算：转换时间依赖于curr的开始时间
        new_start = curr_st.start_time
        for _ in range(10):
            trans = get_transition_time(
                prev_tw.ra, prev_tw.rb, prev_tw.pa, prev_tw.pb, prev_st.start_time,
                curr_tw.ra, curr_tw.rb, curr_tw.pa, curr_tw.pb, new_start
            )
            earliest = prev_st.start_time + prev_tw.obs_duration + trans + 0.1
            if new_start >= earliest - 1e-6:
                break
            new_start = earliest

        s_max = curr_tw.s_eff_max if curr_tw.s_eff_max is not None else curr_tw.end - curr_tw.obs_duration
        if new_start > s_max + 1e-6:
            return False
        if curr_task.deadline is not None and new_start + curr_tw.obs_duration > curr_task.deadline + 1e-6:
            return False
        curr_st.start_time = new_start

    return True


def backward_repair(sol: Solution, orbit_id: int, from_pos: int) -> bool:
    """后向传播修复：从from_pos开始向前，尝试提前前驱任务。

    返回True表示修复成功。
    """
    seq = sol.orbits[orbit_id]
    for idx in range(from_pos, 0, -1):
        curr_st = seq[idx]
        prev_st = seq[idx - 1]
        prev_task = sol.tasks[prev_st.task_id]
        prev_tw = prev_task.time_windows[prev_st.tw_index]
        curr_task = sol.tasks[curr_st.task_id]
        curr_tw = curr_task.time_windows[curr_st.tw_index]

        trans = get_transition_time(
            prev_tw.ra, prev_tw.rb, prev_tw.pa, prev_tw.pb, prev_st.start_time,
            curr_tw.ra, curr_tw.rb, curr_tw.pa, curr_tw.pb, curr_st.start_time
        )

        required_end = curr_st.start_time - trans
        latest_start = required_end - prev_tw.obs_duration
        if prev_st.start_time > latest_start + 1e-6:
            # 需要提前
            s_min = prev_tw.s_eff_min if prev_tw.s_eff_min is not None else prev_tw.start
            if latest_start < s_min - 1e-6:
                return False
            prev_st.start_time = latest_start

    return True


def chain_repair(sol: Solution, orbit_id: int, changed_pos: int) -> bool:
    """链式修复：先尝试前向修复，失败则尝试后向+前向组合修复。

    返回True表示修复成功。
    """
    # 先尝试前向修复
    sol_backup = sol.copy()
    if forward_repair(sol, orbit_id, changed_pos):
        return True

    # 前向修复失败，恢复并尝试后向+前向
    sol.orbits[orbit_id] = sol_backup.orbits[orbit_id]
    if backward_repair(sol, orbit_id, changed_pos):
        if forward_repair(sol, orbit_id, max(0, changed_pos - 1)):
            return True

    # 完全恢复
    sol.orbits[orbit_id] = sol_backup.orbits[orbit_id]
    return False
