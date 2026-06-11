# ============================================================
# serial_controller.py
# Handles all serial I/O between the Raspberry Pi and Arduino.
# Features: lazy connect, auto-reconnect, duplicate suppression.
# ============================================================

import logging
import time
import threading

import serial
import serial.tools.list_ports

from config import (
    SERIAL_PORT,
    BAUD_RATE,
    SERIAL_TIMEOUT,
    RECONNECT_DELAY,
)

log = logging.getLogger(__name__)


class SerialController:
    """
    Thread-safe serial bridge to the Arduino.

    Usage
    -----
        sc = SerialController()
        sc.connect()
        sc.send_command("F")
        sc.close()
    """

    def __init__(
        self,
        port: str = SERIAL_PORT,
        baud: int = BAUD_RATE,
        timeout: float = SERIAL_TIMEOUT,
    ):
        self._port    = port
        self._baud    = baud
        self._timeout = timeout
        self._serial: serial.Serial | None = None
        self._lock    = threading.Lock()
        self._last_cmd: str | None = None      # duplicate suppression
        self._running  = False
        self._reconnect_thread: threading.Thread | None = None

    # ── Public API ──────────────────────────────────────────

    def connect(self) -> bool:
        """
        Attempt a blocking connection to the configured serial port.
        Returns True on success, False on failure.
        """
        try:
            with self._lock:
                if self._serial and self._serial.is_open:
                    return True
                self._serial = serial.Serial(
                    port=self._port,
                    baudrate=self._baud,
                    timeout=self._timeout,
                )
                # Arduino resets on DTR; give it time to boot
                time.sleep(2)
            log.info("Serial connected → %s @ %d baud", self._port, self._baud)
            self._running = True
            return True
        except serial.SerialException as exc:
            log.error("Serial connect failed: %s", exc)
            self._serial = None
            return False

    def send_command(self, cmd: str) -> bool:
        """
        Send a single-character command to the Arduino.
        Skips sending if the command is identical to the last one sent.

        Returns True if the write succeeded.
        """
        if cmd == self._last_cmd:
            return True                         # deduplicate

        if not self._ensure_connected():
            log.warning("Cannot send '%s' – no serial connection.", cmd)
            return False

        try:
            payload = (cmd + "\n").encode("ascii")
            with self._lock:
                self._serial.write(payload)
                self._serial.flush()
            self._last_cmd = cmd
            log.debug("Sent command: %s", cmd)
            return True
        except serial.SerialException as exc:
            log.error("Write failed: %s", exc)
            self._handle_disconnect()
            return False

    def close(self):
        """Cleanly close the serial port."""
        self._running = False
        with self._lock:
            if self._serial and self._serial.is_open:
                self._serial.close()
                log.info("Serial port closed.")

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return bool(self._serial and self._serial.is_open)

    # ── Internal helpers ─────────────────────────────────────

    def _ensure_connected(self) -> bool:
        """Return True if connected; trigger reconnect loop if not."""
        if self.is_connected:
            return True
        self._start_reconnect()
        return False

    def _handle_disconnect(self):
        """Called when a write detects a broken connection."""
        with self._lock:
            try:
                if self._serial:
                    self._serial.close()
            except Exception:
                pass
            self._serial = None
            self._last_cmd = None
        log.warning("Serial disconnected – starting reconnect loop …")
        self._start_reconnect()

    def _start_reconnect(self):
        """Spin up a background thread that keeps retrying connect()."""
        if self._reconnect_thread and self._reconnect_thread.is_alive():
            return                              # already trying
        self._reconnect_thread = threading.Thread(
            target=self._reconnect_loop, daemon=True
        )
        self._reconnect_thread.start()

    def _reconnect_loop(self):
        attempt = 0
        while self._running and not self.is_connected:
            attempt += 1
            log.info("Reconnect attempt #%d to %s …", attempt, self._port)
            if self.connect():
                log.info("Reconnected successfully after %d attempt(s).", attempt)
                return
            time.sleep(RECONNECT_DELAY)
        log.debug("Reconnect loop exited (running=%s, connected=%s)",
                  self._running, self.is_connected)

    # ── Utility ──────────────────────────────────────────────

    @staticmethod
    def list_ports() -> list[str]:
        """Helper to discover available serial ports on the host."""
        return [p.device for p in serial.tools.list_ports.comports()]
