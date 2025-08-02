#!/usr/bin/env python3
import cv2
import numpy as np
from picamera2 import Picamera2
import libcamera
from threading import Thread
import time

class AICamera:
    def __init__(self, resolution=(1920, 1080), fps=30):
        self.resolution = resolution
        self.fps = fps
        self.picam2 = None
        self.frame = None
        self.running = False
        
    def initialize(self):
        """Initialize the AI camera with optimal settings for vehicle detection"""
        try:
            self.picam2 = Picamera2()
            
            # Configure camera for high-speed capture
            config = self.picam2.create_video_configuration(
                main={"size": self.resolution, "format": "RGB888"},
                controls={
                    "FrameRate": self.fps,
                    "ExposureTime": 10000,  # Fast shutter for moving vehicles
                    "AnalogueGain": 1.0,
                    "AwbEnable": True,
                    "AeEnable": True
                }
            )
            
            self.picam2.configure(config)
            self.picam2.start()
            
            # Wait for camera to stabilize
            time.sleep(2)
            
            print(f"AI Camera initialized: {self.resolution} @ {self.fps}fps")
            return True
            
        except Exception as e:
            print(f"Failed to initialize AI camera: {e}")
            return False
    
    def start_capture(self):
        """Start continuous frame capture in a separate thread"""
        self.running = True
        self.capture_thread = Thread(target=self._capture_loop)
        self.capture_thread.daemon = True
        self.capture_thread.start()
    
    def _capture_loop(self):
        """Continuous capture loop"""
        while self.running:
            try:
                self.frame = self.picam2.capture_array()
            except Exception as e:
                print(f"Capture error: {e}")
                time.sleep(0.1)
    
    def get_frame(self):
        """Get the latest frame"""
        return self.frame.copy() if self.frame is not None else None
    
    def detect_vehicles_ai(self, frame):
        """
        Use the AI camera's onboard processing for vehicle detection
        This is a placeholder for the specific AI camera API
        """
        # For Raspberry Pi AI Camera, you would typically use:
        # - RPi AI Camera's built-in inference engine
        # - TensorFlow Lite models optimized for the AI chip
        # - Hardware-accelerated YOLO or MobileNet models
        
        # Example using TensorFlow Lite (if available on your AI camera)
        vehicles = self._run_ai_inference(frame)
        return vehicles
    
    def _run_ai_inference(self, frame):
        """Run inference using the AI camera's neural processing unit"""
        # This would interface with your specific AI camera's SDK
        # For now, using OpenCV DNN as fallback
        
        # Load a lightweight model optimized for the AI chip
        net = cv2.dnn.readNetFromDarknet('yolov4-tiny.cfg', 'yolov4-tiny.weights')
        
        # Create blob from frame
        blob = cv2.dnn.blobFromImage(frame, 1/255.0, (416, 416), swapRB=True, crop=False)
        net.setInput(blob)
        
        # Run inference
        layer_names = net.getLayerNames()
        output_layers = [layer_names[i[0] - 1] for i in net.getUnconnectedOutLayers()]
        outputs = net.forward(output_layers)
        
        # Process outputs
        boxes = []
        confidences = []
        class_ids = []
        
        h, w = frame.shape[:2]
        
        for output in outputs:
            for detection in output:
                scores = detection[5:]
                class_id = np.argmax(scores)
                confidence = scores[class_id]
                
                # Filter for vehicles (car, motorcycle, bus, truck)
                if confidence > 0.5 and class_id in [2, 3, 5, 7]:
                    center_x = int(detection[0] * w)
                    center_y = int(detection[1] * h)
                    width = int(detection[2] * w)
                    height = int(detection[3] * h)
                    
                    x = int(center_x - width/2)
                    y = int(center_y - height/2)
                    
                    boxes.append([x, y, width, height])
                    confidences.append(float(confidence))
                    class_ids.append(class_id)
        
        # Apply Non-Maximum Suppression
        indices = cv2.dnn.NMSNonMaxSuppression(boxes, confidences, 0.5, 0.4)
        
        vehicles = []
        if len(indices) > 0:
            for i in indices.flatten():
                x, y, w, h = boxes[i]
                vehicles.append({
                    'id': i,
                    'bbox': (x, y, w, h),
                    'confidence': confidences[i],
                    'class_id': class_ids[i],
                    'center': (x + w//2, y + h//2)
                })
        
        return vehicles
    
    def extract_license_plate_ai(self, frame, vehicle_bbox):
        """Use AI camera's OCR capabilities for license plate reading"""
        x, y, w, h = vehicle_bbox
        
        # Extract vehicle region
        vehicle_roi = frame[max(0, y):min(frame.shape[0], y+h), 
                           max(0, x):min(frame.shape[1], x+w)]
        
        if vehicle_roi.size == 0:
            return None
        
        # Use AI camera's built-in text detection
        # This is where you'd interface with your AI camera's OCR SDK
        license_text = self._ai_ocr(vehicle_roi)
        
        return license_text
    
    def _ai_ocr(self, roi):
        """Run OCR using the AI camera's text recognition"""
        # Placeholder for AI camera's OCR API
        # For now, using traditional CV + Tesseract
        
        # Preprocess for license plate detection
        gray = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
        
        # Enhance contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        gray = clahe.apply(gray)
        
        # Find potential license plate regions
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        contours, _ = cv2.findContours(edges, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter contours by aspect ratio and size
        plate_contours = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            aspect_ratio = w / h
            area = cv2.contourArea(contour)
            
            # License plate aspect ratio is typically 2:1 to 4:1
            if 1.5 < aspect_ratio < 5.0 and area > 500:
                plate_contours.append((x, y, w, h))
        
        # Try OCR on each potential plate region
        for x, y, w, h in plate_contours:
            plate_roi = gray[y:y+h, x:x+w]
            
            # Further preprocessing
            plate_roi = cv2.bilateralFilter(plate_roi, 11, 17, 17)
            
            # Try to read text
            try:
                import pytesseract
                config = '--psm 8 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                text = pytesseract.image_to_string(plate_roi, config=config)
                text = ''.join(text.split()).upper()
                
                # Validate license plate format
                if len(text) >= 5 and len(text) <= 8:
                    return text
            except:
                pass
        
        return None
    
    def stop(self):
        """Stop the camera capture"""
        self.running = False
        if hasattr(self, 'capture_thread'):
            self.capture_thread.join()
        
        if self.picam2:
            self.picam2.stop()
            print("AI Camera stopped")
    
    def __del__(self):
        self.stop()