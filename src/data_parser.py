"""数据解析模块：解析Task文件和Timewindow文件。"""

import os
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Dict, Optional

# 基准时间：2013-04-20 00:00:00
EPOCH = datetime(2013, 4, 20, 0, 0, 0)


@dataclass
class TimeWindow:
    """一个观测时间窗。"""
    start: float        # 起始时间(秒, 从EPOCH起算)
    end: float          # 结束时间(秒)
    duration: float     # 时间窗跨度(秒, 来自Timewindow文件)
    ra: float           # roll角线性系数a
    rb: float           # roll角常数项b
    pa: float           # pitch角线性系数a
    pb: float           # pitch角常数项b
    orbit_id: int = -1  # 所属轨道ID(后续由orbit_partition填充)
    t_star: float = 0.0 # 星下点时刻(pitch=0时刻)
    obs_duration: float = 0.0  # 观测持续时间(秒, 来自Task.duration)
    # 质量预处理后的有效开始时间区间
    s_eff_min: Optional[float] = None
    s_eff_max: Optional[float] = None


@dataclass
class Task:
    """一个观测任务。"""
    task_id: int
    latitude: float
    longitude: float
    priority: int
    duration: float         # 观测持续时间(秒)
    time_windows: List[TimeWindow] = field(default_factory=list)
    deadline: Optional[float] = None   # 交付期(秒)
    q_min: float = 1.0                 # 最低质量要求


def datetime_to_seconds(year, month, day, hour, minute, sec) -> float:
    """将日期时间转换为从EPOCH起算的秒数。"""
    dt = datetime(int(year), int(month), int(day),
                  int(hour), int(minute), int(float(sec)))
    frac = float(sec) - int(float(sec))
    return (dt - EPOCH).total_seconds() + frac


def parse_task_file(filepath: str) -> Dict[int, Task]:
    """解析Task文件，返回 {task_id: Task} 字典。"""
    tasks = {}
    with open(filepath, 'r') as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        line1 = lines[i].strip()
        if not line1:
            i += 1
            continue
        # 第一行可忽略（格式行）
        i += 1
        if i >= len(lines):
            break
        line2 = lines[i].strip()
        if not line2:
            i += 1
            continue
        parts = line2.split()
        if len(parts) >= 5:
            task_id = int(parts[0])
            lat = float(parts[1])
            lon = float(parts[2])
            priority = int(parts[3])
            duration = float(parts[4])
            tasks[task_id] = Task(
                task_id=task_id,
                latitude=lat,
                longitude=lon,
                priority=priority,
                duration=duration,
            )
        i += 1

    return tasks


def parse_timewindow_file(filepath: str, tasks: Dict[int, Task]) -> Dict[int, Task]:
    """解析Timewindow文件，将时间窗信息添加到tasks中。"""
    with open(filepath, 'r') as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        parts = line.split()
        # 判断是否为TaskID行（只有一个整数）
        if len(parts) == 1:
            try:
                task_id = int(parts[0])
            except ValueError:
                i += 1
                continue
            i += 1
            # 读取该任务的所有时间窗
            while i < len(lines):
                tw_line = lines[i].strip()
                if not tw_line:
                    i += 1
                    continue
                tw_parts = tw_line.split()
                # 时间窗行至少有17个字段
                if len(tw_parts) >= 17:
                    start_sec = datetime_to_seconds(
                        tw_parts[0], tw_parts[1], tw_parts[2],
                        tw_parts[3], tw_parts[4], tw_parts[5]
                    )
                    end_sec = datetime_to_seconds(
                        tw_parts[6], tw_parts[7], tw_parts[8],
                        tw_parts[9], tw_parts[10], tw_parts[11]
                    )
                    duration = float(tw_parts[12])
                    ra = float(tw_parts[13])
                    rb = float(tw_parts[14])
                    pa = float(tw_parts[15])
                    pb = float(tw_parts[16])

                    tw = TimeWindow(
                        start=start_sec,
                        end=end_sec,
                        duration=duration,
                        ra=ra, rb=rb, pa=pa, pb=pb,
                    )
                    if task_id in tasks:
                        tasks[task_id].time_windows.append(tw)
                    i += 1
                else:
                    # 不是时间窗行，退出内层循环
                    break
        else:
            i += 1

    return tasks


def load_instance(task_filepath: str, tw_filepath: str) -> Dict[int, Task]:
    """加载一个完整的问题实例。"""
    tasks = parse_task_file(task_filepath)
    tasks = parse_timewindow_file(tw_filepath, tasks)
    # 将任务的观测持续时间复制到每个时间窗
    for task in tasks.values():
        for tw in task.time_windows:
            tw.obs_duration = task.duration
    return tasks


def get_instance_path(data_dir: str, region: str, n: int):
    """获取实例文件路径。region='Area' or 'World'."""
    task_file = os.path.join(data_dir, f"{region}_Task_{n}.txt")
    tw_file = os.path.join(data_dir, f"{region}_Timewindow_{n}.txt")
    return task_file, tw_file
