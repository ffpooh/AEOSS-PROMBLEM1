# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **benchmark dataset repository** for the Agile Earth Observation Satellite Scheduling (AEOSS) problem, published by TU Delft researchers (Lei He, Mathijs de Weerdt, Neil Yorke-Smith). It is licensed under CC-BY-NC.

There is no build system, test framework, or runnable code — this repo contains structured data files and documentation for use in optimization/scheduling algorithm research.

## Dataset Structure

All data lives in `dataSet/AEOSS/Instances/`. Each problem instance consists of two paired files:

- `Area_Task_<N>.txt` / `Area_Timewindow_<N>.txt` — China region, N ∈ {50, 75, 100, ..., 400} (15 instances, step 25)
- `World_Task_<N>.txt` / `World_Timewindow_<N>.txt` — Worldwide region, N ∈ {50, 100, 150, ..., 600} (12 instances, step 50)

## Data Formats

**Task file** — each task is two lines; only the second line matters:
```
TaskID  Latitude  Longitude  Priority  Duration  [ignored]  [ignored]
```

**Time window file** — each task block starts with its TaskID, followed by one line per time window (tasks with no windows appear as TaskID only):
```
TaskID
StartYear StartMonth StartDay StartHour StartMin StartSec  EndYear EndMonth EndDay EndHour EndMin EndSec  Duration  ra  rb  pa  pb
```

## Problem Definition

- **Horizon**: 24 hours (April 20–21, 2013, seconds from midnight)
- **Objective**: Maximize total `Priority` (revenue) of scheduled observations
- **Constraints**:
  1. Each task observed at most once (select one time window if multiple exist)
  2. Observation must finish before the time window ends
  3. Sufficient transition time between consecutive observations

**Transition time calculation** between task i and task j:
```
roll_i   = ra_i * starttime_i + rb_i
roll_j   = ra_j * starttime_j + rb_j
pitch_i  = pa_i * starttime_i + pb_i
pitch_j  = pa_j * starttime_j + pb_j
T        = |roll_i - roll_j| + |pitch_i - pitch_j|

transition_time =
  T > 90:        T/3   + 22
  60 < T ≤ 90:   T/2.5 + 16
  30 < T ≤ 60:   T/2   + 10
  10 < T ≤ 30:   T/1.5 + 5
  T ≤ 10:        35/3
```

All times (start, end, duration, transition) are in **seconds**.

## Reference Material

- `dataSet/AEOSS/Readme.txt` — authoritative dataset specification
- `description/问题一-v2.docx` — Chinese problem statement
- `reference/敏捷卫星协同调度模型与算法.pdf` — Chinese reference paper on scheduling models and algorithms
