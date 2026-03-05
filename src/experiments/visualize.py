"""结果可视化模块。

生成求解质量对比图、求解时间对比、甘特图等。
"""

import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

RESULTS_DIR = os.path.join(os.path.dirname(__file__), '..', '..', 'results')
FIGURES_DIR = os.path.join(RESULTS_DIR, 'figures')


def ensure_dirs():
    os.makedirs(FIGURES_DIR, exist_ok=True)


def load_results(filename):
    filepath = os.path.join(RESULTS_DIR, filename)
    if not os.path.exists(filepath):
        print(f"文件不存在: {filepath}")
        return []
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def plot_milp_vs_vns_objective():
    """MILP vs VNS 目标函数值对比图。"""
    milp_data = load_results('milp_results.json')
    vns_data = load_results('vns_results.json')

    if not milp_data or not vns_data:
        print("缺少数据文件，跳过MILP vs VNS对比图")
        return

    # 提取小规模共同实例
    milp_dict = {}
    for r in milp_data:
        key = (r['region'], r['n'], r['alpha'])
        milp_dict[key] = r['objective']

    vns_dict = {}
    for r in vns_data:
        if r.get('deadline_mode') == 'proportional':
            key = (r['region'], r['n'], r['alpha'])
            vns_dict[key] = r['objective']

    common_keys = sorted(set(milp_dict.keys()) & set(vns_dict.keys()))
    if not common_keys:
        print("没有共同实例数据")
        return

    labels = [f"{k[0]}_{k[1]}\nα={k[2]}" for k in common_keys]
    milp_vals = [milp_dict[k] for k in common_keys]
    vns_vals = [vns_dict[k] for k in common_keys]

    x = np.arange(len(labels))
    width = 0.35

    fig, ax = plt.subplots(figsize=(12, 6))
    bars1 = ax.bar(x - width / 2, milp_vals, width, label='MILP', color='steelblue')
    bars2 = ax.bar(x + width / 2, vns_vals, width, label='VNS', color='coral')

    ax.set_ylabel('Objective Value')
    ax.set_title('MILP vs VNS: Objective Value Comparison')
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.legend()
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    ensure_dirs()
    plt.savefig(os.path.join(FIGURES_DIR, 'milp_vs_vns_objective.png'), dpi=150)
    plt.close()
    print("已生成 milp_vs_vns_objective.png")


def plot_vns_scalability():
    """VNS在不同规模实例上的性能图。"""
    vns_data = load_results('vns_results.json')
    if not vns_data:
        print("缺少VNS数据文件")
        return

    # 只取默认参数(proportional, alpha=0.8, priority qmin)
    area_data = [(r['n'], r['objective'], r['solve_time'], r['num_scheduled'])
                 for r in vns_data
                 if r['region'] == 'Area' and r.get('alpha', 0.8) == 0.8
                 and r.get('deadline_mode', 'proportional') == 'proportional'
                 and r.get('qmin_mode', 'priority') == 'priority']
    area_data.sort()

    world_data = [(r['n'], r['objective'], r['solve_time'], r['num_scheduled'])
                  for r in vns_data
                  if r['region'] == 'World' and r.get('alpha', 0.8) == 0.8]
    world_data.sort()

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))

    # 目标值 vs 规模
    ax = axes[0]
    if area_data:
        ax.plot([d[0] for d in area_data], [d[1] for d in area_data],
                'o-', label='Area', color='steelblue')
    if world_data:
        ax.plot([d[0] for d in world_data], [d[1] for d in world_data],
                's-', label='World', color='coral')
    ax.set_xlabel('Number of Tasks')
    ax.set_ylabel('Objective Value')
    ax.set_title('Objective vs Problem Size')
    ax.legend()
    ax.grid(alpha=0.3)

    # 求解时间 vs 规模
    ax = axes[1]
    if area_data:
        ax.plot([d[0] for d in area_data], [d[2] for d in area_data],
                'o-', label='Area', color='steelblue')
    if world_data:
        ax.plot([d[0] for d in world_data], [d[2] for d in world_data],
                's-', label='World', color='coral')
    ax.set_xlabel('Number of Tasks')
    ax.set_ylabel('Solve Time (s)')
    ax.set_title('Solve Time vs Problem Size')
    ax.legend()
    ax.grid(alpha=0.3)

    # 调度任务数 vs 规模
    ax = axes[2]
    if area_data:
        ax.plot([d[0] for d in area_data], [d[3] for d in area_data],
                'o-', label='Area', color='steelblue')
    if world_data:
        ax.plot([d[0] for d in world_data], [d[3] for d in world_data],
                's-', label='World', color='coral')
    ax.set_xlabel('Number of Tasks')
    ax.set_ylabel('Scheduled Tasks')
    ax.set_title('Scheduled Tasks vs Problem Size')
    ax.legend()
    ax.grid(alpha=0.3)

    plt.tight_layout()
    ensure_dirs()
    plt.savefig(os.path.join(FIGURES_DIR, 'vns_scalability.png'), dpi=150)
    plt.close()
    print("已生成 vns_scalability.png")


def plot_gantt_chart(schedule: list, title: str = "Scheduling Gantt Chart"):
    """绘制调度甘特图。

    schedule: 调度方案列表，每项含 task_id, orbit_id, start_time, end_time, priority
    """
    if not schedule:
        print("空调度方案，跳过甘特图")
        return

    # 按轨道分组
    orbit_tasks = {}
    for s in schedule:
        oid = s['orbit_id']
        if oid not in orbit_tasks:
            orbit_tasks[oid] = []
        orbit_tasks[oid].append(s)

    # 颜色映射(按优先级)
    cmap = plt.cm.RdYlGn
    max_pri = max(s['priority'] for s in schedule)
    min_pri = min(s['priority'] for s in schedule)

    fig, ax = plt.subplots(figsize=(16, max(4, len(orbit_tasks) * 0.8)))

    yticks = []
    ylabels = []

    for row, (oid, tasks_in_orbit) in enumerate(sorted(orbit_tasks.items())):
        yticks.append(row)
        ylabels.append(f"Orbit {oid}")
        for s in tasks_in_orbit:
            start = s['start_time']
            duration = s['end_time'] - s['start_time']
            pri = s['priority']
            # 归一化颜色
            if max_pri > min_pri:
                norm_pri = (pri - min_pri) / (max_pri - min_pri)
            else:
                norm_pri = 0.5
            color = cmap(norm_pri)
            ax.barh(row, duration, left=start, height=0.6, color=color,
                    edgecolor='black', linewidth=0.5)
            if duration > 30:
                ax.text(start + duration / 2, row, str(s['task_id']),
                        ha='center', va='center', fontsize=6)

    ax.set_yticks(yticks)
    ax.set_yticklabels(ylabels)
    ax.set_xlabel('Time (seconds from epoch)')
    ax.set_title(title)
    ax.grid(axis='x', alpha=0.3)

    # 颜色条
    sm = plt.cm.ScalarMappable(cmap=cmap,
                                norm=plt.Normalize(vmin=min_pri, vmax=max_pri))
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax, label='Priority')

    plt.tight_layout()
    ensure_dirs()
    fname = title.replace(' ', '_').lower() + '.png'
    plt.savefig(os.path.join(FIGURES_DIR, fname), dpi=150)
    plt.close()
    print(f"已生成 {fname}")


def plot_parameter_sensitivity():
    """参数敏感性分析图。"""
    vns_data = load_results('vns_results.json')
    if not vns_data:
        return

    # alpha敏感性
    alpha_data = [(r['alpha'], r['objective'])
                  for r in vns_data
                  if r['region'] == 'Area' and r['n'] == 100
                  and r.get('deadline_mode', 'proportional') == 'proportional'
                  and r.get('qmin_mode', 'priority') == 'priority']
    alpha_data.sort()

    if alpha_data:
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.plot([d[0] for d in alpha_data], [d[1] for d in alpha_data], 'o-', color='steelblue')
        ax.set_xlabel('α (Deadline Ratio)')
        ax.set_ylabel('Objective Value')
        ax.set_title('Sensitivity Analysis: Deadline Ratio α')
        ax.grid(alpha=0.3)
        plt.tight_layout()
        ensure_dirs()
        plt.savefig(os.path.join(FIGURES_DIR, 'sensitivity_alpha.png'), dpi=150)
        plt.close()
        print("已生成 sensitivity_alpha.png")


def generate_all_figures():
    """生成所有可视化图。"""
    print("="*40)
    print("开始生成可视化图")
    print("="*40)
    plot_milp_vs_vns_objective()
    plot_vns_scalability()
    plot_parameter_sensitivity()
    print("\n可视化完成!")


if __name__ == '__main__':
    generate_all_figures()
