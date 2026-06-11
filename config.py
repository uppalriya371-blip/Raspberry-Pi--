# ============================================================
# config.py — Central configuration for gesture_controller
# Edit this file to tune behavior without touching core logic.
# ============================================================

import logging

# ─── Camera ─────────────────────────────────────────────────
CAMERA_INDEX       = 0          # /dev/video0 on most Pi setups
FRAME_WIDTH        = 640
FRAME_HEIGHT       = 480
FRAME_SKIP         = 2          # Process every Nth frame (reduces CPU load)
FLIP_HORIZONTAL    = True       # Mirror view so gestures feel natural

# ─── MediaPipe Hands ────────────────────────────────────────
MAX_NUM_HANDS           = 1     # Single-hand detection is faster
DETECTION_CONFIDENCE    = 0.7   # min_detection_confidence
TRACKING_CONFIDENCE     = 0.6   # min_tracking_confidence
MODEL_COMPLEXITY        = 0     # 0 = Lite (faster), 1 = Full (more accurate)

# ─── Serial / Arduino ───────────────────────────────────────
SERIAL_PORT        = "/dev/ttyUSB0"   # Common Pi → Arduino path; try ttyACM0
BAUD_RATE          = 9600
SERIAL_TIMEOUT     = 1.0        # seconds
RECONNECT_DELAY    = 3.0        # seconds between reconnect attempts

# ─── Gesture → Command mapping ──────────────────────────────
GESTURE_COMMANDS = {
    "OPEN_PALM":   "S",   # Stop
    "THUMB_UP":    "F",   # Forward
    "FIST":        "B",   # Reverse
    "POINT_LEFT":  "L",   # Left
    "POINT_RIGHT": "R",   # Right
    "UNKNOWN":     None,  # No command sent
}

# ─── Display / Overlay ──────────────────────────────────────
DRAW_LANDMARKS     = True       # Set False in headless / deployment mode
SHOW_FPS           = True
SHOW_GESTURE_LABEL = True
WINDOW_NAME        = "Gesture Controller"

# ─── Logging ────────────────────────────────────────────────
LOG_LEVEL   = logging.DEBUG     # DEBUG → INFO in production
LOG_FORMAT  = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_DATE_FMT = "%H:%M:%S"
