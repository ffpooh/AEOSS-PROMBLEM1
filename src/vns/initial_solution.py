"""初始解构造模块：贪心法。"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from typing import Dict, List, Tuple, Optional
from data_parser import Task
from vns.solution import Solution, ScheduledTask
from vns.chain_repair import forward_repair
from transition import get_transition_time
from quality_preprocessing import quality_function


def greedy_construct(tasks: Dict[int, Task], num_orbits: int,
                     beta: float = 0.1) -> Solution:
    """贪心构造初始解。

    按Priority降序，依次尝试将任务插入最佳可行位置。
    使用试探-回滚方式确保可行性。
    """
    sol = Solution(tasks, num_orbits)

    sorted_tasks = sorted(
        [t for t in tasks.values() if t.time_windows],
        key=lambda t: t.priority,
        reverse=True
    )

    for task in sorted_tasks:
        best_gain = -1.0
        best_insert = None  # (orbit_id, pos, tw_index, start_time)

        for tw_idx, tw in enumerate(task.time_windows):
            orbit_id = tw.orbit_id
            if orbit_id < 0:
                continue

            # 先记录当前轨道长度，逐位置试探
            orig_len = len(sol.orbits[orbit_id])
            for pos in range(orig_len + 1):
                start = _compute_insert_start(sol, orbit_id, pos, task.task_id, tw_idx)
                if start is None:
                    continue

                # 试探插入并修复
                backup = [ScheduledTask(st.task_id, st.tw_index, st.start_time)
                          for st in sol.orbits[orbit_id]]
                st_new = ScheduledTask(task.task_id, tw_idx, start)
                sol.orbits[orbit_id].insert(pos, st_new)

                if forward_repair(sol, orbit_id, pos + 1):
                    # 可行，计算增益
                    tc = start + tw.obs_duration / 2.0
                    tc_min = tw.start + tw.obs_duration / 2.0
                    tc_max = tw.end - tw.obs_duration / 2.0
                    q = quality_function(tc, tw.t_star, tc_min, tc_max)
                    gain = task.priority * (1.0 + beta * q / 10.0)

                    if gain > best_gain:
                        best_gain = gain
                        best_insert = (orbit_id, pos, tw_idx, start)

                # 回滚：恢复原始列表
                sol.orbits[orbit_id][:] = backup

        if best_insert is not None:
            orbit_id, pos, tw_idx, start = best_insert
            st = ScheduledTask(task.task_id, tw_idx, start)
            sol.orbits[orbit_id].insert(pos, st)
            sol.scheduled_task_ids.add(task.task_id)
            # 正式修复后续
            if not forward_repair(sol, orbit_id, pos + 1):
                # 极少情况下失败（竞争条件），回滚
                sol.orbits[orbit_id].pop(pos)
                sol.scheduled_task_ids.discard(task.task_id)

    return sol


def _compute_insert_start(sol: Solution, orbit_id: int, pos: int,
                           task_id: int, tw_index: int) -> Optional[float]:
    """计算在指定位置插入时的最早可行开始时间。"""
    task = sol.tasks[task_id]
    tw = task.time_windows[tw_index]
    seq = sol.orbits[orbit_id]

    earliest = tw.s_eff_min if tw.s_eff_min is not None else tw.start

    if pos > 0:
        prev_st = seq[pos - 1]
        prev_task = sol.tasks[prev_st.task_id]
        prev_tw = prev_task.time_windows[prev_st.tw_index]
        # 迭代计算：转换时间依赖于新任务的开始时间
        for _ in range(10):
            trans = get_transition_time(
                prev_tw.ra, prev_tw.rb, prev_tw.pa, prev_tw.pb, prev_st.start_time,
                tw.ra, tw.rb, tw.pa, tw.pb, earliest
            )
            new_earliest = max(earliest, prev_st.start_time + prev_tw.obs_duration + trans)
            if new_earliest - earliest < 0.001:
                break
            earliest = new_earliest
        # 安全余量
        earliest = earliest + 0.1

    s_max = tw.s_eff_max if tw.s_eff_max is not None else tw.end - tw.obs_duration
    if earliest > s_max + 1e-6:
        return None

    if task.deadline is not None and earliest + tw.obs_duration > task.deadline + 1e-6:
        return None

    return earliest
