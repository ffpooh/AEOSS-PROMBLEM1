"""MILP模型实现：使用PuLP求解AEOSS调度问题。

决策变量：
- x[i,w]: 二进制，任务i是否在时间窗w中被调度
- s[i,w]: 连续，任务i在时间窗w中的开始时间
- y[i,w,j,v]: 二进制，任务i(时间窗w)在任务j(时间窗v)之前执行（同一轨道）

目标：最大化 Σ priority_i * x[i,w]（可加质量加权）

约束：
(1) 唯一性：每个任务最多调度一次
(2) 时间窗约束：开始+持续 ≤ 结束时间
(3) 有效区间约束：s_eff_min ≤ s ≤ s_eff_max
(4) 转换时间约束（线性化）
(5) 存储容量约束
(6) 能量约束
(7) 交付期约束
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from typing import Dict, List, Tuple, Optional
from itertools import product

import pulp

from data_parser import Task, TimeWindow
from transition import compute_transition_time, compute_transition_angle
from quality_preprocessing import quality_function
from param_generator import (
    compute_storage_usage, compute_observation_energy,
    compute_transition_energy, STORAGE_CAPACITY_BITS, ENERGY_BUDGET_J
)

# 大M常数
BIG_M = 1e6
# 调度时域(24小时)
HORIZON = 86400.0


def build_milp_model(
    tasks: Dict[int, Task],
    use_quality_bonus: bool = True,
    beta: float = 0.1,
    time_limit: int = 600,
    use_storage_constraint: bool = True,
    use_energy_constraint: bool = True,
) -> Tuple[pulp.LpProblem, dict]:
    """构建MILP模型。

    参数:
        tasks: 经过预处理的任务字典
        use_quality_bonus: 是否在目标中加入质量加权
        beta: 质量奖励系数
        time_limit: 求解时间限制(秒)
        use_storage_constraint: 是否启用存储约束
        use_energy_constraint: 是否启用能量约束

    返回:
        (model, variables_dict)
    """
    prob = pulp.LpProblem("AEOSS_Scheduling", pulp.LpMaximize)

    # ---- 索引准备 ----
    # 只考虑有时间窗的任务
    active_tasks = {tid: t for tid, t in tasks.items() if t.time_windows}

    # 为(task_id, tw_index)创建索引
    tw_indices = []  # [(task_id, tw_idx), ...]
    for tid, task in active_tasks.items():
        for w in range(len(task.time_windows)):
            tw_indices.append((tid, w))

    # 按轨道分组
    orbit_groups: Dict[int, List[Tuple[int, int]]] = {}
    for tid, w in tw_indices:
        oid = active_tasks[tid].time_windows[w].orbit_id
        if oid not in orbit_groups:
            orbit_groups[oid] = []
        orbit_groups[oid].append((tid, w))

    # ---- 决策变量 ----
    # x[i,w]: 任务i是否在时间窗w被调度
    x = {}
    for tid, w in tw_indices:
        x[tid, w] = pulp.LpVariable(f"x_{tid}_{w}", cat=pulp.LpBinary)

    # s[i,w]: 任务i在时间窗w的开始时间
    s = {}
    for tid, w in tw_indices:
        tw = active_tasks[tid].time_windows[w]
        lb = tw.s_eff_min if tw.s_eff_min is not None else tw.start
        ub = tw.s_eff_max if tw.s_eff_max is not None else tw.end - tw.obs_duration
        s[tid, w] = pulp.LpVariable(f"s_{tid}_{w}", lowBound=lb, upBound=ub)

    # y[i,w,j,v]: 在同一轨道内，(i,w)排在(j,v)之前
    y = {}
    for oid, members in orbit_groups.items():
        for idx1 in range(len(members)):
            for idx2 in range(idx1 + 1, len(members)):
                i, w = members[idx1]
                j, v = members[idx2]
                y[i, w, j, v] = pulp.LpVariable(f"y_{i}_{w}_{j}_{v}", cat=pulp.LpBinary)

    # ---- 目标函数 ----
    obj_terms = []
    for tid, w in tw_indices:
        task = active_tasks[tid]
        tw_obj = task.time_windows[w]
        coeff = float(task.priority)
        if use_quality_bonus:
            # 由于质量依赖于开始时间(非线性)，用星下点处的近似质量作为常数加权
            tc_mid = (tw_obj.s_eff_min + tw_obj.obs_duration / 2.0
                      if tw_obj.s_eff_min is not None
                      else tw_obj.start + tw_obj.obs_duration / 2.0)
            tc_min = tw_obj.start + tw_obj.obs_duration / 2.0
            tc_max = tw_obj.end - tw_obj.obs_duration / 2.0
            # 使用有效区间中点的质量作为近似
            if tw_obj.s_eff_min is not None and tw_obj.s_eff_max is not None:
                tc_approx = (tw_obj.s_eff_min + tw_obj.s_eff_max) / 2.0 + tw_obj.obs_duration / 2.0
            else:
                tc_approx = (tw_obj.start + tw_obj.end) / 2.0
            q_approx = quality_function(tc_approx, tw_obj.t_star, tc_min, tc_max)
            coeff = float(task.priority) * (1.0 + beta * q_approx / 10.0)
        obj_terms.append(coeff * x[tid, w])

    prob += pulp.lpSum(obj_terms), "Total_Revenue"

    # ---- 约束 ----

    # (1) 唯一性约束：每个任务最多调度一次
    for tid in active_tasks:
        task_vars = [x[tid, w] for w in range(len(active_tasks[tid].time_windows))]
        if task_vars:
            prob += pulp.lpSum(task_vars) <= 1, f"Unique_{tid}"

    # (2) 时间窗约束 & (3) 有效区间约束（已在变量bounds中处理）
    # 额外约束：开始时间+持续时间 ≤ 时间窗结束
    for tid, w in tw_indices:
        tw = active_tasks[tid].time_windows[w]
        prob += s[tid, w] + tw.obs_duration <= tw.end + BIG_M * (1 - x[tid, w]), \
            f"TW_end_{tid}_{w}"

    # (7) 交付期约束
    for tid, w in tw_indices:
        task = active_tasks[tid]
        tw = task.time_windows[w]
        if task.deadline is not None:
            prob += s[tid, w] + tw.obs_duration <= task.deadline + BIG_M * (1 - x[tid, w]), \
                f"Deadline_{tid}_{w}"

    # (4) 转换时间约束（同一轨道内的任务对）
    # 使用保守的固定转换时间估算（避免非线性）
    for oid, members in orbit_groups.items():
        for idx1 in range(len(members)):
            for idx2 in range(idx1 + 1, len(members)):
                i, w = members[idx1]
                j, v = members[idx2]
                tw_i = active_tasks[i].time_windows[w]
                tw_j = active_tasks[j].time_windows[v]
                dur_i = tw_i.obs_duration
                dur_j = tw_j.obs_duration

                # 使用时间窗中点估算转换时间（保守上界）
                mid_i = (tw_i.start + tw_i.end) / 2.0
                mid_j = (tw_j.start + tw_j.end) / 2.0
                T_est = compute_transition_angle(
                    tw_i.ra, tw_i.rb, tw_i.pa, tw_i.pb, mid_i,
                    tw_j.ra, tw_j.rb, tw_j.pa, tw_j.pb, mid_j
                )
                trans_time = compute_transition_time(T_est)

                # i在j前：s_j >= s_i + dur_i + trans_time
                prob += s[j, v] >= s[i, w] + dur_i + trans_time - \
                    BIG_M * (3 - x[i, w] - x[j, v] - y[i, w, j, v]), \
                    f"Trans_ij_{i}_{w}_{j}_{v}"

                # j在i前：s_i >= s_j + dur_j + trans_time
                prob += s[i, w] >= s[j, v] + dur_j + trans_time - \
                    BIG_M * (2 - x[i, w] - x[j, v] + y[i, w, j, v]), \
                    f"Trans_ji_{i}_{w}_{j}_{v}"

    # (5) 存储容量约束
    if use_storage_constraint:
        storage_terms = []
        for tid, w in tw_indices:
            tw = active_tasks[tid].time_windows[w]
            storage = compute_storage_usage(tw.obs_duration)
            storage_terms.append(storage * x[tid, w])
        prob += pulp.lpSum(storage_terms) <= STORAGE_CAPACITY_BITS, "Storage"

    # (6) 能量约束（简化：只计算观测能量）
    if use_energy_constraint:
        energy_terms = []
        for tid, w in tw_indices:
            tw = active_tasks[tid].time_windows[w]
            energy = compute_observation_energy(tw.obs_duration)
            energy_terms.append(energy * x[tid, w])
        prob += pulp.lpSum(energy_terms) <= ENERGY_BUDGET_J, "Energy"

    variables = {
        'x': x,
        's': s,
        'y': y,
        'tw_indices': tw_indices,
        'active_tasks': active_tasks,
        'orbit_groups': orbit_groups,
    }

    return prob, variables


def solve_milp(prob: pulp.LpProblem, time_limit: int = 600,
               solver_name: str = 'CBC') -> dict:
    """求解MILP模型。

    返回求解结果字典。
    """
    if solver_name == 'CBC':
        solver = pulp.PULP_CBC_CMD(timeLimit=time_limit, msg=True)
    elif solver_name == 'GUROBI':
        solver = pulp.GUROBI_CMD(timeLimit=time_limit, msg=True)
    else:
        solver = pulp.PULP_CBC_CMD(timeLimit=time_limit, msg=True)

    prob.solve(solver)

    return {
        'status': pulp.LpStatus[prob.status],
        'objective': pulp.value(prob.objective),
        'solve_time': prob.solutionTime if hasattr(prob, 'solutionTime') else None,
    }


def extract_schedule(variables: dict, tasks: Dict[int, Task]) -> List[dict]:
    """从求解结果中提取调度方案。"""
    x = variables['x']
    s = variables['s']
    active_tasks = variables['active_tasks']

    schedule = []
    for (tid, w), var in x.items():
        if var.varValue is not None and var.varValue > 0.5:
            task = active_tasks[tid]
            tw = task.time_windows[w]
            start_time = s[tid, w].varValue
            tc = start_time + tw.obs_duration / 2.0
            tc_min = tw.start + tw.obs_duration / 2.0
            tc_max = tw.end - tw.obs_duration / 2.0
            q = quality_function(tc, tw.t_star, tc_min, tc_max)
            schedule.append({
                'task_id': tid,
                'tw_index': w,
                'orbit_id': tw.orbit_id,
                'start_time': start_time,
                'end_time': start_time + tw.obs_duration,
                'priority': task.priority,
                'quality': q,
                'revenue': task.priority * q,
            })

    schedule.sort(key=lambda x: x['start_time'])
    return schedule
