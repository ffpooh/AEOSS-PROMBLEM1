"""参数生成模块：生成交付期Di和最低质量q_min。"""

import random
from typing import Dict
from data_parser import Task


# ============ 交付期生成 ============

def generate_deadline_proportional(tasks: Dict[int, Task], alpha: float = 0.8):
    """方案A: 按比例缩减。Di = 最后一个时间窗结束时间 × α。

    alpha ∈ {0.7, 0.8, 0.9} 作为实验参数。
    """
    for task in tasks.values():
        if task.time_windows:
            last_end = max(tw.end for tw in task.time_windows)
            task.deadline = last_end * alpha
        else:
            task.deadline = None


def generate_deadline_priority_based(tasks: Dict[int, Task]):
    """方案B: 按优先级差异化。

    高优先级(≥7)给更紧迫的Di，低优先级(≤3)给更宽松的Di。
    具体：alpha = 0.6 + 0.04 * (10 - priority)，即priority=10 -> alpha=0.6, priority=1 -> alpha=0.96
    """
    for task in tasks.values():
        if task.time_windows:
            last_end = max(tw.end for tw in task.time_windows)
            # priority范围1-10, 映射alpha到[0.6, 0.96]
            alpha = 0.6 + 0.04 * (10 - task.priority)
            task.deadline = last_end * alpha
        else:
            task.deadline = None


# ============ 最低质量生成 ============

def generate_qmin_priority_based(tasks: Dict[int, Task]):
    """方案A: 按优先级差异化。高优先级要求更高质量。

    priority 1->10 映射到 q_min 2->5。
    q_min = 2 + (priority - 1) * 3/9
    """
    for task in tasks.values():
        task.q_min = 2.0 + (task.priority - 1) * 3.0 / 9.0


def generate_qmin_random(tasks: Dict[int, Task], low: float = 2.0, high: float = 5.0,
                          seed: int = 42):
    """方案B: 随机阈值，q_min ~ U[low, high]。"""
    rng = random.Random(seed)
    for task in tasks.values():
        task.q_min = rng.uniform(low, high)


# ============ 存储与能量参数 ============

# 参考卫星工程文献典型参数
STORAGE_CAPACITY_BITS = 2e12       # 2Tbit总存储容量
OBSERVATION_DATA_RATE = 1e9        # 1Gbps观测数据率
ENERGY_BUDGET_J = 5e6              # 5MJ单日能量预算
OBSERVATION_POWER_W = 500.0        # 500W观测功耗
TRANSITION_POWER_W = 200.0         # 200W姿态机动功耗
IDLE_POWER_W = 100.0               # 100W待机功耗


def compute_storage_usage(duration: float) -> float:
    """计算观测duration秒所需的存储(bits)。"""
    return duration * OBSERVATION_DATA_RATE


def compute_observation_energy(duration: float) -> float:
    """计算观测energy(J)。"""
    return duration * OBSERVATION_POWER_W


def compute_transition_energy(transition_time: float) -> float:
    """计算姿态机动energy(J)。"""
    return transition_time * TRANSITION_POWER_W
