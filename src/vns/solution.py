"""VNS解表示模块。

解表示为：每条轨道上的有序任务序列 + 每个任务的开始时间。
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from copy import deepcopy
from typing import Dict, List, Tuple, Optional, Set
from dataclasses import dataclass, field

from data_parser import Task, TimeWindow
from transition import get_transition_time
from quality_preprocessing import quality_function


@dataclass
class ScheduledTask:
    """已调度的单个任务。"""
    task_id: int
    tw_index: int       # 使用的时间窗索引
    start_time: float   # 开始时间

    @property
    def key(self):
        return (self.task_id, self.tw_index)


class Solution:
    """调度解。"""

    def __init__(self, tasks: Dict[int, Task], num_orbits: int):
        self.tasks = tasks
        self.num_orbits = num_orbits
        # 每条轨道的有序任务序列
        self.orbits: Dict[int, List[ScheduledTask]] = {
            k: [] for k in range(num_orbits)
        }
        # 已调度任务集合
        self.scheduled_task_ids: Set[int] = set()

    def copy(self) -> 'Solution':
        """深拷贝。"""
        new_sol = Solution(self.tasks, self.num_orbits)
        for k, seq in self.orbits.items():
            new_sol.orbits[k] = [ScheduledTask(st.task_id, st.tw_index, st.start_time)
                                  for st in seq]
        new_sol.scheduled_task_ids = set(self.scheduled_task_ids)
        return new_sol

    def get_objective(self, beta: float = 0.1) -> float:
        """计算目标函数值：Σ priority * (1 + β * q/10)。"""
        total = 0.0
        for k, seq in self.orbits.items():
            for st in seq:
                task = self.tasks[st.task_id]
                tw = task.time_windows[st.tw_index]
                tc = st.start_time + tw.obs_duration / 2.0
                tc_min = tw.start + tw.obs_duration / 2.0
                tc_max = tw.end - tw.obs_duration / 2.0
                q = quality_function(tc, tw.t_star, tc_min, tc_max)
                total += task.priority * (1.0 + beta * q / 10.0)
        return total

    def get_total_priority(self) -> float:
        """计算总优先级（不含质量加权）。"""
        total = 0.0
        for k, seq in self.orbits.items():
            for st in seq:
                total += self.tasks[st.task_id].priority
        return total

    def get_num_scheduled(self) -> int:
        """已调度任务数。"""
        return len(self.scheduled_task_ids)

    def is_feasible(self) -> bool:
        """检查解的完全可行性。"""
        for k, seq in self.orbits.items():
            if not self._check_orbit_feasibility(k):
                return False
        return True

    def _check_orbit_feasibility(self, orbit_id: int) -> bool:
        """检查单条轨道的可行性。"""
        seq = self.orbits[orbit_id]
        for idx, st in enumerate(seq):
            task = self.tasks[st.task_id]
            tw = task.time_windows[st.tw_index]

            # 检查有效区间
            if tw.s_eff_min is not None and st.start_time < tw.s_eff_min - 1e-6:
                return False
            if tw.s_eff_max is not None and st.start_time > tw.s_eff_max + 1e-6:
                return False

            # 检查时间窗约束
            if st.start_time + tw.obs_duration > tw.end + 1e-6:
                return False

            # 检查交付期
            if task.deadline is not None:
                if st.start_time + tw.obs_duration > task.deadline + 1e-6:
                    return False

            # 检查转换时间约束
            if idx > 0:
                prev_st = seq[idx - 1]
                prev_task = self.tasks[prev_st.task_id]
                prev_tw = prev_task.time_windows[prev_st.tw_index]
                trans = get_transition_time(
                    prev_tw.ra, prev_tw.rb, prev_tw.pa, prev_tw.pb, prev_st.start_time,
                    tw.ra, tw.rb, tw.pa, tw.pb, st.start_time
                )
                if st.start_time < prev_st.start_time + prev_tw.obs_duration + trans - 1e-6:
                    return False

        return True

    def get_earliest_start(self, orbit_id: int, pos: int,
                           task_id: int, tw_index: int) -> Optional[float]:
        """计算在轨道orbit_id的位置pos插入任务(task_id, tw_index)时的最早开始时间。"""
        task = self.tasks[task_id]
        tw = task.time_windows[tw_index]
        seq = self.orbits[orbit_id]

        # 基础最早开始时间
        earliest = tw.s_eff_min if tw.s_eff_min is not None else tw.start

        # 如果有前驱任务
        if pos > 0:
            prev_st = seq[pos - 1]
            prev_task = self.tasks[prev_st.task_id]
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

        # 检查不超过有效区间上界和时间窗
        s_max = tw.s_eff_max if tw.s_eff_max is not None else tw.end - tw.obs_duration
        if earliest > s_max + 1e-6:
            return None

        # 检查交付期
        if task.deadline is not None and earliest + tw.obs_duration > task.deadline + 1e-6:
            return None

        return earliest

    def summary(self) -> str:
        """输出解的摘要信息。"""
        lines = [
            f"已调度任务数: {self.get_num_scheduled()}",
            f"总优先级: {self.get_total_priority():.1f}",
            f"目标函数值: {self.get_objective():.2f}",
            f"可行性: {self.is_feasible()}",
        ]
        for k in sorted(self.orbits.keys()):
            seq = self.orbits[k]
            if seq:
                ids = [str(st.task_id) for st in seq]
                lines.append(f"  轨道{k}: [{', '.join(ids)}]")
        return '\n'.join(lines)
