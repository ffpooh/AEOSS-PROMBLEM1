"""MILP实验脚本。

在不同规模实例上运行MILP求解，记录结果。
"""

import sys
import os
import time
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data_parser import load_instance, get_instance_path
from orbit_partition import partition_orbits, compute_t_star
from param_generator import generate_deadline_proportional, generate_qmin_priority_based
from quality_preprocessing import preprocess_quality
from milp_model import build_milp_model, solve_milp, extract_schedule


DATA_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'dataSet', 'AEOSS', 'Instances')


def run_single_instance(region: str, n: int,
                         alpha: float = 0.8,
                         time_limit: int = 600,
                         beta: float = 0.1) -> dict:
    """运行单个实例的MILP求解。"""
    print(f"\n{'='*60}")
    print(f"实例: {region}_Task_{n}")
    print(f"参数: alpha={alpha}, beta={beta}, time_limit={time_limit}s")
    print(f"{'='*60}")

    # 加载数据
    task_file, tw_file = get_instance_path(DATA_DIR, region, n)
    tasks = load_instance(task_file, tw_file)
    print(f"加载 {len(tasks)} 个任务")

    total_tws = sum(len(t.time_windows) for t in tasks.values())
    print(f"总时间窗数: {total_tws}")

    # 轨道划分
    orbits = partition_orbits(tasks)
    compute_t_star(tasks)
    print(f"识别 {len(orbits)} 条轨道")

    # 参数生成
    generate_deadline_proportional(tasks, alpha)
    generate_qmin_priority_based(tasks)

    # 质量预处理
    removed = preprocess_quality(tasks)
    remaining_tws = sum(len(t.time_windows) for t in tasks.values())
    print(f"质量裁剪: 删除{removed}个时间窗, 剩余{remaining_tws}个")

    # 构建MILP
    print("构建MILP模型...")
    t0 = time.time()
    prob, variables = build_milp_model(tasks, beta=beta, time_limit=time_limit)
    build_time = time.time() - t0
    print(f"模型构建耗时: {build_time:.1f}s")
    print(f"变量数: {prob.numVariables()}, 约束数: {prob.numConstraints()}")

    # 求解
    print("开始求解...")
    result = solve_milp(prob, time_limit=time_limit)
    print(f"求解状态: {result['status']}")
    print(f"目标值: {result['objective']}")

    # 提取调度方案
    schedule = extract_schedule(variables, tasks)
    print(f"调度任务数: {len(schedule)}")

    total_priority = sum(s['priority'] for s in schedule)
    total_revenue = sum(s['revenue'] for s in schedule)
    print(f"总优先级: {total_priority}")
    print(f"总收益(含质量): {total_revenue:.2f}")

    return {
        'region': region,
        'n': n,
        'alpha': alpha,
        'beta': beta,
        'num_tasks': len(tasks),
        'num_tws': remaining_tws,
        'num_orbits': len(orbits),
        'build_time': build_time,
        'status': result['status'],
        'objective': result['objective'],
        'num_scheduled': len(schedule),
        'total_priority': total_priority,
        'total_revenue': total_revenue,
        'schedule': schedule,
    }


def run_milp_experiments():
    """运行全套MILP实验。"""
    results = []

    # 小规模实例
    for n in [50, 75, 100]:
        for alpha in [0.7, 0.8, 0.9]:
            try:
                r = run_single_instance('Area', n, alpha=alpha, time_limit=600)
                results.append(r)
            except Exception as e:
                print(f"Area_{n} alpha={alpha} 失败: {e}")

    # 保存结果
    os.makedirs(os.path.join(os.path.dirname(__file__), '..', '..', 'results'), exist_ok=True)
    output_path = os.path.join(os.path.dirname(__file__), '..', '..', 'results', 'milp_results.json')

    # 去掉schedule中的详细数据以减小文件
    save_results = []
    for r in results:
        r_save = {k: v for k, v in r.items() if k != 'schedule'}
        save_results.append(r_save)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(save_results, f, indent=2, ensure_ascii=False)
    print(f"\n结果已保存到 {output_path}")

    return results


if __name__ == '__main__':
    run_milp_experiments()
