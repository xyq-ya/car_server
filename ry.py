import cv2
import time
import os
import numpy as np
from ultralytics import YOLO
from Rosmaster_Lib import Rosmaster
import threading

# Global variables
g_debug = True
g_bot = None
g_running = True

# Control parameters
SPEED_SLOW = 30
SPEED_NORMAL = 60
SPEED_FAST = 100

# Detection parameters
TARGET_DISTANCE = 0.01
DISTANCE_TOLERANCE = 0.01
CENTER_TOLERANCE = 120
CONFIDENCE_THRESHOLD = 0.6
MIN_CONFIDENCE_THRESHOLD = 0.5

# Optimized control parameters
MIN_CONTROL_INTERVAL = 0.03
YOLO_DETECTION_INTERVAL = 3

# Target validation parameters
TARGET_SIZE_MIN = 15
TARGET_SIZE_MAX = 400
TARGET_ASPECT_RATIO_MIN = 0.6
TARGET_ASPECT_RATIO_MAX = 1.6


class Rosmaster_Camera(object):
    def __init__(self, video_id=0, width=1280, height=480, debug=False):
        self.__debug = debug
        self.__video_id = int(video_id)
        self.__state = False
        self.__width = width
        self.__height = height

        self.TYPE_DEPTH_CAMERA = 0x50
        self.TYPE_USB_CAMERA = 0x51
        self.TYPE_WIDE_ANGLE_CAMERA = 0x52

        if self.__video_id == self.TYPE_DEPTH_CAMERA:
            self.__video = cv2.VideoCapture('/dev/camera_depth')
            if self.__debug:
                print("video:camera_depth")
        elif self.__video_id == self.TYPE_USB_CAMERA:
            self.__video = cv2.VideoCapture('/dev/camera_usb')
            if self.__debug:
                print("video:camera_usb")
        elif self.__video_id == self.TYPE_WIDE_ANGLE_CAMERA:
            self.__video = cv2.VideoCapture('/dev/camera_wide_angle')
            if self.__debug:
                print("video:camera_wide_angle")
        else:
            self.__video = cv2.VideoCapture(self.__video_id)
            if self.__debug:
                print("video:", self.__video_id)

        success = self.__video.isOpened()
        if not success:
            if self.__debug:
                print("---------Camera Init Error!------------")
            return
        self.__state = True
        self.__config_camera()

        if self.__debug:
            print("---------Video:0x%02x Init OK!------------" % (self.__video_id))

    def __del__(self):
        if self.__debug:
            print("---------Del Camera!------------")
        self.__video.release()
        self.__state = False

    def __config_camera(self):
        cv_edition = cv2.__version__
        if cv_edition[0] == '3':
            self.__video.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'XVID'))
        else:
            self.__video.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter.fourcc('M', 'J', 'P', 'G'))

        self.__video.set(cv2.CAP_PROP_FRAME_WIDTH, self.__width)
        self.__video.set(cv2.CAP_PROP_FRAME_HEIGHT, self.__height)
        self.__video.set(cv2.CAP_PROP_FPS, 60)  # 设置帧率
        self.__video.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # 减少缓冲区大小

    def isOpened(self):
        return self.__video.isOpened()

    def clear(self):
        if self.isOpened():
            self.__video.release()
        self.__state = False

    def reconnect(self):
        self.clear()
        if self.__video_id == self.TYPE_DEPTH_CAMERA:
            self.__video = cv2.VideoCapture('/dev/camera_depth')
        elif self.__video_id == self.TYPE_USB_CAMERA:
            self.__video = cv2.VideoCapture('/dev/camera_usb')
        elif self.__video_id == self.TYPE_WIDE_ANGLE_CAMERA:
            self.__video = cv2.VideoCapture('/dev/camera_wide_angle')
        else:
            self.__video = cv2.VideoCapture(self.__video_id)

        success, _ = self.__video.read()
        if not success:
            if self.__debug:
                self.__state = False
                print("---------Camera Reconnect Error!------------")
            return False
        if not self.__state:
            if self.__debug:
                print("---------Video:0x%02x Reconnect OK!------------" % self.__video_id)
            self.__state = True
            self.__config_camera()
        return True

    def get_frame(self):
        success, image = self.__video.read()
        if not success:
            return success, bytes({1})
        return success, image


class FastController:
    """Simplified fast controller for immediate response"""

    def __init__(self):
        self.last_control_time = 0
        self.last_action = 0
        self.action_count = 0
        self.horizontal_aligned = False
        self.distance_aligned = False

    def reset(self):
        self.horizontal_aligned = False
        self.distance_aligned = False
        self.action_count = 0

    def should_control(self, current_time):
        return current_time - self.last_control_time >= MIN_CONTROL_INTERVAL

    def calculate_speed(self, offset, max_offset=300):
        """Calculate adaptive speed based on offset"""
        abs_offset = abs(offset)
        if abs_offset > max_offset * 0.7:
            return SPEED_NORMAL
        elif abs_offset > max_offset * 0.3:
            return SPEED_SLOW + 10
        else:
            return SPEED_SLOW


def is_valid_target(bbox, confidence):
    """Fast target validation"""
    if bbox is None:
        return False

    x, y, w, h = bbox

    # Quick size check
    if w < TARGET_SIZE_MIN or h < TARGET_SIZE_MIN:
        return False
    if w > TARGET_SIZE_MAX or h > TARGET_SIZE_MAX:
        return False

    # Quick aspect ratio check
    aspect_ratio = w / h if h > 0 else 0
    if aspect_ratio < TARGET_ASPECT_RATIO_MIN or aspect_ratio > TARGET_ASPECT_RATIO_MAX:
        return False

    # Quick confidence check
    if confidence < MIN_CONFIDENCE_THRESHOLD:
        return False

    return True


def detect_tennis_fast(model, frame):
    """Fast YOLO detection with minimal processing"""
    try:
        # Use smaller input size for faster processing
        results = model(frame, verbose=False, imgsz=320)

        best_bbox = None
        best_confidence = 0.0

        for result in results:
            if result.boxes is not None and len(result.boxes) > 0:
                for box in result.boxes:
                    if int(box.cls) == 2:  # Tennis ball class
                        confidence = float(box.conf[0])
                        if confidence >= MIN_CONFIDENCE_THRESHOLD:
                            x1, y1, x2, y2 = map(int, box.xyxy[0])
                            bbox = (x1, y1, x2 - x1, y2 - y1)

                            if is_valid_target(bbox, confidence) and confidence > best_confidence:
                                best_bbox = bbox
                                best_confidence = confidence

        return best_bbox, best_confidence

    except Exception as e:
        if g_debug:
            print(f"Detection error: {e}")
        return None, 0.0


def detect_tennis_tiled(model, frame):
    """Tiled YOLO detection for small targets when fast detection fails"""
    try:
        height, width = frame.shape[:2]
        tile_height = 480
        tile_width = 640
        num_rows = (height + tile_height - 1) // tile_height
        num_cols = (width + tile_width - 1) // tile_width

        best_bbox = None
        best_confidence = 0.0

        for row in range(num_rows):
            y_start = row * tile_height
            y_end = min(y_start + tile_height, height)
            for col in range(num_cols):
                x_start = col * tile_width
                x_end = min(x_start + tile_width, width)

                tile = frame[y_start:y_end, x_start:x_end]

                # Use reasonable imgsz to upsample tile for better small object detection
                results = model(tile, verbose=False, imgsz=640)

                for result in results:
                    if result.boxes is not None and len(result.boxes) > 0:
                        for box in result.boxes:
                            if int(box.cls) == 2:  # Tennis ball class
                                confidence = float(box.conf[0])
                                # Slightly lower threshold for tiled detection
                                if confidence >= MIN_CONFIDENCE_THRESHOLD + 0.1:
                                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                                    # Adjust coordinates to full frame
                                    bbox = (x1 + x_start, y1 + y_start, x2 - x1, y2 - y1)

                                    if is_valid_target(bbox, confidence) and confidence > best_confidence:
                                        best_bbox = bbox
                                        best_confidence = confidence

        return best_bbox, best_confidence

    except Exception as e:
        if g_debug:
            print(f"Tiled detection error: {e}")
        return None, 0.0


def calculate_iou(box1, box2):
    """Calculate Intersection over Union (IoU) between two bounding boxes"""
    x1, y1, w1, h1 = box1
    x2, y2, w2, h2 = box2

    xi1 = max(x1, x2)
    yi1 = max(y1, y2)
    xi2 = min(x1 + w1, x2 + w2)
    yi2 = min(y1 + h1, y2 + h2)

    inter_area = max(0, xi2 - xi1) * max(0, yi2 - yi1)

    box1_area = w1 * h1
    box2_area = w2 * h2
    union_area = box1_area + box2_area - inter_area

    return inter_area / union_area if union_area > 0 else 0


def control_robot_immediate(center_x, center_y, depth_meters, frame_width, frame_height, controller):
    """Immediate robot control with priority on horizontal alignment"""
    current_time = time.time()

    if not controller.should_control(current_time):
        return

    frame_center_x = frame_width // 2
    x_offset = center_x - frame_center_x
    distance_error = depth_meters - TARGET_DISTANCE

    if g_debug:
        print(f"Ball: ({center_x}, {center_y}), depth: {depth_meters:.2f}m, offset: {x_offset}")

    # Priority 1: Horizontal alignment (most important for tracking)
    if abs(x_offset) > CENTER_TOLERANCE:
        speed = controller.calculate_speed(x_offset, frame_width // 4)
        action = 4 if x_offset > 0 else 3
        g_bot.set_car_run(action, speed, adjust=False)
        controller.horizontal_aligned = False
        if g_debug:
            direction = "Right" if action == 4 else "Left"
            print(f"Immediate {direction} turn, speed: {speed}")

    # Priority 2: Distance adjustment (only when horizontally aligned)
    elif abs(distance_error) > DISTANCE_TOLERANCE:
        controller.horizontal_aligned = True
        if distance_error > 0:
            g_bot.set_car_run(1, SPEED_NORMAL, adjust=False)
            if g_debug:
                print(f"Forward: {depth_meters:.2f}m -> {TARGET_DISTANCE:.2f}m")
        else:
            g_bot.set_car_run(2, SPEED_SLOW, adjust=False)
            if g_debug:
                print(f"Backward: {depth_meters:.2f}m -> {TARGET_DISTANCE:.2f}m")

    # Priority 3: Target reached
    else:
        controller.horizontal_aligned = True
        controller.distance_aligned = True
        g_bot.set_car_run(0, 0, adjust=False)
        if g_debug:
            print(f"Target reached! Distance: {depth_meters:.2f}m")

    controller.last_control_time = current_time


def draw_tracking_info(frame, bbox, center_x, center_y, status="DETECTING"):
    """Draw tracking information on frame"""
    display_frame = frame.copy()

    # Draw bounding box if available
    if bbox is not None:
        x, y, w, h = bbox
        cv2.rectangle(display_frame, (x, y), (x + w, y + h), (0, 255, 0), 2)

        # Draw center point
        cv2.circle(display_frame, (center_x, center_y), 5, (0, 255, 0), -1)

    # Draw center line
    center_line = display_frame.shape[1] // 2
    cv2.line(display_frame, (center_line, 0), (center_line, display_frame.shape[0]), (0, 0, 255), 1)

    # Draw tolerance lines
    cv2.line(display_frame, (center_line - CENTER_TOLERANCE, 0),
             (center_line - CENTER_TOLERANCE, display_frame.shape[0]), (255, 0, 0), 1)
    cv2.line(display_frame, (center_line + CENTER_TOLERANCE, 0),
             (center_line + CENTER_TOLERANCE, display_frame.shape[0]), (255, 0, 0), 1)

    # Show status
    cv2.putText(display_frame, status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

    # Show instructions
    cv2.putText(display_frame, "Press 'q' to quit", (10, display_frame.shape[0] - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    return display_frame


def main():
    global g_bot, g_running

    g_bot = Rosmaster(debug=g_debug)
    g_bot.create_receive_threading()

    controller = FastController()

    model_path = "./best.pt"
    if not os.path.exists(model_path):
        print(f"Error: Model file '{model_path}' not found!")
        return

    # 方法1：在加载时指定设备
    model = YOLO(model_path)
    model.to('cuda')  # 移动到GPU
    # 查看模型当前使用的设备
    print(f"模型设备: {model.device}")

    # 查看模型是否在GPU上
    print(f"使用GPU: {next(model.model.parameters()).is_cuda}")
    camera = Rosmaster_Camera(video_id=0x50, width=1280, height=480, debug=g_debug)
    if not camera.isOpened():
        print("Error: Camera initialization failed!")
        return

    # Simple tracking variables
    tracker = None
    tracker_initialized = False
    frame_count = 0
    depth_scale = 0.001

    print("Starting tennis ball tracking (No Search Mode)...")
    print("- Robot will only move when tennis ball is detected")
    print("- Video display is always active")
    print("- Press 'q' to quit")

    try:
        while g_running and camera.isOpened():
            success, frame = camera.get_frame()
            if not success:
                print("Failed to get frame, trying to reconnect...")
                camera.reconnect()
                continue

            frame_count += 1
            tennis_detected = False
            current_bbox = None
            center_x, center_y = 0, 0
            status = "STANDBY"

            # Simple tracking with periodic YOLO validation
            if tracker_initialized and tracker is not None:
                success, bbox = tracker.update(frame)
                if success:
                    current_bbox = tuple(map(int, bbox))
                    status = "TRACKING"

                    # Validate tracking periodically
                    if frame_count % (YOLO_DETECTION_INTERVAL * 2) == 0:
                        yolo_bbox, confidence = detect_tennis_fast(model, frame)
                        if yolo_bbox is None:
                            # Lost target, reset tracker
                            tracker_initialized = False
                            if g_debug:
                                print("YOLO validation failed, no ball detected")
                            status = "LOST"
                        else:
                            # Check if tracked bbox matches YOLO bbox (to ensure tracking the correct target)
                            iou = calculate_iou(current_bbox, yolo_bbox)
                            if iou < 0.5:  # IoU threshold for match
                                # Re-initialize tracker on YOLO bbox
                                tracker.init(frame, yolo_bbox)
                                current_bbox = yolo_bbox
                                if g_debug:
                                    print(f"Tracker corrected to YOLO detection (IoU: {iou:.2f})")
                            else:
                                if g_debug:
                                    print(f"Tracker validated (IoU: {iou:.2f})")
                else:
                    tracker_initialized = False
                    if g_debug:
                        print("Tracking lost")
                    status = "LOST"

            # YOLO detection when not tracking
            if not tracker_initialized:
                yolo_bbox, confidence = detect_tennis_fast(model, frame)
                if yolo_bbox is None:
                    # When fast detection fails, try tiled detection for small targets
                    yolo_bbox, confidence = detect_tennis_tiled(model, frame)
                    if yolo_bbox is not None and g_debug:
                        print(f"Small target detected via tiled mode (confidence: {confidence:.2f})")

                if yolo_bbox is not None:
                    current_bbox = yolo_bbox
                    # Initialize tracker
                    tracker = cv2.TrackerCSRT_create()
                    tracker.init(frame, current_bbox)
                    tracker_initialized = True
                    controller.reset()
                    status = "DETECTED"

                    if g_debug:
                        print(f"Tennis ball detected! (confidence: {confidence:.2f})")

            # Process detected target
            if current_bbox is not None:
                x, y, w, h = current_bbox
                center_x = x + w // 2
                center_y = y + h // 2

                # Boundary check
                center_x = max(0, min(center_x, frame.shape[1] - 1))
                center_y = max(0, min(center_y, frame.shape[0] - 1))

                # Get depth information
                try:
                    depth_value = frame[center_y, center_x, 0] if len(frame.shape) == 3 else frame[center_y, center_x]
                    if 0 < depth_value <= 10000:
                        depth_meters = depth_value * depth_scale
                        tennis_detected = True
                        status = "CONTROLLING"

                        # Control robot
                        control_robot_immediate(center_x, center_y, depth_meters,
                                                frame.shape[1], frame.shape[0], controller)

                        if controller.horizontal_aligned and controller.distance_aligned:
                            status = "ALIGNED"
                except Exception as e:
                    if g_debug:
                        print(f"Depth reading error: {e}")

            # Stop robot when no tennis ball is detected
            if not tennis_detected:
                g_bot.set_car_run(0, 0, adjust=False)
                if tracker_initialized:
                    status = "SEARCHING"
                else:
                    status = "STANDBY"

            # Always show video with tracking information
            display_frame = draw_tracking_info(frame, current_bbox, center_x, center_y, status)
            cv2.imshow("Tennis Ball Tracking", display_frame)

            # Check for quit command
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("Quit command received")
                break

    except KeyboardInterrupt:
        print("User interrupt")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Clean up
        g_bot.set_car_run(0, 0, adjust=False)
        cv2.destroyAllWindows()
        camera.clear()
        print("Program ended")


if __name__ == '__main__':
    main()

