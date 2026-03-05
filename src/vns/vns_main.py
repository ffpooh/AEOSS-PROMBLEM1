"""VNS主循环模块。

标准VNS框架，可选模拟退火接受准则。
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import time
import random
import math
from typing import Dict, Optional, Callable

from data_parser import Task
from vns.solution import Solution
from vns.initial_solution import greedy_construct
from vns.neighborhoods import NEIGHBORHOODS


def vns_solve(
    tasks: Dict[int, Task],
    num_orbits: int,
    max_iterations: int = 5000,
    max_time: float = 300.0,
    beta: float = 0.1,
    seed: int = 42,
    use_sa_acceptance: bool = True,
    initial_temp: float = 50.0,
    cooling_rate: float = 0.995,
    verbose: bool = True,
) -> Solution:
    """VNS求解主函数。

    参数:
        tasks: 经预处理的任务字典
        num_orbits: 轨道数量
        max_iterations: 最大迭代次数
        max_time: 最大求解时间(秒)
        beta: 质量奖励系数
        seed: 随机种子
        use_sa_acceptance: 是否使用模拟退火接受准则
        initial_temp: SA初始温度
        cooling_rate: SA冷却速率
        verbose: 是否打印过程信息

    返回:
        最优解
    """
    rng = random.Random(seed)
    start_time = time.time()

    # 构造初始解
    if verbose:
        print("正在构造初始解...")
    current = greedy_construct(tasks, num_orbits, beta)
    best = current.copy()
    best_obj = best.get_objective(beta)

    if verbose:
        print(f"初始解: {current.summary()}")
        print(f"初始目标值: {best_obj:.2f}")
        print("-" * 60)

    temp = initial_temp
    no_improve_count = 0
    iteration = 0

    while iteration < max_iterations:
        elapsed = time.time() - start_time
        if elapsed > max_time:
            if verbose:
                print(f"达到时间限制 {max_time}s")
            break

        k = 0  # 邻域索引
        while k < len(NEIGHBORHOODS):
            iteration += 1
            if iteration > max_iterations:
                break
            elapsed = time.time() - start_time
            if elapsed > max_time:
                break

            # 抖动(shaking): 在当前邻域中生成候选解
            neighbor_func = NEIGHBORHOODS[k]
            candidate = neighbor_func(current, rng)

            if candidate is None:
                k += 1
                continue

            if not candidate.is_feasible():
                k += 1
                continue

            cand_obj = candidate.get_objective(beta)
            curr_obj = current.get_objective(beta)

            # 接受准则
            accepted = False
            if cand_obj > curr_obj:
                accepted = True
            elif use_sa_acceptance and temp > 1e-6:
                delta = cand_obj - curr_obj
                prob = math.exp(delta / temp)
                if rng.random() < prob:
                    accepted = True

            if accepted:
                current = candidate
                if cand_obj > best_obj:
                    best = current.copy()
                    best_obj = cand_obj
                    no_improve_count = 0
                    if verbose and iteration % 100 == 0:
                        print(f"[iter {iteration}] 新最优: {best_obj:.2f}, "
                              f"调度{best.get_num_scheduled()}个任务, "
                              f"耗时{elapsed:.1f}s")
                k = 0  # 回到第一个邻域
            else:
                k += 1

            # 冷却
            if use_sa_acceptance:
                temp *= cooling_rate

        no_improve_count += 1
        if no_improve_count > 200:
            # 重启
            if verbose:
                print(f"[iter {iteration}] 200次无改进，执行重启")
            current = greedy_construct(tasks, num_orbits, beta)
            temp = initial_temp * 0.5
            no_improve_count = 0

    elapsed = time.time() - start_time
    if verbose:
        print("=" * 60)
        print(f"VNS求解完成, 总迭代{iteration}次, 耗时{elapsed:.1f}s")
        print(f"最优解:\n{best.summary()}")

    return best
