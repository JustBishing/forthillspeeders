#!/bin/bash

# Setup script for Raspberry Pi Speed Camera System
echo "Setting up Raspberry Pi Speed Camera System..."

# Update system
echo "Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install system dependencies
echo "Installing system dependencies..."
sudo apt install -y python3-pip python3-venv git cmake build-essential

# Install camera and AI dependencies
echo "Installing camera dependencies..."
sudo apt install -y python3-picamera2 python3-libcamera python3-kms++
sudo apt install -y python3-prctl libatlas-base-dev ffmpeg

# Install Tesseract for OCR
echo "Installing Tesseract OCR..."
sudo apt install -y tesseract-ocr tesseract-ocr-eng libtesseract-dev

# Create virtual environment
echo "Creating virtual environment..."
python3 -m venv speedcam_env
source speedcam_env/bin/activate

# Install Python dependencies
echo "Installing Python packages..."
pip install --upgrade pip
pip install -r requirements.txt

# Download YOLO weights (optional, for fallback detection)
echo "Downloading AI models..."
mkdir -p models
cd models

# Download YOLOv4-tiny for faster inference on Raspberry Pi
if [ ! -f "yolov4-tiny.weights" ]; then
    echo "Downloading YOLOv4-tiny weights..."
    wget https://github.com/AlexeyAB/darknet/releases/download/darknet_yolo_v3_optimal/yolov4-tiny.weights
fi

if [ ! -f "yolov4-tiny.cfg" ]; then
    echo "Downloading YOLOv4-tiny config..."
    wget https://raw.githubusercontent.com/AlexeyAB/darknet/master/cfg/yolov4-tiny.cfg
fi

cd ..

# Enable camera interface
echo "Enabling camera interface..."
sudo raspi-config nonint do_camera 0

# Create systemd service for auto-start
echo "Creating systemd service..."
sudo tee /etc/systemd/system/speedcam.service > /dev/null <<EOF
[Unit]
Description=AI Speed Camera System
After=multi-user.target

[Service]
Type=simple
Restart=always
User=pi
WorkingDirectory=/home/pi/speedcam
Environment=PATH=/home/pi/speedcam/speedcam_env/bin
ExecStart=/home/pi/speedcam/speedcam_env/bin/python main.py --no-display
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Set permissions
sudo chmod 644 /etc/systemd/system/speedcam.service
sudo systemctl daemon-reload

echo ""
echo "Setup complete!"
echo ""
echo "To start the speed camera:"
echo "  source speedcam_env/bin/activate"
echo "  python main.py"
echo ""
echo "To calibrate the system:"
echo "  python main.py --calibrate"
echo ""
echo "To enable auto-start on boot:"
echo "  sudo systemctl enable speedcam.service"
echo "  sudo systemctl start speedcam.service"
echo ""
echo "To view violations:"
echo "  python main.py --summary"
echo ""