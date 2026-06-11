# Hand Gesture Control System
### Raspberry Pi + MediaPipe → Serial → Arduino L298N Motor Driver

Real-time hand gesture recognition on a Raspberry Pi that drives a robotic vehicle
(or any hardware) through serial commands to an Arduino.

---

## Project Structure

```
gesture_controller/
├── main.py               # Entry point – camera loop, overlay, orchestration
├── gesture_detector.py   # MediaPipe Hands wrapper + rule-based classifier
├── serial_controller.py  # Serial I/O with auto-reconnect
├── config.py             # All tuneable parameters in one place
├── requirements.txt      # Python dependencies
├── README.md             # This file
└── arduino/
    └── gesture_controller.ino   # Arduino sketch (L298N + LEDs)
```

---

## Gesture → Command Map

| Hand Gesture  | Recognised As | Serial Command | Robot Action |
|---------------|---------------|----------------|--------------|
| Open palm     | `OPEN_PALM`   | `S`            | **Stop**     |
| Thumb up      | `THUMB_UP`    | `F`            | **Forward**  |
| Closed fist   | `FIST`        | `B`            | **Reverse**  |
| Index → left  | `POINT_LEFT`  | `L`            | **Left**     |
| Index → right | `POINT_RIGHT` | `R`            | **Right**    |

Commands are sent only when the gesture **changes**, preventing serial flooding.

---

## Wiring

### Raspberry Pi → Arduino (USB Serial)
Connect the Arduino to any Pi USB port. The port will appear as `/dev/ttyUSB0`
or `/dev/ttyACM0`. Update `SERIAL_PORT` in `config.py` accordingly.

### L298N Motor Driver

```
Arduino  │  L298N
─────────┼──────────────────────────────────────
pin 5    │  IN1   (Left motor direction A)
pin 6    │  IN2   (Left motor direction B)
pin 7    │  IN3   (Right motor direction A)
pin 8    │  IN4   (Right motor direction B)
pin 9    │  ENA   (Left  motor PWM — remove jumper)
pin 10   │  ENB   (Right motor PWM — remove jumper)
GND      │  GND   (shared ground with battery)
         │  12V → 7–12 V battery positive
         │  5V  → Arduino 5V (only if ENA/ENB jumper present)
```

### Status LEDs (optional, useful for bench testing without motors)

```
Arduino pin 2  → 220 Ω → LED (green)  → GND   FORWARD
Arduino pin 3  → 220 Ω → LED (blue)   → GND   REVERSE
Arduino pin 4  → 220 Ω → LED (yellow) → GND   LEFT
Arduino pin 11 → 220 Ω → LED (yellow) → GND   RIGHT
Arduino pin 12 → 220 Ω → LED (red)    → GND   STOP
```

### ASCII Wiring Overview

```
 ┌──────────────┐   USB   ┌───────────────┐   Motor wires   ┌──────────┐
 │ Raspberry Pi │────────►│    Arduino    │────────────────►│  L298N   │
 │  (camera)    │         │  (UNO/Nano)   │                 │  driver  │
 └──────────────┘         └───────────────┘                 └──────────┘
        │                                                         │
   USB Camera                                              Left + Right
                                                            DC Motors
```

---

## Raspberry Pi Setup

### 1. Update the system
```bash
sudo apt update && sudo apt upgrade -y
```

### 2. Install system dependencies
```bash
sudo apt install -y python3-pip python3-venv libatlas-base-dev libopenblas-dev \
                   libhdf5-dev libhdf5-serial-dev python3-h5py \
                   libcamera-apps  # only needed for Pi Camera Module
```

### 3. Add your user to the `dialout` group (for serial access)
```bash
sudo usermod -aG dialout $USER
# Log out and back in, or run: newgrp dialout
```

### 4. Create a virtual environment and install Python packages
```bash
cd ~/gesture_controller
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Find your Arduino serial port
```bash
ls /dev/tty{USB,ACM}*   # before and after plugging in the Arduino
# Update SERIAL_PORT in config.py with the correct path
```

---

## Arduino Setup

1. Open **Arduino IDE** (1.8+ or 2.x).
2. Open `arduino/gesture_controller.ino`.
3. Select your board: **Tools → Board → Arduino Uno** (or your model).
4. Select the correct COM port.
5. Click **Upload**.
6. Open **Serial Monitor** at **9600 baud** to watch live command output.

---

## Running the Project

### Normal mode (with display)
```bash
source venv/bin/activate
python3 main.py
```

### Without Arduino (gesture detection only – great for testing)
```bash
python3 main.py --no-serial
```

### Headless / SSH mode (no display window)
```bash
python3 main.py --no-display
```

### Specify a custom serial port
```bash
python3 main.py --port /dev/ttyACM0
```

### Quit
Press **Q** in the OpenCV window, or **Ctrl-C** in the terminal.

---

## Configuration Reference (`config.py`)

| Parameter            | Default            | Description                              |
|----------------------|--------------------|------------------------------------------|
| `CAMERA_INDEX`       | `0`                | OpenCV camera index                      |
| `FRAME_WIDTH/HEIGHT` | `640 × 480`        | Capture resolution                       |
| `FRAME_SKIP`         | `2`                | Process every Nth frame (CPU saver)      |
| `FLIP_HORIZONTAL`    | `True`             | Mirror image (natural for selfie-cam)    |
| `MODEL_COMPLEXITY`   | `0`                | MediaPipe Lite (0) vs Full (1)           |
| `DETECTION_CONFIDENCE` | `0.7`            | Hand detection threshold                 |
| `TRACKING_CONFIDENCE`  | `0.6`            | Landmark tracking threshold              |
| `SERIAL_PORT`        | `/dev/ttyUSB0`     | Arduino serial port                      |
| `BAUD_RATE`          | `9600`             | Must match Arduino `Serial.begin()`      |
| `RECONNECT_DELAY`    | `3.0`              | Seconds between reconnect attempts       |
| `DRAW_LANDMARKS`     | `True`             | Show hand skeleton overlay               |
| `LOG_LEVEL`          | `DEBUG`            | Set to `INFO` for quieter production logs|

---

## Performance Tips for Raspberry Pi 4

| Technique | Where | Effect |
|-----------|-------|--------|
| `FRAME_SKIP = 2` | `config.py` | Halves MediaPipe CPU calls |
| `MODEL_COMPLEXITY = 0` | `config.py` | ~30% faster inference |
| `MAX_NUM_HANDS = 1` | `config.py` | Skips multi-hand search |
| `DRAW_LANDMARKS = False` | `config.py` | Saves ~5–10% in deployment |
| `opencv-python-headless` | `requirements.txt` | No GUI overhead |
| `cap.set(CAP_PROP_BUFFERSIZE, 1)` | `main.py` | Reduces frame latency |
| Disable Pi desktop (headless boot) | `raspi-config` | Frees GPU + RAM |
| Overclock to 2.0 GHz (Pi 4 w/ cooling) | `/boot/config.txt` | ~15% speed boost |

Expected FPS on Pi 4B (4 GB) with `FRAME_SKIP=2`: **20–28 FPS displayed, ~12 FPS processed**.

---

## Troubleshooting

### Camera not found
```bash
ls /dev/video*            # check camera index
vcgencmd get_camera       # Pi Camera Module check
v4l2-ctl --list-devices   # USB camera info
```
Update `CAMERA_INDEX` in `config.py` (try `1`, `2` …).

### Serial `Permission denied`
```bash
sudo chmod 666 /dev/ttyUSB0     # temporary fix
# Permanent fix:
sudo usermod -aG dialout $USER  # then re-login
```

### `ModuleNotFoundError: mediapipe`
```bash
source venv/bin/activate
pip install mediapipe
```
If pip fails on ARM: `pip install mediapipe-rpi4` (community wheel).

### Serial port not detected (`/dev/ttyUSB0` missing)
- Check USB cable (must be data cable, not charge-only).
- `dmesg | grep tty` immediately after plugging in Arduino.
- Try `ttyACM0` instead of `ttyUSB0`.

### Arduino not responding to commands
1. Verify baud rate matches in both `config.py` and `.ino` (default: 9600).
2. Close Arduino Serial Monitor before running `main.py` (port conflict).
3. Re-upload the sketch; check the Serial Monitor for `"Gesture Controller ready"`.

### Motors spinning wrong direction
Swap the two wires of that motor **at the L298N output terminals**.
Do not swap at the battery – only at the motor terminals.

### Low FPS / laggy detection
- Increase `FRAME_SKIP` to `3`.
- Set `MODEL_COMPLEXITY = 0`.
- Set `DRAW_LANDMARKS = False`.
- Ensure adequate cooling on the Pi (throttling kills FPS).

---

## Extending the System

**Add more gestures:** Edit `_classify()` in `gesture_detector.py` and add the
new key to `GESTURE_COMMANDS` in `config.py`.

**Control a relay instead of motors:** Replace the motor logic in
`dispatchCommand()` inside the `.ino` with `digitalWrite(RELAY_PIN, HIGH/LOW)`.

**Add speed control:** Send multi-character commands like `"F150\n"` and parse
the speed value on the Arduino side with `Serial.parseInt()`.

**Use Pi Camera Module:** Swap `cv2.VideoCapture(0)` for `Picamera2` in
`main.py` and install `picamera2`.

---

## License
MIT — free for personal and commercial use.
