#!/usr/bin/env python3
import cv2
import numpy as np
import time
import json
import os
from datetime import datetime
from collections import defaultdict
import threading
import queue
import argparse

from ai_camera import AICamera
from speed_tracker import AdvancedSpeedTracker
from video_recorder import ViolationRecorder

class SpeedCamera:
    def __init__(self, config_file='config.json'):
        self.config = self.load_config(config_file)
        self.ai_camera = AICamera(
            resolution=tuple(self.config['camera_resolution']),
            fps=self.config['fps']
        )
        self.speed_tracker = AdvancedSpeedTracker(self.config)
        self.violation_recorder = ViolationRecorder(self.config)
        self.running = False
        
    def load_config(self, config_file):
        default_config = {
            "speed_limit_mph": 25,
            "camera_height_feet": 10,
            "detection_zone_meters": 50,
            "fps": 30,
            "video_duration_seconds": 10,
            "output_dir": "violations",
            "license_plate_confidence": 0.7,
            "speed_confidence": 0.8
        }
        
        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                config = json.load(f)
                default_config.update(config)
        else:
            with open(config_file, 'w') as f:
                json.dump(default_config, f, indent=4)
                
        return default_config
    
    def initialize_camera(self):
        """Initialize the AI camera"""
        if not self.ai_camera.initialize():
            raise RuntimeError("Failed to initialize AI camera")
        self.ai_camera.start_capture()
            
    def detect_vehicles(self, frame):
        """Detect vehicles using AI camera"""
        return self.ai_camera.detect_vehicles_ai(frame)
    
    def process_violations(self, speed_data, frame, timestamp):
        """Process speed violations and record them"""
        violations = []
        
        for vehicle_id, data in speed_data.items():
            if data['exceeds_limit']:
                # Try to read license plate
                license_plate = self.ai_camera.extract_license_plate_ai(frame, data.get('bbox'))
                
                violation_data = {
                    'vehicle_id': vehicle_id,
                    'speed_mph': data['speed_mph'],
                    'speed_limit_mph': self.config['speed_limit_mph'],
                    'license_plate': license_plate,
                    'position': data['position'],
                    'timestamp': timestamp,
                    'zone': data.get('zone')
                }
                
                # Record violation video
                video_path = self.violation_recorder.record_violation(violation_data)
                violation_data['video_path'] = video_path
                
                violations.append(violation_data)
                
                print(f"VIOLATION: Vehicle {vehicle_id} - {data['speed_mph']:.1f} mph "
                      f"(Plate: {license_plate or 'Unknown'})")
        
        return violations
    
    def calibrate_system(self):
        """Interactive calibration for distance measurement"""
        print("Starting calibration...")
        frame = self.ai_camera.get_frame()
        if frame is not None:
            self.speed_tracker.calibrate_with_known_vehicle(frame)
        else:
            print("No frame available for calibration")
    
    def run(self, show_display=True):
        """Main application loop"""
        self.initialize_camera()
        self.running = True
        
        print(f"Speed camera started. Speed limit: {self.config['speed_limit_mph']} mph")
        print("Press 'q' to quit, 'c' to calibrate, 's' to show summary")
        
        try:
            while self.running:
                frame = self.ai_camera.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue
                    
                current_time = time.time()
                
                # Add frame to violation recorder buffer
                self.violation_recorder.add_frame(frame, current_time)
                
                # Detect vehicles
                vehicles = self.detect_vehicles(frame)
                
                # Track vehicles and calculate speeds
                speed_data, tracked_objects = self.speed_tracker.process_frame(frame, vehicles)
                
                # Process violations
                violations = self.process_violations(speed_data, frame, current_time)
                
                if show_display:
                    # Draw detection zones
                    display_frame = self.speed_tracker.draw_detection_zones(frame.copy())
                    
                    # Draw vehicle tracking
                    for vehicle_id, position in tracked_objects.items():
                        cv2.circle(display_frame, position, 5, (255, 0, 0), -1)
                        cv2.putText(display_frame, f"ID:{vehicle_id}", 
                                   (position[0] + 10, position[1]), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
                        
                        # Draw speed if available
                        if vehicle_id in speed_data:
                            speed = speed_data[vehicle_id]['speed_mph']
                            speed_text = f"{speed:.1f} mph"
                            color = (0, 0, 255) if speed > self.config['speed_limit_mph'] else (0, 255, 0)
                            cv2.putText(display_frame, speed_text, 
                                       (position[0] + 10, position[1] + 20), 
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                    
                    # Add status overlay
                    cv2.putText(display_frame, f"Speed Limit: {self.config['speed_limit_mph']} mph", 
                               (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    cv2.putText(display_frame, f"Vehicles: {len(tracked_objects)}", 
                               (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                    
                    cv2.imshow('Speed Camera', display_frame)
                    
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        break
                    elif key == ord('c'):
                        self.calibrate_system()
                    elif key == ord('s'):
                        self.show_violation_summary()
                        
        except KeyboardInterrupt:
            print("\nStopping speed camera...")
        finally:
            self.running = False
            self.ai_camera.stop()
            self.violation_recorder.wait_for_recordings()
            if show_display:
                cv2.destroyAllWindows()
    
    def show_violation_summary(self):
        """Display violation summary"""
        violations = self.violation_recorder.get_violation_summary()
        print(f"\n=== VIOLATION SUMMARY ({len(violations)} total) ===")
        for i, violation in enumerate(violations[:10]):  # Show last 10
            data = violation['violation_data']
            print(f"{i+1}. {violation['timestamp']}: {data['speed_mph']:.1f} mph "
                  f"(Plate: {data.get('license_plate', 'Unknown')})")
    
    def stop(self):
        """Stop the speed camera"""
        self.running = False

def main():
    parser = argparse.ArgumentParser(description='AI Speed Camera System')
    parser.add_argument('--config', default='config.json', help='Configuration file path')
    parser.add_argument('--calibrate', action='store_true', help='Run calibration mode')
    parser.add_argument('--no-display', action='store_true', help='Run without display (headless)')
    parser.add_argument('--summary', action='store_true', help='Show violation summary and exit')
    
    args = parser.parse_args()
    
    try:
        camera = SpeedCamera(args.config)
        
        if args.summary:
            camera.show_violation_summary()
            return
            
        if args.calibrate:
            camera.initialize_camera()
            camera.calibrate_system()
            camera.ai_camera.stop()
            return
            
        camera.run(show_display=not args.no_display)
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())