#!/usr/bin/env python3
# ============================================================
# main.py — Entry point for the Gesture Controller system
#
# Orchestration flow:
#   Camera → GestureDetector → SerialController → Arduino
#
# Run: python3 main.py
#      python3 main.py --no-serial    (test without Arduino)
#      python3 main.py --no-display   (headless / SSH mode)
# ============================================================

import argparse
import logging
import signal
import sys
import time

import cv2

import config
from gesture_detector import GestureDetector
from serial_controller import SerialController

# ─── Logging setup ──────────────────────────────────────────
logging.basicConfig(
    level=config.LOG_LEVEL,
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FMT,
)
log = logging.getLogger("main")


# ─── CLI flags ──────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Hand Gesture Controller")
    p.add_argument("--no-serial",  action="store_true",
                   help="Run without Arduino (gesture detection only)")
    p.add_argument("--no-display", action="store_true",
                   help="Headless mode – no OpenCV window")
    p.add_argument("--port",       default=config.SERIAL_PORT,
                   help=f"Serial port (default: {config.SERIAL_PORT})")
    return p.parse_args()


# ─── FPS helper ─────────────────────────────────────────────
class FPSCounter:
    def __init__(self, alpha: float = 0.1):
        """Exponential moving average FPS tracker."""
        self._alpha   = alpha
        self._fps     = 0.0
        self._prev_t  = time.perf_counter()

    def tick(self) -> float:
        now = time.perf_counter()
        instant = 1.0 / max(now - self._prev_t, 1e-6)
        self._fps   = self._alpha * instant + (1 - self._alpha) * self._fps
        self._prev_t = now
        return self._fps


# ─── Overlay helpers ────────────────────────────────────────
_FONT       = cv2.FONT_HERSHEY_SIMPLEX
_GREEN      = (0, 255, 80)
_YELLOW     = (0, 230, 255)
_RED        = (0, 60, 255)
_WHITE      = (255, 255, 255)
_BLACK      = (0, 0, 0)


def draw_overlay(frame, gesture: str, command: str | None,
                 fps: float, connected: bool):
    """Render FPS, gesture label, command badge, and connection status."""
    h, w = frame.shape[:2]

    # ── Semi-transparent top bar ────────────────────────────
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 42), _BLACK, -1)
    cv2.addWeighted(overlay, 0.45, frame, 0.55, 0, frame)

    # FPS
    if config.SHOW_FPS:
        cv2.putText(frame, f"FPS: {fps:4.1f}", (10, 28),
                    _FONT, 0.7, _GREEN, 2, cv2.LINE_AA)

    # Connection badge
    badge_col  = _GREEN if connected else _RED
    badge_text = "SERIAL OK" if connected else "NO SERIAL"
    cv2.putText(frame, badge_text, (w - 160, 28),
                _FONT, 0.6, badge_col, 2, cv2.LINE_AA)

    # Gesture label
    if config.SHOW_GESTURE_LABEL:
        label = gesture if gesture != "UNKNOWN" else "–"
        cv2.putText(frame, label, (10, h - 50),
                    _FONT, 1.2, _YELLOW, 3, cv2.LINE_AA)

    # Command badge
    if command:
        cmd_map = {"F": "FORWARD", "B": "REVERSE",
                   "L": "LEFT",    "R": "RIGHT", "S": "STOP"}
        cmd_label = cmd_map.get(command, command)
        cv2.putText(frame, cmd_label, (10, h - 15),
                    _FONT, 0.75, _WHITE, 2, cv2.LINE_AA)


# ─── Main loop ──────────────────────────────────────────────
def run(args):
    log.info("Starting Gesture Controller …")

    # Camera
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  config.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)   # minimize latency

    if not cap.isOpened():
        log.critical("Cannot open camera index %d", config.CAMERA_INDEX)
        sys.exit(1)
    log.info("Camera opened at %dx%d", config.FRAME_WIDTH, config.FRAME_HEIGHT)

    # Serial
    serial_ctrl = SerialController(port=args.port) if not args.no_serial else None
    if serial_ctrl:
        ok = serial_ctrl.connect()
        if not ok:
            log.warning("Initial serial connect failed – will retry in background.")

    detector = GestureDetector()
    fps_ctr   = FPSCounter()

    frame_idx     = 0
    last_gesture  = "UNKNOWN"
    last_command: str | None = None

    # Graceful shutdown on Ctrl-C / SIGTERM
    _running = [True]

    def _stop(sig, _frame):
        log.info("Shutdown signal received.")
        _running[0] = False

    signal.signal(signal.SIGINT,  _stop)
    signal.signal(signal.SIGTERM, _stop)

    log.info("Entering main loop. Press Q in window or Ctrl-C to quit.")

    while _running[0]:
        ret, frame = cap.read()
        if not ret:
            log.warning("Empty frame – camera stall?")
            time.sleep(0.05)
            continue

        frame_idx += 1

        # Flip horizontally so gesture feels like a mirror
        if config.FLIP_HORIZONTAL:
            frame = cv2.flip(frame, 1)

        # ── Skip frames to reduce CPU load ──────────────────
        if frame_idx % config.FRAME_SKIP != 0:
            # Still display the raw frame so the window stays responsive
            if not args.no_display:
                cv2.imshow(config.WINDOW_NAME, frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            continue

        # ── Gesture detection ────────────────────────────────
        gesture, annotated = detector.detect(frame)
        fps = fps_ctr.tick()

        # ── Map gesture → command ────────────────────────────
        command = config.GESTURE_COMMANDS.get(gesture)

        # ── Send only on change ──────────────────────────────
        if command and command != last_command:
            if serial_ctrl:
                serial_ctrl.send_command(command)
            last_command = command
            log.info("Gesture %-12s → command %s", gesture, command)

        last_gesture = gesture

        # ── Overlay ──────────────────────────────────────────
        connected = bool(serial_ctrl and serial_ctrl.is_connected)
        draw_overlay(annotated, gesture, command, fps, connected)

        # ── Display ──────────────────────────────────────────
        if not args.no_display:
            cv2.imshow(config.WINDOW_NAME, annotated)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                log.info("Quit key pressed.")
                break

    # ── Cleanup ──────────────────────────────────────────────
    log.info("Cleaning up …")
    detector.close()
    cap.release()
    if serial_ctrl:
        serial_ctrl.send_command("S")   # safety-stop before disconnect
        serial_ctrl.close()
    if not args.no_display:
        cv2.destroyAllWindows()
    log.info("Gesture Controller stopped.")


if __name__ == "__main__":
    run(parse_args())
