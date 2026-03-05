"""轨道划分模块：从时间窗数据推断卫星轨道。"""

from typing import Dict, List, Tuple
from data_parser import Task, TimeWindow


def partition_orbits(tasks: Dict[int, Task], gap_threshold: float = 3600.0) -> List[Tuple[float, float]]:
    """根据时间窗的时间聚类推断轨道划分。

    算法：收集所有时间窗的起止时间，按起始时间排序，
    相邻时间窗间隔超过gap_threshold(默认3600秒=1小时)则认为是不同轨道。

    返回轨道列表：[(orbit_start, orbit_end), ...]，并为每个时间窗标记orbit_id。
    """
    # 收集所有时间窗及其引用
    all_tws: List[Tuple[float, float, TimeWindow]] = []
    for task in tasks.values():
        for tw in task.time_windows:
            all_tws.append((tw.start, tw.end, tw))

    if not all_tws:
        return []

    # 按起始时间排序
    all_tws.sort(key=lambda x: x[0])

    # 聚类
    orbits: List[Tuple[float, float]] = []
    cluster_tws: List[TimeWindow] = []
    cluster_start = all_tws[0][0]
    cluster_end = all_tws[0][1]
    cluster_tws.append(all_tws[0][2])

    for j in range(1, len(all_tws)):
        start_j, end_j, tw_j = all_tws[j]
        if start_j - cluster_end > gap_threshold:
            # 新轨道
            orbit_id = len(orbits)
            orbits.append((cluster_start, cluster_end))
            for tw in cluster_tws:
                tw.orbit_id = orbit_id
            cluster_start = start_j
            cluster_end = end_j
            cluster_tws = [tw_j]
        else:
            cluster_end = max(cluster_end, end_j)
            cluster_tws.append(tw_j)

    # 最后一个聚类
    orbit_id = len(orbits)
    orbits.append((cluster_start, cluster_end))
    for tw in cluster_tws:
        tw.orbit_id = orbit_id

    return orbits


def compute_t_star(tasks: Dict[int, Task]):
    """计算每个时间窗的星下点时刻 t* = -pb/pa。"""
    for task in tasks.values():
        for tw in task.time_windows:
            if abs(tw.pa) > 1e-12:
                tw.t_star = -tw.pb / tw.pa
            else:
                # pa≈0意味着pitch近似常数，取时间窗中点
                tw.t_star = (tw.start + tw.end) / 2.0
