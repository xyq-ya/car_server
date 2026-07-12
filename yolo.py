from ultralytics import YOLO

# 加载你训练好的 fall.pt 模型
model = YOLO("fall.pt")

# 使用后端 Flask 提供的视频流进行实时检测
video_stream_url = "http://192.168.43.209:5001/video_feed"
model.predict(source=video_stream_url, show=True, conf=0.5)
