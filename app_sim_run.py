"""app_sim 启动入口。

app_sim 会通过 subprocess 启动 rosmaster_test.py 控制底盘，但主进程已占用
/dev/myserial，子进程再次打开同一串口会导致 checksum 错误并触发 SerialException。
此处拦截 rosmaster_test.py 调用，改由主进程的 g_bot 直接发指令。
"""

from __future__ import annotations

import io
import subprocess
import tkinter as tk

import cv2

from app_sim import RobotControlApp

_original_popen = subprocess.Popen
_app_holder: dict = {'app': None}


class _MotorProcess:
    """模拟 rosmaster_test.py 子进程，避免重复打开串口。"""

    def __init__(self, cmd: int, speed: int) -> None:
        self.returncode = None
        self.stdout = io.BytesIO(b'')
        self.stderr = None
        self._stopped = False
        bot = _app_holder['app'].g_bot
        if cmd == 7:
            bot.set_car_run(7, speed, adjust=False)
            self._stopped = True
            self.returncode = 0
        else:
            bot.set_car_run(cmd, speed, adjust=False)

    def poll(self):
        if self._stopped:
            return self.returncode
        return None

    def terminate(self) -> None:
        self._stop()

    def kill(self) -> None:
        self._stop()

    def wait(self, timeout=None):
        self._stop()
        return 0

    def _stop(self) -> None:
        if self._stopped:
            return
        app = _app_holder['app']
        app.g_bot.set_car_run(7, app.speed, adjust=False)
        self._stopped = True
        self.returncode = 0


def _is_rosmaster_test_cmd(args) -> bool:
    if not isinstance(args, (list, tuple)) or len(args) < 3:
        return False
    return any('rosmaster_test.py' in str(part) for part in args)


def _patched_popen(args, *popen_args, **popen_kwargs):
    if _is_rosmaster_test_cmd(args):
        app = _app_holder.get('app')
        if app is not None:
            cmd = int(args[-2])
            speed = int(args[-1])
            return _MotorProcess(cmd, speed)
    return _original_popen(args, *popen_args, **popen_kwargs)


subprocess.Popen = _patched_popen

root = tk.Tk()
app = RobotControlApp(root)
_app_holder['app'] = app
root.mainloop()

if app.cap.isOpened():
    app.cap.release()
    cv2.destroyAllWindows()
