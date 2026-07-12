# import os
# import cv2
# import time
# from ultralytics import YOLO
# from Rosmaster_Lib import Rosmaster

# # 初始化 Rosmaster 库：打开串口连接小车控制板
# rosmaster = Rosmaster(debug=False)
# rosmaster.create_serial()

# # 初始化摄像头（/dev/video0），适配 Jetson USB 摄像头
# cap = cv2.VideoCapture(0)
# if not cap.isOpened():
#     print("摄像头打开失败")
#     exit()

# # 加载跌倒检测模型（YOLOv5/yolo11格式）
# model = YOLO("/home/jetson/Rosmaster-App/rosmaster/bestfall.pt")

# print("跌倒检测模型加载成功，开始监测...")

# # 主循环
# while True:
#     ret, frame = cap.read()
#     if not ret:
#         print("⚠图像获取失败，跳过当前帧")
#         continue

#     # 推理
#     results = model.predict(source=frame, conf=0.5, verbose=False)

#     fall_detected = False
#     for result in results:
#         if result.boxes is not None:
#             for box in result.boxes:
#                 cls_id = int(box.cls[0])
#                 conf = float(box.conf[0])
#                 if cls_id == 0 and conf > 0.5:  # 跌倒类别为0
#                     fall_detected = True
#                     break
#         if fall_detected:
#             break

#     # 跌倒报警
#     if fall_detected:
#         print("检测到跌倒！蜂鸣器响起！")
#         rosmaster.set_beep(500)  # 响500ms
#         time.sleep(1.0)          # 防止连续报警

#     # 显示检测结果（调试可用）
#     annotated_frame = results[0].plot()
#     cv2.imshow("Fall Detection", annotated_frame)
#     if cv2.waitKey(1) & 0xFF == ord("q"):
#         break

# # 清理资源
# cap.release()
# cv2.destroyAllWindows()
