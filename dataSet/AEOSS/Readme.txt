Dataset title: Agile Earth Observation Satellite Scheduling Problem
Authors: Lei He (l.he@tudelft.nl), Mathijs de Weerdt (M.M.deWeerdt@tudelft.nl), Neil Yorke-Smith (N.Yorke-Smith@tudelft.nl)
License: CC-BY-NC

Description: This dataset contains the instances for a single Agile Earth Observation Satellite Scheduling (AEOSS) problem. In each instance, the tasks are generated according to a uniform random distribution over two geographical regions: China and the whole world. For the Chinese area distribution mode, fifteen instances are designed and the number of orders contained in these instances changes from 50 to 400 with an increment of 25. For the worldwide distribution mode, twelve instances are designed and the number of orders contained in these instances changes from 50 to 600 with an increment of 50.The scheduling horizon is one day from 00:00:00, April 20, 2013 to 00:00:00, April 21, 2013. Each task might have no or multiple time windows within the scheduling horizon.

Each instance has two files, one for the task information and the other for the time window information. The naming convention is “area/world_task/timewindow_numberoftasks”.

In the task file, each task is described with two lines. The first line can be ignored. In the second line, the first five numbers are: the task ID, the latitude, the longitude, the priority (i.e., revenue, the objective is to maximize the total revenue of all the tasks observed), the duration of the task. The other two numbers can be ignored.

In the time window file, each task has (1+the number of time windows) lines. The first line specifies the ID of the task (same as the one in the task file). From the second line on, each line specifies a time window. If a task has no time window, there is no time window line for this task below its ID. Each time window line consists of “the start of the time window (year, month, day, hour, minute, second), the end of the time window (year, month, day, hour, minute, second), the duration of the time window (second), a of roll angle(ra), b of roll angle(rb),a of pitch angle (pa), b of pitch angle (pb)”. The last four parameters are used to calculate the transition time, which will be explained below.

The objective is to maximize the total revenue of all the tasks observed (this is an over-subscribed problem).
Constraints:
(1) Uniqueness constraint: each task can be observed at most once (therefore, a time window should be selected for the observation of the task from its multiple time windows).
(2) Time window constraint: each task must be observed in one of its time window. The observation of a task must end before the end of its time window.
(3) Transition constraint: the time between each two adjacent observations should be long enough for the transition.

To calculate the transition time between task i and task j, the total angle to transit should be calculated first by:
Let T be the transition angle
T=|ra_i*starttime_i+rb_i-ra_j*starttime_j+rb_j|+|pa_i*starttime_i+pb_i-pa_j*starttime_j+pb_j|

The parameters ra, rb, pa, pb are the parameters of the fitted linear function between the start time of the observation and the angle. For instances, ra is the slope of the function and rb is the constant term. The roll angle at time t is calculated by: roll angle= ra*t+rb.
Then transition time is calculated by a piecewise function: 
If T > 90, time = T/3+22;
If 60<T<=90, time = T/2.5+16;
If 30<T<=60, time = T/2+10;
If 10<T<=30, time = T/1.5+5;
If T<=10, time = 35/3;
