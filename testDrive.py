#!/usr/bin/env python3
# coding=utf-8
import os
import time
import sys

from Rosmaster_Lib import Rosmaster
g_debug = True
g_cmd = 1
g_speed = 10  # 预先定义g_speed并赋予默认值
if len(sys.argv) > 2:
    g_cmd = int(sys.argv[1])
    g_speed = int(sys.argv[2])
print(f'cmd:{g_cmd}')
print(f'speed:{g_speed}')
# 小车底层处理库
g_bot = Rosmaster(debug=g_debug)
# 启动线程接收串口数据
g_bot.create_receive_threading()

if __name__ == '__main__':
    # 控制小车向前、向后、向左、向右等运动。
    # state=[0, 7],=0停止,=1前进,=2后退,=3向左,=4向右,=5左旋,=6右旋,=7停车
    # speed=[-100, 100]，=0停止。
    # adjust=True开启陀螺仪辅助运动方向。=False则不开启。(此功能未开通)
    # Control the car forward, backward, left, right and other movements.
    # State =[0~6],=0 stop,=1 forward,=2 backward,=3 left,=4 right,=5 spin left,=6 spin right
    # Speed =[-100, 100], =0 Stop.
    # Adjust =True Activate the gyroscope auxiliary motion direction.  If =False, the function is disabled.(This function is not enabled)
    g_bot.set_car_run(g_cmd, g_speed, adjust=False)
    if (g_cmd == 7):
        os._exit(-1) 
    # 主线程保持运行，直到用户中断
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Exiting...")
