#!/usr/bin/env python3
import cv2
import numpy as np
import time
from collections import defaultdict, deque
import math

class VehicleTracker:
    def __init__(self, max_disappeared=30, max_distance=100):
        self.next_id = 0
        self.objects = {}
        self.disappeared = {}
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance
        
    def register(self, centroid):
        """Register a new object with the next available ID"""
        self.objects[self.next_id] = centroid
        self.disappeared[self.next_id] = 0
        self.next_id += 1
        
    def deregister(self, object_id):
        """Remove an object from tracking"""
        del self.objects[object_id]
        del self.disappeared[object_id]
        
    def update(self, rects):
        """Update the tracker with new detections"""
        if len(rects) == 0:
            # Mark all existing objects as disappeared
            for object_id in list(self.disappeared.keys()):
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self.deregister(object_id)
            return self.objects
        
        # Initialize centroids array
        input_centroids = np.zeros((len(rects), 2), dtype="int")
        
        for (i, (start_x, start_y, end_x, end_y)) in enumerate(rects):
            cx = int((start_x + end_x) / 2.0)
            cy = int((start_y + end_y) / 2.0)
            input_centroids[i] = (cx, cy)
            
        if len(self.objects) == 0:
            # Register all new centroids
            for i in range(len(input_centroids)):
                self.register(input_centroids[i])
        else:
            # Match existing objects to new centroids
            object_centroids = list(self.objects.values())
            object_ids = list(self.objects.keys())
            
            # Compute distance matrix
            D = np.linalg.norm(np.array(object_centroids)[:, np.newaxis] - input_centroids, axis=2)
            
            # Find minimum values and sort by distance
            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]
            
            used_row_indices = set()
            used_col_indices = set()
            
            for (row, col) in zip(rows, cols):
                if row in used_row_indices or col in used_col_indices:
                    continue
                    
                if D[row, col] > self.max_distance:
                    continue
                    
                # Update object position and reset disappeared counter
                object_id = object_ids[row]
                self.objects[object_id] = input_centroids[col]
                self.disappeared[object_id] = 0
                
                used_row_indices.add(row)
                used_col_indices.add(col)
                
            # Handle unmatched detections and objects
            unused_row_indices = set(range(0, D.shape[0])).difference(used_row_indices)
            unused_col_indices = set(range(0, D.shape[1])).difference(used_col_indices)
            
            if D.shape[0] >= D.shape[1]:
                # More existing objects than detections
                for row in unused_row_indices:
                    object_id = object_ids[row]
                    self.disappeared[object_id] += 1
                    
                    if self.disappeared[object_id] > self.max_disappeared:
                        self.deregister(object_id)
            else:
                # More detections than existing objects
                for col in unused_col_indices:
                    self.register(input_centroids[col])
                    
        return self.objects

class SpeedCalculator:
    def __init__(self, pixels_per_meter=20, fps=30):
        self.pixels_per_meter = pixels_per_meter
        self.fps = fps
        self.vehicle_positions = defaultdict(lambda: deque(maxlen=10))
        self.vehicle_speeds = {}
        
    def calibrate_distance(self, known_distance_meters, pixel_distance):
        """Calibrate the pixels per meter ratio"""
        self.pixels_per_meter = pixel_distance / known_distance_meters
        print(f"Calibrated: {self.pixels_per_meter:.2f} pixels per meter")
        
    def update_position(self, vehicle_id, position, timestamp):
        """Update vehicle position and calculate speed"""
        self.vehicle_positions[vehicle_id].append((position, timestamp))
        
        positions = self.vehicle_positions[vehicle_id]
        if len(positions) >= 2:
            speed = self._calculate_speed(positions)
            self.vehicle_speeds[vehicle_id] = speed
            return speed
        return None
        
    def _calculate_speed(self, positions):
        """Calculate speed using multiple position points for accuracy"""
        if len(positions) < 2:
            return None
            
        # Use multiple points for better accuracy
        total_distance = 0
        total_time = 0
        
        for i in range(1, len(positions)):
            pos1, time1 = positions[i-1]
            pos2, time2 = positions[i]
            
            # Calculate pixel distance
            pixel_dist = math.sqrt((pos2[0] - pos1[0])**2 + (pos2[1] - pos1[1])**2)
            time_diff = time2 - time1
            
            if time_diff > 0:
                total_distance += pixel_dist / self.pixels_per_meter  # Convert to meters
                total_time += time_diff
                
        if total_time > 0:
            # Speed in meters per second, convert to mph
            speed_mps = total_distance / total_time
            speed_mph = speed_mps * 2.237  # Convert m/s to mph
            return speed_mph
            
        return None
    
    def get_speed(self, vehicle_id):
        """Get the current speed of a vehicle"""
        return self.vehicle_speeds.get(vehicle_id, None)
    
    def cleanup_old_vehicles(self, active_vehicle_ids):
        """Remove tracking data for vehicles no longer detected"""
        all_ids = list(self.vehicle_positions.keys())
        for vid in all_ids:
            if vid not in active_vehicle_ids:
                del self.vehicle_positions[vid]
                if vid in self.vehicle_speeds:
                    del self.vehicle_speeds[vid]

class AdvancedSpeedTracker:
    def __init__(self, config):
        self.config = config
        self.tracker = VehicleTracker()
        self.speed_calc = SpeedCalculator(
            pixels_per_meter=config.get('pixels_per_meter', 20),
            fps=config.get('fps', 30)
        )
        self.detection_zones = self._setup_detection_zones()
        
    def _setup_detection_zones(self):
        """Setup speed detection zones in the frame"""
        # Define multiple zones for more accurate speed measurement
        zones = {
            'entry': {'y_start': 0.3, 'y_end': 0.4},      # 30-40% of frame height
            'middle': {'y_start': 0.45, 'y_end': 0.55},   # 45-55% of frame height  
            'exit': {'y_start': 0.6, 'y_end': 0.7}        # 60-70% of frame height
        }
        return zones
        
    def process_frame(self, frame, vehicles):
        """Process a frame and return speed information"""
        frame_height, frame_width = frame.shape[:2]
        current_time = time.time()
        
        # Convert vehicle detections to rectangles for tracking
        rects = []
        for vehicle in vehicles:
            x, y, w, h = vehicle['bbox']
            rects.append((x, y, x + w, y + h))
            
        # Update tracker
        objects = self.tracker.update(rects)
        
        # Calculate speeds
        speed_data = {}
        for object_id, centroid in objects.items():
            # Check if vehicle is in a detection zone
            y_position = centroid[1] / frame_height
            
            in_zone = False
            for zone_name, zone in self.detection_zones.items():
                if zone['y_start'] <= y_position <= zone['y_end']:
                    in_zone = True
                    break
                    
            if in_zone:
                speed = self.speed_calc.update_position(object_id, centroid, current_time)
                if speed is not None:
                    speed_data[object_id] = {
                        'speed_mph': speed,
                        'position': centroid,
                        'zone': zone_name,
                        'exceeds_limit': speed > self.config['speed_limit_mph']
                    }
        
        # Cleanup old vehicle data
        self.speed_calc.cleanup_old_vehicles(set(objects.keys()))
        
        return speed_data, objects
    
    def draw_detection_zones(self, frame):
        """Draw detection zones on the frame for visualization"""
        frame_height, frame_width = frame.shape[:2]
        
        for zone_name, zone in self.detection_zones.items():
            y_start = int(zone['y_start'] * frame_height)
            y_end = int(zone['y_end'] * frame_height)
            
            # Draw zone lines
            cv2.line(frame, (0, y_start), (frame_width, y_start), (255, 255, 0), 2)
            cv2.line(frame, (0, y_end), (frame_width, y_end), (255, 255, 0), 2)
            
            # Add zone label
            cv2.putText(frame, zone_name.upper(), (10, y_start + 25), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
        
        return frame
    
    def calibrate_with_known_vehicle(self, frame, vehicle_length_meters=4.5):
        """
        Interactive calibration using a vehicle of known length
        Average car length is about 4.5 meters
        """
        print("Click on the front and rear of a vehicle to calibrate distance")
        
        points = []
        
        def mouse_callback(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                points.append((x, y))
                cv2.circle(frame, (x, y), 5, (0, 255, 0), -1)
                cv2.imshow('Calibration', frame)
                
                if len(points) == 2:
                    pixel_distance = math.sqrt(
                        (points[1][0] - points[0][0])**2 + 
                        (points[1][1] - points[0][1])**2
                    )
                    self.speed_calc.calibrate_distance(vehicle_length_meters, pixel_distance)
                    cv2.destroyWindow('Calibration')
        
        cv2.imshow('Calibration', frame)
        cv2.setMouseCallback('Calibration', mouse_callback)
        cv2.waitKey(0)