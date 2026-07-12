#!/usr/bin/env python3
import subprocess
import json
from flask import Flask, request, jsonify
import os
import time

app = Flask(__name__)

# Configuration
CONTAINERS = {
    "mapping": {
        "image": "yahboomtechnology/ros-foxy:5.0.1",
        "container_id": "3f49d444d159",
        "name": "exciting_haibt",
        "id_file": "/tmp/mapping_container_id.txt"
    },
    "tracking": {
        "image": "icar/ros-foxy:1.0.2",
        "container_id": "0a50d1aa82f1",
        "name": "frosty_elion",
        "id_file": "/tmp/tracking_container_id.txt"
    }
}
HOST_HOME = "/home/user"  # Adjust to actual host home directory
processes = {}

# Helper functions
def run_shell_command(command, shell=True, capture_output=True):
    """Execute a shell command and return the result."""
    try:
        result = subprocess.run(command, shell=shell, capture_output=capture_output, text=True,timeout=30)
        if capture_output:
            return {"success": result.returncode == 0, "output": result.stdout, "error": result.stderr}
        return {"success": result.returncode == 0}
    except Exception as e:
        return {"success": False, "error": str(e)}

def is_container_running(container_id):
    """Check if a container is running."""
    result = run_shell_command(f"docker ps -q --filter id={container_id}")
    return result["success"] and result["output"].strip() == container_id

def get_container_id(container_type):
    """Retrieve or confirm the container ID for the specified container type."""
    container_id = CONTAINERS[container_type]["container_id"]
    id_file = CONTAINERS[container_type]["id_file"]
    if is_container_running(container_id):
        with open(id_file, 'w') as f:
            f.write(container_id)
        return container_id
    if os.path.exists(id_file):
        with open(id_file, 'r') as f:
            stored_id = f.read().strip()
        if stored_id == container_id:
            return container_id
    return None

def start_docker(container_type):
    """Start the specified Docker container."""
    container_id = CONTAINERS[container_type]["container_id"]
    if is_container_running(container_id):
        return {"success": True, "container_id": container_id, "message": f"{container_type} container already running"}
    result = run_shell_command(f"docker start {container_id}")
    if result["success"]:
        time.sleep(2)  # Wait for container to start
        if is_container_running(container_id):
            with open(CONTAINERS[container_type]["id_file"], 'w') as f:
                f.write(container_id)
            return {"success": True, "container_id": container_id, "container_type": container_type}
        return {"success": False, "error": f"Failed to start {container_type} container"}
    return result

def stop_docker(container_type):
    """Stop the specified Docker container."""
    container_id = get_container_id(container_type)
    if container_id:
        result = run_shell_command(f"docker stop {container_id}")
        if result["success"] and os.path.exists(CONTAINERS[container_type]["id_file"]):
            os.remove(CONTAINERS[container_type]["id_file"])
        return result
    return {"success": False, "error": f"No running {container_type} container found"}

def execute_in_docker(container_type, command):
    """Execute a command inside the specified Docker container."""
    container_id = get_container_id(container_type)
    if not container_id:
        return {"success": False, "error": f"No running {container_type} container found. Start the container first."}
        # 添加 ROS 2 环境加载
        
    # full_command = f"source /opt/ros/foxy/setup.bash && {command}"
    # return run_shell_command(f"docker exec {container_id} bash -c '{full_command}'")

    # return run_shell_command(f"docker exec {container_id} bash -ic '{command}'")
    try:
        proc=subprocess.Popen(
            f"docker exec {container_id} bash -ic '{command}'",
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        processes[command] = proc
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

# API Endpoints
@app.route('/start_docker', methods=['POST'])
def api_start_docker():
    """Start a Docker container."""
    data = request.get_json() or {}
    container_type = data.get("container_type", "").lower()
    if container_type not in CONTAINERS:
        return jsonify({"success": False, "error": "Invalid container_type. Use 'mapping' or 'tracking'"})
    result = start_docker(container_type)
    return jsonify(result)

@app.route('/stop_docker', methods=['POST'])
def api_stop_docker():
    """Stop a Docker container."""
    data = request.get_json() or {}
    container_type = data.get("container_type", "").lower()
    if container_type not in CONTAINERS:
        return jsonify({"success": False, "error": "Invalid container_type. Use 'mapping' or 'tracking'"})
    result = stop_docker(container_type)
    return jsonify(result)

@app.route('/radar_tracking', methods=['POST'])
def api_radar_tracking():
    """Start radar tracking functionality."""
    commands = [
        "ros2 run icar_bringup Mcnamu_driver_X3",
        "ros2 launch sllidar_ros2 sllidar_launch.py",
        "ros2 run icar_laser laser_Tracker_a1_X3"
    ]
    results = []
    for cmd in commands:
        results.append(execute_in_docker("tracking", cmd))
    return jsonify({"success": all(r["success"] for r in results), "results": results})

@app.route('/obstacle_avoidance', methods=['POST'])
def api_obstacle_avoidance():
    """Start radar obstacle avoidance functionality."""
    commands = [
        "ros2 run icar_bringup Mcnamu_driver_X3",
        "ros2 launch sllidar_ros2 sllidar_launch.py",
        "ros2 run icar_laser laser_Avoidance_a1_X3"
    ]
    results = []
    for cmd in commands:
        results.append(execute_in_docker("tracking", cmd))
    return jsonify({"success": all(r["success"] for r in results), "results": results})

@app.route('/slam_mapping', methods=['POST'])
def api_slam_mapping():
    """Start SLAM mapping functionality."""
    commands = [
        "ros2 launch yahboomcar_nav map_gmapping_launch.py",
        "ros2 launch yahboomcar_nav display_map_launch.py",
        "ros2 run yahboomcar_ctrl yahboom_keyboard"
    ]
    results = []
    for cmd in commands:
        results.append(execute_in_docker("mapping", cmd))
    return jsonify({"success": all(r["success"] for r in results), "results": results})

@app.route('/save_map', methods=['POST'])
def api_save_map():
    """Save the SLAM map."""
    result = execute_in_docker("mapping", "ros2 launch yahboomcar_nav save_map_launch.py")
    return jsonify(result)

@app.route('/navigation', methods=['POST'])
def api_navigation():
    """Start navigation functionality (DWA or TEB)."""
    data = request.get_json() or {}
    algo = data.get("algorithm", "dwa").lower()
    launch_file = "navigation_dwa_launch.py" if algo == "dwa" else "navigation_teb_launch.py"
    commands = [
        "ros2 launch yahboomcar_nav laser_bringup_launch.py",
        "ros2 launch yahboomcar_nav display_nav_launch.py",
        f"ros2 launch yahboomcar_nav {launch_file}"
    ]
    results = []
    for cmd in commands:
        results.append(execute_in_docker("mapping", cmd))
    return jsonify({"success": all(r["success"] for r in results), "results": results})

@app.route('/set_pose', methods=['POST'])
def api_set_pose():
    """Set initial pose for navigation (requires RViz interaction, placeholder)."""
    return jsonify({"success": False, "error": "Manual pose setting via RViz required"})

@app.route('/set_goal', methods=['POST'])
def api_set_goal():
    """Set navigation goal (requires RViz interaction, placeholder)."""
    return jsonify({"success": False, "error": "Manual goal setting via RViz required"})

@app.route('/status', methods=['GET'])
def api_status():
    """Check system status for both containers."""
    status = {}
    for container_type, info in CONTAINERS.items():
        container_id = get_container_id(container_type)
        status[container_type] = {
            "docker_running": bool(container_id and is_container_running(container_id)),
            "container_id": container_id,
            "image": info["image"],
            "name": info["name"]
        }
    return jsonify(status)

@app.route('/stop_slam', methods=['POST'])
def api_stop_slam():
    for cmd, proc in processes.items():
        proc.terminate()  # 终止进程
    processes.clear()
    return jsonify({"success": True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, debug=True)