import json
import time
import threading
from datetime import datetime
from flask import Flask, request, jsonify, Response
from flask_sock import Sock
from flask_cors import CORS
from Rosmaster_Lib import Rosmaster
from camera_rosmaster import Rosmaster_Camera

app = Flask(__name__)
CORS(app)  # 允许所有来源跨域
sock = Sock(app)

# 全局变量声明
bot = None
robot_status = {
    "battery": 0,
    "speed": 0,
    "temperature": 0,
    "humidity": 0,
    "connection_time": 0,
    "commands_sent": 0
}
clients = set()
last_heartbeat = time.time()

# 初始化摄像头（关闭debug）
camera = Rosmaster_Camera(video_id=0, debug=False)

# 新增摄像头开关变量
camera_enabled = True

def initialize_robot():
    global bot
    try:
        # bot = Rosmaster(debug=True)
        bot = Rosmaster(debug=False)
        # bot.create_receive_threading()
        # time.sleep(1)
        # bot.set_beep(50)
        # time.sleep(1)
        # bot.set_auto_report_state(True, forever=True)
        # print("初始化完成")
        return True
    except Exception as e:
        # print(f"初始化失败: {e}")
        return False

if not initialize_robot():
    pass
    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 警告: 机器人初始化失败!")

def log_command(command, params, client_info=""):
    """记录指令日志"""
    pass
    # timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # print(f"[{timestamp}] 收到指令: {command}, 参数: {params} {client_info}")

def update_robot_status():
    """更新机器人状态信息"""
    global robot_status
    if bot is None:
        # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 未初始化Rosmaster对象，无法更新状态")
        return
    try:
        voltage = bot.get_battery_voltage()
        battery_percent = max(0, min(100, int((voltage - 9) / 3 * 100)))
        vx, vy, vz = bot.get_motion_data()
        speed = max(abs(vx), abs(vy), abs(vz)) * 100
        robot_status.update({
            "battery": battery_percent,
            "speed": round(speed, 1),
            "temperature": 25 + (time.time() % 10),
            "humidity": 40 + (time.time() % 15),
        })
    except Exception as e:
        pass
        # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 状态更新错误: {e}")

def sensor_data_thread():
    """传感器数据采集线程"""
    while True:
        try:
            update_robot_status()
            data = {
                "type": "SENSOR",
                "voltage": bot.get_battery_voltage() if bot else 0,
                "speed": robot_status["speed"],
                "temperature": robot_status["temperature"],
                "humidity": robot_status["humidity"]
            }
            for client in list(clients):
                try:
                    client.send(json.dumps(data))
                except:
                    clients.remove(client)
            time.sleep(0.5)
        except Exception as e:
            time.sleep(1)
            # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 传感器线程异常: {e}")

if bot:
    sensor_thread = threading.Thread(target=sensor_data_thread, daemon=True)
    sensor_thread.start()
    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 传感器线程已启动")
else:
    pass
    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 未启动传感器线程")

@app.route('/')
def index():
    """主页面"""
    return "ROS小车控制服务已运行"

@app.route('/toggle_camera', methods=['POST'])
def toggle_camera():
    global camera_enabled
    data = request.json
    action = data.get('action', 'toggle')
    if action == 'off':
        camera_enabled = False
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 摄像头已关闭")
        return jsonify({"status": "success", "message": "摄像头已关闭"})
    elif action == 'on':
        camera_enabled = True
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 摄像头已开启")
        return jsonify({"status": "success", "message": "摄像头已开启"})
    else:  # toggle
        camera_enabled = not camera_enabled
        state = "开启" if camera_enabled else "关闭"
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 摄像头已{state}")
        return jsonify({"status": "success", "message": f"摄像头已{state}"})

def gen_camera_stream():
    """摄像头帧生成器，返回MJPEG流"""
    import cv2
    import time
    last_log = time.time()
    while True:
        if not camera_enabled:
            # 摄像头关闭时，输出一张空白图片或直接等待
            time.sleep(0.2)
            continue
        ret, frame = camera.get_frame()
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] get_frame ret={ret}")
        if not ret:
            if time.time() - last_log > 2:
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 警告: 摄像头未获取到画面")
                last_log = time.time()
            time.sleep(0.05)
            continue
        ret2, jpeg = cv2.imencode('.jpg', frame)
        if not ret2:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 警告: 帧编码失败")
            continue
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 视频流帧输出")
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')

@app.route('/video_feed')
def video_feed():
    """视频流接口（MJPEG）"""
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] /video_feed 被访问")
    return Response(gen_camera_stream(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/control', methods=['POST'])
def control():
    """控制指令接口"""
    global robot_status
    if bot is None:
        return jsonify({"status": "error", "message": "小车未初始化"})
    try:
        data = request.json
        command = data.get('command')
        params = data.get('params', {})
        speed = params.get('speed', 80)  # 默认速度80

        if command == 'FORWARD':
            bot.set_car_run(1, speed)
            return jsonify({"status": "success", "message": f"前进: S={speed}"})
        elif command == 'BACKWARD':
            bot.set_car_run(2, speed)
            return jsonify({"status": "success", "message": f"后退: S={speed}"})
        elif command == 'LEFT':
            bot.set_car_run(3, speed)
            return jsonify({"status": "success", "message": f"左移: S={speed}"})
        elif command == 'RIGHT':
            bot.set_car_run(4, speed)
            return jsonify({"status": "success", "message": f"右移: S={speed}"})
        elif command == 'TURN_LEFT':
            bot.set_car_run(5, speed)
            return jsonify({"status": "success", "message": f"左转: S={speed}"})
        elif command == 'TURN_RIGHT':
            bot.set_car_run(6, speed)
            return jsonify({"status": "success", "message": f"右转: S={speed}"})
        elif command == 'STOP':
            bot.set_car_run(0, 0)
            return jsonify({"status": "success", "message": "已停止"})
        elif command == 'SERVO':
            servo_id = params.get('id')
            angle = params.get('angle')
            if 1 <= servo_id <= 4 and 0 <= angle <= 180:
                # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行舵机指令: 舵机 #{servo_id} 到 {angle}度")
                bot.set_pwm_servo(servo_id, angle)
                return jsonify({"status": "success", "message": f"舵机{servo_id}设置到{angle}度"})
            return jsonify({"status": "error", "message": "无效舵机参数"})
        elif command == 'BEEP':
            duration = params.get('duration', 500)
            beep_time = max(1, min(2550, duration)) // 10
            # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行蜂鸣器指令: 持续 {beep_time * 10}ms")
            bot.set_beep(beep_time)
            return jsonify({"status": "success", "message": f"蜂鸣器: {duration}ms"})
        elif command == 'CAMERA':
            # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行摄像头切换指令")
            return jsonify({"status": "success", "message": "摄像头状态已切换"})
        elif command == 'CALIBRATE':
            # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行舵机校准指令")
            bot.set_uart_servo_offset(0)
            return jsonify({"status": "success", "message": "舵机校准中..."})
        elif command == 'FOLLOWLINE':
            bot.set_follow_line(1)
            return jsonify({"status": "success", "message": "开始巡线"})
        elif command == 'STOPLINE':
            bot.set_follow_line(0)
            return jsonify({"status": "success", "message": "停止巡线"})
        return jsonify({"status": "error", "message": "未知指令"})
    except Exception as e:
        # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 指令处理错误: {str(e)}")
        return jsonify({"status": "error", "message": str(e)})

@sock.route('/ws')
def websocket(ws):
    """WebSocket连接处理"""
    global bot
    if bot is None:
        ws.send(json.dumps({"status": "error", "message": "小车未初始化"}))
        return
    client_ip = ws.environ.get('REMOTE_ADDR', 'unknown')
    clients.add(ws)
    connection_time = time.time()
    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 客户端 {client_ip} 已连接 (WebSocket)")
    try:
        while True:
            data = ws.receive()
            if not data:
                continue
            try:
                command_data = json.loads(data)
                command = command_data.get('command')
                params = command_data.get('params', {})
                speed = params.get('speed', 80)

                if command == 'FORWARD':
                    bot.set_car_run(1, speed)
                    response = {"status": "success", "message": f"前进: S={speed}"}
                elif command == 'BACKWARD':
                    bot.set_car_run(2, speed)
                    response = {"status": "success", "message": f"后退: S={speed}"}
                elif command == 'LEFT':
                    bot.set_car_run(3, speed)
                    response = {"status": "success", "message": f"左移: S={speed}"}
                elif command == 'RIGHT':
                    bot.set_car_run(4, speed)
                    response = {"status": "success", "message": f"右移: S={speed}"}
                elif command == 'TURN_LEFT':
                    bot.set_car_run(5, speed)
                    response = {"status": "success", "message": f"左转: S={speed}"}
                elif command == 'TURN_RIGHT':
                    bot.set_car_run(6, speed)
                    response = {"status": "success", "message": f"右转: S={speed}"}
                elif command == 'STOP':
                    bot.set_car_run(0, 0)
                    response = {"status": "success", "message": "已停止"}
                elif command == 'SERVO':
                    servo_id = params.get('id')
                    angle = params.get('angle')
                    if 1 <= servo_id <= 4 and 0 <= angle <= 180:
                        # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行舵机指令: 舵机 #{servo_id} 到 {angle}度")
                        bot.set_pwm_servo(servo_id, angle)
                        response = {"status": "success", "message": f"舵机{servo_id}设置到{angle}度"}
                    else:
                        response = {"status": "error", "message": "无效舵机参数"}
                elif command == 'BEEP':
                    duration = params.get('duration', 500)
                    beep_time = max(1, min(2550, duration)) // 10
                    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行蜂鸣器指令: 持续 {beep_time * 10}ms")
                    bot.set_beep(beep_time)
                    response = {"status": "success", "message": f"蜂鸣器: {duration}ms"}
                elif command == 'CAMERA':
                    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行摄像头切换指令")
                    response = {"status": "success", "message": "摄像头状态已切换"}
                elif command == 'CALIBRATE':
                    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 执行舵机校准指令")
                    bot.set_uart_servo_offset(0)
                    response = {"status": "success", "message": "舵机校准中..."}
                elif command == 'FOLLOWLINE':
                    bot.set_follow_line(1)
                    response = {"status": "success", "message": "开始巡线"}
                elif command == 'STOPLINE':
                    bot.set_follow_line(0)
                    response = {"status": "success", "message": "停止巡线"}
                else:
                    response = {"status": "error", "message": "未知指令"}
                ws.send(json.dumps(response))
            except json.JSONDecodeError:
                if data == "HEARTBEAT":
                    last_heartbeat = time.time()
                    ws.send(json.dumps({"type": "HEARTBEAT", "time": time.time()}))
                    continue
            if time.time() - connection_time > 1:
                ws.send(json.dumps({
                    "type": "CONNECTION_TIME",
                    "time": int(time.time() - connection_time),
                    "commands": robot_status["commands_sent"]
                }))
                connection_time = time.time()
    except Exception as e:
        pass
        # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] WebSocket错误: {str(e)}")
    finally:
        clients.remove(ws)
        # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 客户端 {client_ip} 已断开连接 (WebSocket)")

if __name__ == '__main__':
    # print("=" * 60)
    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ROS小车控制服务启动")
    # print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 监听地址: 0.0.0.0:5000")
    # print("=" * 60)
    app.run(host='0.0.0.0', port=5001, debug=False)