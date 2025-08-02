#!/usr/bin/env python3
import cv2
import os
import threading
import time
from datetime import datetime
from collections import deque
import json

class ViolationRecorder:
    def __init__(self, config):
        self.config = config
        self.output_dir = config.get('output_dir', 'violations')
        self.video_duration = config.get('video_duration_seconds', 10)
        self.fps = config.get('fps', 30)
        self.buffer_size = self.fps * self.video_duration
        
        # Circular buffer to store frames before violation
        self.frame_buffer = deque(maxlen=self.buffer_size)
        self.recording_threads = []
        
        # Ensure output directory exists
        os.makedirs(self.output_dir, exist_ok=True)
        
    def add_frame(self, frame, timestamp):
        """Add frame to the circular buffer"""
        self.frame_buffer.append((frame.copy(), timestamp))
        
    def record_violation(self, violation_data, trigger_frame_index=-1):
        """
        Record a violation video
        trigger_frame_index: index in buffer where violation was detected (-1 for most recent)
        """
        if len(self.frame_buffer) == 0:
            return None
            
        # Create unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        video_filename = f"violation_{timestamp}.mp4"
        video_path = os.path.join(self.output_dir, video_filename)
        
        # Start recording in a separate thread
        recording_thread = threading.Thread(
            target=self._record_video_thread,
            args=(video_path, violation_data, trigger_frame_index)
        )
        recording_thread.daemon = True
        recording_thread.start()
        self.recording_threads.append(recording_thread)
        
        return video_path
        
    def _record_video_thread(self, video_path, violation_data, trigger_frame_index):
        """Record video in a separate thread"""
        try:
            # Get frames from buffer
            frames_to_record = list(self.frame_buffer)
            
            if not frames_to_record:
                return
                
            # Get video properties from first frame
            first_frame = frames_to_record[0][0]
            height, width = first_frame.shape[:2]
            
            # Setup video writer
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            out = cv2.VideoWriter(video_path, fourcc, self.fps, (width, height))
            
            # Add violation information overlay
            violation_frame_index = len(frames_to_record) + trigger_frame_index if trigger_frame_index < 0 else trigger_frame_index
            
            for i, (frame, timestamp) in enumerate(frames_to_record):
                # Add overlay information
                frame_with_overlay = self._add_overlay(
                    frame.copy(), 
                    violation_data, 
                    i == violation_frame_index,
                    timestamp
                )
                out.write(frame_with_overlay)
                
            out.release()
            
            # Save violation metadata
            self._save_violation_metadata(video_path, violation_data)
            
            print(f"Violation video saved: {video_path}")
            
        except Exception as e:
            print(f"Error recording violation video: {e}")
            
    def _add_overlay(self, frame, violation_data, is_violation_frame, timestamp):
        """Add violation information overlay to frame"""
        height, width = frame.shape[:2]
        
        # Add semi-transparent overlay box
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (400, 150), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        
        # Add violation text
        y_offset = 35
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        color = (0, 0, 255) if is_violation_frame else (255, 255, 255)
        thickness = 2
        
        # Speed information
        speed_text = f"Speed: {violation_data.get('speed_mph', 0):.1f} mph"
        cv2.putText(frame, speed_text, (20, y_offset), font, font_scale, color, thickness)
        
        # Speed limit
        limit_text = f"Limit: {violation_data.get('speed_limit_mph', 25)} mph"
        cv2.putText(frame, limit_text, (20, y_offset + 25), font, font_scale, (255, 255, 255), thickness)
        
        # License plate
        if violation_data.get('license_plate'):
            plate_text = f"Plate: {violation_data['license_plate']}"
            cv2.putText(frame, plate_text, (20, y_offset + 50), font, font_scale, (0, 255, 0), thickness)
            
        # Timestamp
        time_text = datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
        cv2.putText(frame, time_text, (20, y_offset + 75), font, 0.5, (255, 255, 255), 1)
        
        # Violation indicator
        if is_violation_frame:
            cv2.putText(frame, "VIOLATION DETECTED", (20, y_offset + 100), 
                       font, 0.7, (0, 0, 255), 2)
            # Add flashing border
            cv2.rectangle(frame, (0, 0), (width-1, height-1), (0, 0, 255), 5)
            
        return frame
        
    def _save_violation_metadata(self, video_path, violation_data):
        """Save violation metadata as JSON"""
        metadata_path = video_path.replace('.mp4', '.json')
        
        metadata = {
            'timestamp': datetime.now().isoformat(),
            'video_file': os.path.basename(video_path),
            'violation_data': violation_data,
            'video_duration_seconds': self.video_duration,
            'fps': self.fps
        }
        
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=4)
            
    def cleanup_old_recordings(self, days_to_keep=30):
        """Clean up old violation recordings"""
        cutoff_time = time.time() - (days_to_keep * 24 * 60 * 60)
        
        for filename in os.listdir(self.output_dir):
            filepath = os.path.join(self.output_dir, filename)
            if os.path.getmtime(filepath) < cutoff_time:
                try:
                    os.remove(filepath)
                    print(f"Removed old file: {filename}")
                except Exception as e:
                    print(f"Error removing {filename}: {e}")
                    
    def get_violation_summary(self):
        """Get summary of recorded violations"""
        violations = []
        
        for filename in os.listdir(self.output_dir):
            if filename.endswith('.json'):
                filepath = os.path.join(self.output_dir, filename)
                try:
                    with open(filepath, 'r') as f:
                        violation = json.load(f)
                        violations.append(violation)
                except Exception as e:
                    print(f"Error reading {filename}: {e}")
                    
        return sorted(violations, key=lambda x: x['timestamp'], reverse=True)
        
    def wait_for_recordings(self):
        """Wait for all recording threads to complete"""
        for thread in self.recording_threads:
            thread.join()
        self.recording_threads.clear()

class LiveStreamer:
    def __init__(self, config):
        self.config = config
        self.streaming = False
        self.stream_url = config.get('stream_url', None)
        
    def start_stream(self, frame_source):
        """Start live streaming (placeholder for future implementation)"""
        # Could implement RTMP streaming or web interface
        pass
        
    def stop_stream(self):
        """Stop live streaming"""
        self.streaming = False