#!/usr/bin/env python3
# coding=utf-8
import os
import time
import sys
import threading
from Rosmaster_Lib import Rosmaster

# 全局变量
g_debug = True
g_speed = 30  # 默认速度
g_bot = None
g_running = True

def get_keyboard_input():
    """
    获取键盘输入的函数
    适用于不同操作系统
    """
    try:
        import msvcrt  # Windows
        return msvcrt.getch().decode('utf-8').lower()
    except ImportError:
        import select
        import tty
        import termios
        
        # Linux/Mac
        old_settings = termios.tcgetattr(sys.stdin)
        try:
            tty.setraw(sys.stdin.fileno())
            if select.select([sys.stdin], [], [], 0.1):
                key = sys.stdin.read(1).lower()
                return key
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        return None

def keyboard_listener():
    """
    键盘监听线程函数
    """
    global g_running, g_bot, g_speed
    
    print("键盘控制说明:")
    print("W/w - 前进")
    print("S/s - 后退") 
    print("A/a - 左转")
    print("D/d - 右转")
    print("Q/q - 左旋")
    print("E/e - 右旋")
    print("空格 - 停止")
    print("+ - 增加速度")
    print("- - 减少速度")
    print("ESC/x - 退出程序")
    print("=" * 40)
    print(f"当前速度: {g_speed}")
    print("开始控制...")
    
    while g_running:
        key = get_keyboard_input()
        
        if key is None:
            continue
            
        # 处理键盘输入
        if key == 'w':
            # 前进
            g_bot.set_car_run(1, g_speed, adjust=False)
            print(f"前进 - 速度: {g_speed}")
            
        elif key == 's':
            # 后退
            g_bot.set_car_run(2, g_speed, adjust=False)
            print(f"后退 - 速度: {g_speed}")
            
        elif key == 'a':
            # 左转
            g_bot.set_car_run(3, g_speed, adjust=False)
            print(f"左转 - 速度: {g_speed}")
            
        elif key == 'd':
            # 右转
            g_bot.set_car_run(4, g_speed, adjust=False)
            print(f"右转 - 速度: {g_speed}")
            
        elif key == 'q':
            # 左旋
            g_bot.set_car_run(5, g_speed, adjust=False)
            print(f"左旋 - 速度: {g_speed}")
            
        elif key == 'e':
            # 右旋
            g_bot.set_car_run(6, g_speed, adjust=False)
            print(f"右旋 - 速度: {g_speed}")
            
        elif key == ' ':
            # 停止
            g_bot.set_car_run(0, 0, adjust=False)
            print("停止")
            
        elif key == '+' or key == '=':
            # 增加速度
            if g_speed < 100:
                g_speed += 5
                print(f"速度增加到: {g_speed}")
            else:
                print("速度已达到最大值!")
                
        elif key == '-':
            # 减少速度
            if g_speed > 5:
                g_speed -= 5
                print(f"速度减少到: {g_speed}")
            else:
                print("速度已达到最小值!")
                
        elif key == '\x1b' or key == 'x':  # ESC键或x键
            # 退出
            print("退出程序...")
            g_running = False
            break
            
        time.sleep(0.1)

def main():
    """
    主函数
    """
    global g_bot, g_running
    
    # 初始化小车
    g_bot = Rosmaster(debug=g_debug)
    
    # 启动接收线程
    g_bot.create_receive_threading()
    
    # 启动键盘监听线程
    keyboard_thread = threading.Thread(target=keyboard_listener)
    keyboard_thread.daemon = True
    keyboard_thread.start()
    
    try:
        # 主线程保持运行
        while g_running:
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        print("\n收到中断信号，正在退出...")
        g_running = False
        
    finally:
        # 停止小车
        g_bot.set_car_run(0, 0, adjust=False)
        print("小车已停止")
        
        # 等待线程结束
        keyboard_thread.join(timeout=1.0)
        
        # 退出程序
        os._exit(0)

if __name__ == '__main__':
    main()
