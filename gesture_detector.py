# ============================================================
# gesture_detector.py
# Wraps MediaPipe Hands to classify a single-hand gesture
# from every processed frame.
# ============================================================

import logging
import mediapipe as mp
import numpy as np

from config import (
    MAX_NUM_HANDS,
    DETECTION_CONFIDENCE,
    TRACKING_CONFIDENCE,
    MODEL_COMPLEXITY,
    DRAW_LANDMARKS,
)

log = logging.getLogger(__name__)

# MediaPipe drawing helpers (used only when DRAW_LANDMARKS is True)
_mp_hands    = mp.solutions.hands
_mp_drawing  = mp.solutions.drawing_utils
_mp_styles   = mp.solutions.drawing_styles

# ─── Landmark indices (MediaPipe canonical) ─────────────────
# Tip landmarks
WRIST       = 0
THUMB_TIP   = 4
INDEX_TIP   = 8
MIDDLE_TIP  = 12
RING_TIP    = 16
PINKY_TIP   = 20

# MCP (knuckle) landmarks
THUMB_MCP   = 2
INDEX_MCP   = 5
MIDDLE_MCP  = 9
RING_MCP    = 13
PINKY_MCP   = 17

# IP landmark for thumb bend check
THUMB_IP    = 3


class GestureDetector:
    """
    Initialises MediaPipe Hands once and exposes `detect(frame)`
    which returns (gesture_name: str, annotated_frame: np.ndarray).
    """

    def __init__(self):
        self._hands = _mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=MAX_NUM_HANDS,
            model_complexity=MODEL_COMPLEXITY,
            min_detection_confidence=DETECTION_CONFIDENCE,
            min_tracking_confidence=TRACKING_CONFIDENCE,
        )
        log.info("MediaPipe Hands initialised (complexity=%d)", MODEL_COMPLEXITY)

    # ── Public API ──────────────────────────────────────────

    def detect(self, bgr_frame: np.ndarray) -> tuple[str, np.ndarray]:
        """
        Run hand detection + gesture classification on one BGR frame.

        Returns
        -------
        gesture : str
            One of OPEN_PALM | THUMB_UP | FIST | POINT_LEFT |
                    POINT_RIGHT | UNKNOWN
        frame : np.ndarray
            The input frame, optionally annotated with landmarks.
        """
        import cv2

        # MediaPipe needs RGB
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False           # avoid a copy inside MP
        results = self._hands.process(rgb)
        rgb.flags.writeable = True

        gesture = "UNKNOWN"

        if results.multi_hand_landmarks:
            # We asked for max 1 hand, so take the first
            hand_landmarks = results.multi_hand_landmarks[0]

            if DRAW_LANDMARKS:
                _mp_drawing.draw_landmarks(
                    bgr_frame,
                    hand_landmarks,
                    _mp_hands.HAND_CONNECTIONS,
                    _mp_styles.get_default_hand_landmarks_style(),
                    _mp_styles.get_default_hand_connections_style(),
                )

            gesture = self._classify(hand_landmarks, bgr_frame.shape)
            log.debug("Detected gesture: %s", gesture)

        return gesture, bgr_frame

    def close(self):
        """Release MediaPipe resources."""
        self._hands.close()
        log.info("GestureDetector closed.")

    # ── Internal classification ─────────────────────────────

    def _classify(self, landmarks, frame_shape: tuple) -> str:
        """
        Rule-based classifier using landmark positions.

        Strategy
        --------
        1.  Extract normalised (x, y) for every relevant landmark.
        2.  Determine which fingers are "extended" (tip above MCP).
        3.  Apply gesture rules in priority order.
        """
        lm = landmarks.landmark         # list of NormalizedLandmark

        def pt(idx):
            """Return (x, y) in pixel coordinates."""
            h, w = frame_shape[:2]
            return np.array([lm[idx].x * w, lm[idx].y * h])

        # ── Finger extension check ──────────────────────────
        # A finger is "up" when its tip is above (smaller y) its MCP knuckle.
        # For the thumb we compare TIP vs IP horizontally (works for both hands).
        fingers_up = self._fingers_extended(lm, frame_shape)
        thumb_up_flag, index_up, middle_up, ring_up, pinky_up = fingers_up

        extended_count = sum(fingers_up)

        # ── Gesture rules ───────────────────────────────────

        # OPEN_PALM: all five extended
        if all(fingers_up):
            return "OPEN_PALM"

        # FIST: none extended
        if extended_count == 0:
            return "FIST"

        # THUMB_UP: only thumb up, other four closed
        if thumb_up_flag and not any([index_up, middle_up, ring_up, pinky_up]):
            return "THUMB_UP"

        # POINT_LEFT / POINT_RIGHT: index only (pointing gesture)
        if index_up and not any([thumb_up_flag, middle_up, ring_up, pinky_up]):
            # Use wrist-to-index-tip vector to determine pointing direction
            wrist_pt   = pt(WRIST)
            index_pt   = pt(INDEX_TIP)
            dx = index_pt[0] - wrist_pt[0]   # positive = right in image
            # After horizontal flip the image looks like a mirror,
            # so left/right from the user's perspective are already correct.
            if abs(dx) > 30:                  # threshold pixels to avoid noise
                return "POINT_LEFT" if dx < 0 else "POINT_RIGHT"

        return "UNKNOWN"

    def _fingers_extended(self, lm, frame_shape) -> list[bool]:
        """
        Return [thumb_up, index_up, middle_up, ring_up, pinky_up].
        Uses y-axis comparison (tip above MCP) for index–pinky.
        Uses x-axis for thumb to handle left/right hand correctly.
        """
        h, w = frame_shape[:2]

        def y(idx): return lm[idx].y * h
        def x(idx): return lm[idx].x * w

        # Thumb: tip must be laterally away from thumb MCP
        # For a right hand (most common), thumb tip x < thumb MCP x when thumb is up
        thumb = x(THUMB_TIP) < x(THUMB_MCP)

        index  = y(INDEX_TIP)  < y(INDEX_MCP)
        middle = y(MIDDLE_TIP) < y(MIDDLE_MCP)
        ring   = y(RING_TIP)   < y(RING_MCP)
        pinky  = y(PINKY_TIP)  < y(PINKY_MCP)

        return [thumb, index, middle, ring, pinky]
