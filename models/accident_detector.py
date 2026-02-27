"""
Accident Detection System using YOLOv8 and custom accident classification
"""

import cv2
import numpy as np
import os
from datetime import datetime
from collections import deque
import threading
import time

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    print("Warning: YOLO not available. Using mock detection.")
    YOLO_AVAILABLE = False

# Vehicle classes in COCO dataset
VEHICLE_CLASSES = {
    2: 'car',
    3: 'motorcycle',
    5: 'bus',
    7: 'truck'
}

class AccidentDetector:
    """
    Accident detection using YOLO for vehicle detection and 
    custom logic for accident classification
    """
    
    def __init__(self, model_path=None, confidence_threshold=0.85):
        """
        Initialize accident detector
        
        Args:
            model_path: Path to YOLO model (optional)
            confidence_threshold: Minimum confidence for accident detection
        """
        self.confidence_threshold = confidence_threshold
        self.model = None
        self.vehicle_tracker = {}
        self.frame_count = 0
        self.accident_history = deque(maxlen=30)
        
        # Accident detection parameters
        self.collision_threshold = 0.3  # IoU threshold for collision
        self.speed_threshold = 50  # Pixel movement threshold for sudden stop
        self.orientation_threshold = 45  # Degrees for flip detection
        
        # Load YOLO model
        if YOLO_AVAILABLE:
            self._load_model(model_path)
        else:
            print("YOLO not available - using mock detection mode")
    
    def _load_model(self, model_path=None):
        """Load YOLO model"""
        try:
            if model_path and os.path.exists(model_path):
                self.model = YOLO(model_path)
            else:
                # Load default YOLOv8n model
                self.model = YOLO('yolov8n.pt')
            print(f"YOLO model loaded successfully")
        except Exception as e:
            print(f"Error loading YOLO model: {e}")
            self.model = None
    
    def detect_vehicles(self, frame):
        """
        Detect vehicles in frame using YOLO
        
        Args:
            frame: OpenCV image (numpy array)
            
        Returns:
            List of detected vehicles with bounding boxes
        """
        if not YOLO_AVAILABLE or self.model is None:
            return self._mock_vehicle_detection(frame)
        
        results = self.model(frame, verbose=False)
        vehicles = []
        
        for result in results:
            boxes = result.boxes
            for box in boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                
                # Filter for vehicle classes only
                if cls in VEHICLE_CLASSES and conf > 0.5:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    vehicles.append({
                        'class': VEHICLE_CLASSES[cls],
                        'class_id': cls,
                        'confidence': conf,
                        'bbox': (x1, y1, x2, y2),
                        'center': ((x1 + x2) // 2, (y1 + y2) // 2),
                        'area': (x2 - x1) * (y2 - y1)
                    })
        
        return vehicles
    
    def _mock_vehicle_detection(self, frame):
        """Mock vehicle detection for testing without YOLO"""
        # Return empty list or simulate random detections
        return []
    
    def analyze_motion(self, vehicles, frame_id):
        """
        Analyze vehicle motion for accident indicators
        
        Args:
            vehicles: List of detected vehicles
            frame_id: Current frame number
            
        Returns:
            Dict with motion analysis results
        """
        motion_data = {
            'sudden_stops': [],
            'collisions': [],
            'flips': [],
            'abnormal_movement': []
        }
        
        # Track vehicles across frames
        for vehicle in vehicles:
            vehicle_id = self._get_vehicle_id(vehicle)
            
            if vehicle_id in self.vehicle_tracker:
                prev_data = self.vehicle_tracker[vehicle_id]
                
                # Calculate speed (pixel displacement)
                dx = vehicle['center'][0] - prev_data['center'][0]
                dy = vehicle['center'][1] - prev_data['center'][1]
                speed = np.sqrt(dx**2 + dy**2)
                
                # Detect sudden stop
                if prev_data['speed'] > self.speed_threshold and speed < 5:
                    motion_data['sudden_stops'].append(vehicle)
                
                # Detect abnormal movement (sudden direction change)
                if prev_data['speed'] > 10:
                    direction_change = abs(np.arctan2(dy, dx) - prev_data['direction'])
                    if direction_change > np.pi / 4:  # 45 degrees
                        motion_data['abnormal_movement'].append(vehicle)
                
                vehicle['speed'] = speed
                vehicle['direction'] = np.arctan2(dy, dx)
            else:
                vehicle['speed'] = 0
                vehicle['direction'] = 0
            
            # Update tracker
            self.vehicle_tracker[vehicle_id] = vehicle
        
        # Detect collisions (overlapping bounding boxes)
        for i, v1 in enumerate(vehicles):
            for v2 in vehicles[i+1:]:
                iou = self._calculate_iou(v1['bbox'], v2['bbox'])
                if iou > self.collision_threshold:
                    motion_data['collisions'].append((v1, v2, iou))
        
        return motion_data
    
    def _get_vehicle_id(self, vehicle):
        """Generate unique ID for vehicle tracking"""
        # Simple ID based on position (can be improved with proper tracking)
        cx, cy = vehicle['center']
        return f"{vehicle['class']}_{cx // 50}_{cy // 50}"
    
    def _calculate_iou(self, box1, box2):
        """Calculate Intersection over Union (IoU) of two bounding boxes"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        # Calculate intersection
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i <= x1_i or y2_i <= y1_i:
            return 0.0
        
        intersection = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Calculate union
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0
    
    def detect_accident(self, frame):
        """
        Main accident detection function
        
        Args:
            frame: OpenCV image
            
        Returns:
            Dict with detection results
        """
        self.frame_count += 1
        
        # Detect vehicles
        vehicles = self.detect_vehicles(frame)
        
        # Analyze motion
        motion_data = self.analyze_motion(vehicles, self.frame_count)
        
        # Calculate accident probability
        accident_score = self._calculate_accident_score(vehicles, motion_data)
        
        # Determine severity
        severity = self._classify_severity(accident_score, motion_data)
        
        # Create result
        result = {
            'accident_detected': accident_score >= self.confidence_threshold,
            'confidence': accident_score,
            'severity': severity,
            'vehicle_count': len(vehicles),
            'motion_data': motion_data,
            'vehicles': vehicles,
            'timestamp': datetime.now().isoformat()
        }
        
        # Update history
        self.accident_history.append(result)
        
        return result
    
    def _calculate_accident_score(self, vehicles, motion_data):
        """
        Calculate accident probability score (0-1)
        
        Factors:
        - Number of collisions
        - Sudden stops
        - Abnormal movements
        - Vehicle density
        """
        score = 0.0
        
        # Collision factor (highest weight)
        if motion_data['collisions']:
            score += min(len(motion_data['collisions']) * 0.4, 0.6)
        
        # Sudden stop factor
        if motion_data['sudden_stops']:
            score += min(len(motion_data['sudden_stops']) * 0.2, 0.3)
        
        # Abnormal movement factor
        if motion_data['abnormal_movement']:
            score += min(len(motion_data['abnormal_movement']) * 0.1, 0.2)
        
        # Vehicle density factor (more vehicles = higher risk)
        if len(vehicles) > 5:
            score += 0.1
        
        return min(score, 1.0)
    
    def _classify_severity(self, accident_score, motion_data):
        """
        Classify accident severity
        
        Returns: 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
        """
        collision_count = len(motion_data['collisions'])
        stop_count = len(motion_data['sudden_stops'])
        
        if accident_score >= 0.95 and collision_count >= 2:
            return 'CRITICAL'
        elif accident_score >= 0.85 or collision_count >= 1:
            return 'HIGH'
        elif accident_score >= 0.70 or stop_count >= 2:
            return 'MEDIUM'
        else:
            return 'LOW'
    
    def confirm_accident(self, confirmation_frames=5):
        """
        Confirm accident by checking consecutive frames
        
        Args:
            confirmation_frames: Number of frames to confirm
            
        Returns:
            Bool indicating if accident is confirmed
        """
        if len(self.accident_history) < confirmation_frames:
            return False
        
        # Check last N frames
        recent_frames = list(self.accident_history)[-confirmation_frames:]
        
        # Count frames with accident detection
        accident_frames = sum(1 for frame in recent_frames if frame['accident_detected'])
        
        # Confirm if majority of frames show accident
        return accident_frames >= (confirmation_frames * 0.6)
    
    def draw_detections(self, frame, detection_result):
        """
        Draw detection results on frame
        
        Args:
            frame: OpenCV image
            detection_result: Detection result dict
            
        Returns:
            Annotated frame
        """
        annotated = frame.copy()
        
        # Draw vehicles
        for vehicle in detection_result['vehicles']:
            x1, y1, x2, y2 = vehicle['bbox']
            color = (0, 255, 0)  # Green for normal
            
            # Change color if involved in accident
            for collision in detection_result['motion_data']['collisions']:
                if vehicle in collision[:2]:
                    color = (0, 0, 255)  # Red for collision
                    break
            
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            label = f"{vehicle['class']} {vehicle['confidence']:.2f}"
            cv2.putText(annotated, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # Draw accident alert
        if detection_result['accident_detected']:
            alert_text = f"ACCIDENT DETECTED - {detection_result['severity']}"
            confidence_text = f"Confidence: {detection_result['confidence']:.2%}"
            
            # Background rectangle
            cv2.rectangle(annotated, (10, 10), (400, 80), (0, 0, 255), -1)
            cv2.putText(annotated, alert_text, (20, 40),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            cv2.putText(annotated, confidence_text, (20, 70),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        return annotated
    
    def reset(self):
        """Reset detector state"""
        self.vehicle_tracker = {}
        self.frame_count = 0
        self.accident_history.clear()


class VideoProcessor:
    """
    Process video stream for accident detection
    """
    
    def __init__(self, detector, callback=None):
        """
        Initialize video processor
        
        Args:
            detector: AccidentDetector instance
            callback: Function to call when accident is confirmed
        """
        self.detector = detector
        self.callback = callback
        self.is_running = False
        self.thread = None
        self.current_frame = None
    
    def start(self, source=0, confirmation_delay=3):
        """
        Start processing video stream
        
        Args:
            source: Video source (0 for webcam, or path/URL)
            confirmation_delay: Seconds to wait for confirmation
        """
        self.is_running = True
        self.thread = threading.Thread(
            target=self._process_stream,
            args=(source, confirmation_delay)
        )
        self.thread.start()
    
    def _process_stream(self, source, confirmation_delay):
        """Process video stream in background thread"""
        cap = cv2.VideoCapture(source)
        
        accident_start_time = None
        
        while self.is_running:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Detect accident
            result = self.detector.detect_accident(frame)
            self.current_frame = self.detector.draw_detections(frame, result)
            
            # Check for confirmed accident
            if result['accident_detected']:
                if accident_start_time is None:
                    accident_start_time = time.time()
                elif time.time() - accident_start_time >= confirmation_delay:
                    if self.detector.confirm_accident():
                        if self.callback:
                            self.callback(result, self.current_frame)
                        accident_start_time = None
            else:
                accident_start_time = None
        
        cap.release()
    
    def stop(self):
        """Stop video processing"""
        self.is_running = False
        if self.thread:
            self.thread.join()
    
    def get_current_frame(self):
        """Get current processed frame"""
        return self.current_frame


# Test function
def test_detector():
    """Test accident detector with webcam"""
    detector = AccidentDetector()
    
    cap = cv2.VideoCapture(0)
    print("Starting accident detection test...")
    print("Press 'q' to quit")
    
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        # Detect accident
        result = detector.detect_accident(frame)
        
        # Draw results
        annotated = detector.draw_detections(frame, result)
        
        # Display
        cv2.imshow('Accident Detection', annotated)
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()


if __name__ == '__main__':
    test_detector()
