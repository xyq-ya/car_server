from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

# 存储 token
AUTH_TOKEN = None

@app.route('/get_token', methods=['POST'])
def get_token():
    """获取 Huawei Cloud IAM token"""
    try:
        # 假设请求体包含 IAM 认证所需的 credentials
        auth_data = request.get_json()
        if not auth_data:
            return jsonify({"error": "Missing auth data"}), 400

        # Huawei Cloud IAM token endpoint
        url = "https://iam.myhuaweicloud.com/v3/auth/tokens"
        
        # 发送请求获取 token
        response = requests.post(url, json=auth_data)
        
        if response.status_code == 201:
            global AUTH_TOKEN
            AUTH_TOKEN = response.headers.get('X-Subject-Token')
            return jsonify({"token": AUTH_TOKEN}), 200
        else:
            return jsonify({"error": "Failed to get token", "details": response.text}), response.status_code
            
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/get_device_shadow/<project_id>/<device_id>', methods=['GET'])
def get_device_shadow(project_id, device_id):
    """获取设备影子数据并分类提取"""
    try:
        if not AUTH_TOKEN:
            return jsonify({"error": "No token available, please authenticate first"}), 401

        # Huawei Cloud IoTDA device shadow endpoint
        url = f"https://05191828ec.st1.iotda-app.cn-north-4.myhuaweicloud.com/v5/iot/{project_id}/devices/{device_id}/shadow"
        
        headers = {
            "X-Auth-Token": AUTH_TOKEN,
            "Content-Type": "application/json"
        }

        # 发送请求获取设备影子数据
        response = requests.get(url, headers=headers)
        
        if response.status_code != 200:
            return jsonify({"error": "Failed to get device shadow", "details": response.text}), response.status_code

        # 解析响应数据
        shadow_data = response.json()
        
        # 分类提取数据
        categorized_data = {
            "device_id": shadow_data.get("device_id", ""),
            "services": {}
        }
        
        # 对每个 service 的数据进行分类
        # for service in shadow_data.get("shadow", []):
        #     service_id = service.get("service_id")
        #     categorized_data["services"][service_id] = {
        #         "desired_properties": service.get("desired", {}).get("properties"),
        #         "desired_event_time": service.get("desired", {}).get("event_time"),
        #         "reported_properties": service.get("reported", {}).get("properties"),
        #         "desired_event_time": service.get("reported", {}).get("event_time"),
        #         "version": service.get("version")
        #     }
        # 存储按 service_id 分组的最新数据
        latest_services = {}

        for service in shadow_data.get("shadow", []):
            service_id = service.get("service_id")
            reported = service.get("reported", {})
            current_event_time = reported.get("event_time")
            
            # 如果当前 service_id 未记录，或当前时间更新，则更新数据
            if service_id not in latest_services or \
            current_event_time > latest_services[service_id]["reported_event_time"]:
                latest_services[service_id] = {
                    "desired_event_time": service.get("desired", {}).get("event_time"),
                    "desired_properties": service.get("desired", {}).get("properties"),
                    "reported_event_time": current_event_time,
                    "reported_properties": reported.get("properties"),
                    "version": service.get("version")
                }

        # 将结果存入 categorized_data
        categorized_data["services"] = latest_services

        return jsonify(categorized_data), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    # app.run(debug=True)
    app.run(host='0.0.0.0', port=5002, debug=True)