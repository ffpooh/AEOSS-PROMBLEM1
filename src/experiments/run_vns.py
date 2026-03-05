"""VNS实验脚本。

在不同规模实例上运行VNS求解，与MILP对比。
"""

import sys
import os
import time
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data_parser import load_instance, get_instance_path
from orbit_partition import partition_orbits, compute_t_star
from param_generator import (
    generate_deadline_proportional, generate_deadline_priority_based,
    generate_qmin_priority_based, generate_qmin_random,
)
from quality_preprocessing import preprocess_quality
from vns.vns_main import vns_solve


DATA_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'dataSet', 'AEOSS', 'Instances')


def run_single_instance(region: str, n: int,
                         deadline_mode: str = 'proportional',
                         alpha: float = 0.8,
                         qmin_mode: str = 'priority',
                         max_iterations: int = 5000,
                         max_time: float = 300.0,
                         beta: float = 0.1,
                         seed: int = 42) -> dict:
    """运行单个实例的VNS求解。"""
    print(f"\n{'='*60}")
    print(f"实例: {region}_Task_{n}")
    print(f"参数: deadline={deadline_mode}(alpha={alpha}), qmin={qmin_mode}, beta={beta}")
    print(f"{'='*60}")

    # 加载数据
    task_file, tw_file = get_instance_path(DATA_DIR, region, n)
    tasks = load_instance(task_file, tw_file)
    print(f"加载 {len(tasks)} 个任务")

    # 轨道划分
    orbits = partition_orbits(tasks)
    compute_t_star(tasks)
    num_orbits = len(orbits)
    print(f"识别 {num_orbits} 条轨道")

    # 参数生成
    if deadline_mode == 'proportional':
        generate_deadline_proportional(tasks, alpha)
    else:
        generate_deadline_priority_based(tasks)

    if qmin_mode == 'priority':
        generate_qmin_priority_based(tasks)
    else:
        generate_qmin_random(tasks, seed=seed)

    # 质量预处理
    removed = preprocess_quality(tasks)
    remaining_tws = sum(len(t.time_windows) for t in tasks.values())
    print(f"质量裁剪: 删除{removed}个时间窗, 剩余{remaining_tws}个")

    # VNS求解
    t0 = time.time()
    solution = vns_solve(
        tasks, num_orbits,
        max_iterations=max_iterations,
        max_time=max_time,
        beta=beta,
        seed=seed,
        verbose=True,
    )
    solve_time = time.time() - t0

    obj = solution.get_objective(beta)
    total_pri = solution.get_total_priority()
    n_scheduled = solution.get_num_scheduled()
    feasible = solution.is_feasible()

    print(f"\n求解耗时: {solve_time:.1f}s")
    print(f"可行性: {feasible}")

    return {
        'region': region,
        'n': n,
        'deadline_mode': deadline_mode,
        'alpha': alpha,
        'qmin_mode': qmin_mode,
        'beta': beta,
        'seed': seed,
        'num_tasks': len(tasks),
        'num_tws': remaining_tws,
        'num_orbits': num_orbits,
        'solve_time': solve_time,
        'objective': obj,
        'total_priority': total_pri,
        'num_scheduled': n_scheduled,
        'feasible': feasible,
    }


def run_vns_experiments():
    """运行全套VNS实验。"""
    results = []

    # 小规模: 与MILP对比
    for n in [50, 75, 100]:
        for alpha in [0.7, 0.8, 0.9]:
            try:
                r = run_single_instance('Area', n, alpha=alpha, max_time=60)
                results.append(r)
            except Exception as e:
                print(f"Area_{n} alpha={alpha} 失败: {e}")

    # 中大规模: VNS性能
    area_sizes = [125, 150, 175, 200, 250, 300, 350, 400]
    for n in area_sizes:
        try:
            r = run_single_instance('Area', n, max_time=300)
            results.append(r)
        except Exception as e:
            print(f"Area_{n} 失败: {e}")

    world_sizes = [50, 100, 150, 200, 300, 400, 500, 600]
    for n in world_sizes:
        try:
            r = run_single_instance('World', n, max_time=300)
            results.append(r)
        except Exception as e:
            print(f"World_{n} 失败: {e}")

    # 参数敏感性: qmin方案对比
    for qmin_mode in ['priority', 'random']:
        try:
            r = run_single_instance('Area', 100, qmin_mode=qmin_mode, max_time=60)
            results.append(r)
        except Exception as e:
            print(f"qmin={qmin_mode} 失败: {e}")

    # 参数敏感性: 交付期方案对比
    try:
        r = run_single_instance('Area', 100, deadline_mode='priority_based', max_time=60)
        results.append(r)
    except Exception as e:
        print(f"deadline=priority_based 失败: {e}")

    # 保存结果
    os.makedirs(os.path.join(os.path.dirname(__file__), '..', '..', 'results'), exist_ok=True)
    output_path = os.path.join(os.path.dirname(__file__), '..', '..', 'results', 'vns_results.json')

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存到 {output_path}")

    return results


if __name__ == '__main__':
    run_vns_experiments()
