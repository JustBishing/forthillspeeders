# AI Speed Camera System for Raspberry Pi

A comprehensive speed detection and license plate recognition system using Raspberry Pi 5 with AI camera.

## Features

- **Vehicle Detection**: Uses AI camera's onboard chip for real-time vehicle detection
- **Speed Calculation**: Multi-point tracking for accurate speed measurement
- **License Plate Recognition**: AI-powered OCR for plate reading
- **Violation Recording**: Automatic video recording of speed violations
- **Configurable**: Customizable speed limits and detection zones
- **Data Storage**: JSON metadata and video files for each violation

## Hardware Requirements

- Raspberry Pi 5
- AI Camera with onboard processing chip
- MicroSD card (32GB+ recommended)
- Power supply for Raspberry Pi 5

## Installation

1. **Clone the repository:**
   ```bash
   git clone <your-repo-url>
   cd speedcam
   ```

2. **Run the setup script:**
   ```bash
   chmod +x setup.sh
   ./setup.sh
   ```

3. **Activate virtual environment:**
   ```bash
   source speedcam_env/bin/activate
   ```

## Configuration

Edit `config.json` to customize settings:

```json
{
    "speed_limit_mph": 25,
    "camera_height_feet": 10,
    "fps": 30,
    "video_duration_seconds": 10,
    "pixels_per_meter": 20
}
```

## Usage

### Basic Operation
```bash
python main.py
```

### Calibration (Required before first use)
```bash
python main.py --calibrate
```

### Headless Operation
```bash
python main.py --no-display
```

### View Violation Summary
```bash
python main.py --summary
```

## Calibration

Before using the system, you must calibrate the distance measurement:

1. Run calibration mode: `python main.py --calibrate`
2. Position a vehicle of known length in the camera view
3. Click on the front and rear of the vehicle
4. The system will calculate pixels per meter

## File Structure

```
speedcam/
├── main.py              # Main application
├── ai_camera.py         # AI camera interface
├── speed_tracker.py     # Vehicle tracking and speed calculation
├── video_recorder.py    # Violation recording system
├── config.json          # Configuration file
├── requirements.txt     # Python dependencies
├── setup.sh             # Installation script
├── violations/          # Output directory for violations
│   ├── violation_*.mp4  # Video files
│   └── violation_*.json # Metadata files
└── models/              # AI model files
```

## How It Works

1. **Detection**: AI camera detects vehicles in real-time
2. **Tracking**: System tracks vehicle movement across detection zones
3. **Speed Calculation**: Calculates speed using pixel distance and time
4. **Violation Detection**: Compares speed against configured limit
5. **License Plate Reading**: Uses AI OCR to read plates of violating vehicles
6. **Recording**: Saves video clip and metadata for violations

## Detection Zones

The system uses three detection zones:
- **Entry Zone**: 30-40% of frame height
- **Middle Zone**: 45-55% of frame height  
- **Exit Zone**: 60-70% of frame height

Vehicles are tracked as they move between zones for speed calculation.

## Auto-Start on Boot

To run the system automatically on startup:

```bash
sudo systemctl enable speedcam.service
sudo systemctl start speedcam.service
```

## Viewing Results

Violation data is stored in the `violations/` directory:
- Video files: `violation_YYYYMMDD_HHMMSS.mp4`
- Metadata: `violation_YYYYMMDD_HHMMSS.json`

## Troubleshooting

### Camera Issues
- Ensure camera interface is enabled: `sudo raspi-config`
- Check camera connection
- Verify AI camera drivers are installed

### Speed Accuracy
- Ensure proper calibration
- Check camera mounting angle
- Verify detection zones are appropriate for your setup

### Performance
- Lower resolution if needed
- Reduce FPS for better processing
- Ensure adequate power supply

## Legal Considerations

- Check local laws regarding speed cameras
- Ensure proper signage if required
- Consider privacy implications
- This system is for educational/personal use

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review configuration settings
3. Ensure proper calibration

## License

This project is for educational and personal use only.