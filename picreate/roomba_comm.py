import time
from typing import List, Optional

try:
    import serial
    from serial.tools import list_ports
except Exception:  # pragma: no cover - dependency may be missing at authoring time
    serial = None
    list_ports = None


# Roomba SCI/OI opcodes (400-series/SCI compatible)
START = 128
CONTROL = 130
SAFE = 131
FULL = 132
POWER = 133
DRIVE = 137
MOTORS = 138
LEDS = 139
SONG = 140
PLAY = 141
SENSORS = 142


def list_serial_ports() -> List[str]:
    """Return a list of serial port device names available on the system."""
    if list_ports is None:
        return []
    return [p.device for p in list_ports.comports()]


def _to_signed_16(n: int) -> int:
    n &= 0xFFFF
    return n if n < 0x8000 else n - 0x10000


def _hi_lo_signed(n: int) -> (int, int):
    n = _to_signed_16(n)
    if n < 0:
        n = (1 << 16) + n
    hi = (n >> 8) & 0xFF
    lo = n & 0xFF
    return hi, lo


class RoombaCommSerial:
    """
    Minimal Python port of the Java RoombaCommSerial64 used by this project.
    Implements only the subset needed by Application.java.
    """

    def __init__(self, autoupdate: bool = False, update_time_ms: int = 200):
        self._ser: Optional[serial.Serial] = None if serial else None
        self._connected = False
        self._speed = 200
        self._autoupdate = autoupdate
        self._update_time_ms = update_time_ms

    # --- High-level lifecycle ---
    def listPorts(self) -> List[str]:
        return list_serial_ports()

    def connect(self, port: str) -> bool:
        if serial is None:
            return False
        try:
            self._ser = serial.Serial(
                port=port,
                baudrate=57600,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.1,
                write_timeout=0.5,
            )
            self._connected = True
            return True
        except Exception:
            self._ser = None
            self._connected = False
            return False

    def disconnect(self) -> None:
        try:
            if self._ser:
                self._ser.close()
        finally:
            self._ser = None
            self._connected = False

    def connected(self) -> bool:
        return self._connected and self._ser is not None and self._ser.is_open

    # --- Basic commands ---
    def send(self, data) -> bool:
        if not self.connected():
            return False
        try:
            if isinstance(data, int):
                self._ser.write(bytes([data & 0xFF]))
            else:
                self._ser.write(bytes(data))
            return True
        except Exception:
            return False

    def startup(self) -> None:
        self._speed = 200
        self.start()

    def start(self) -> None:
        self.send(START)

    def control(self) -> None:
        self.send(CONTROL)
        # Optional: turn on a LED to indicate control; not strictly necessary
        # self.set_leds(dirt=True, power_color=128, power_intensity=255)

    def pause(self, millis: int) -> None:
        time.sleep(max(0.0, millis) / 1000.0)

    # --- Sensors ---
    def updateSensors(self) -> bool:
        """
        Request sensor packet 0 (26 bytes) and verify we can read it.
        Returns True if 26 bytes successfully read within a short timeout.
        """
        if not self.connected():
            return False
        try:
            # Flush any pending input
            try:
                self._ser.reset_input_buffer()
            except Exception:
                pass

            self.send([SENSORS, 0])

            deadline = time.time() + 0.5
            buf = bytearray()
            while len(buf) < 26 and time.time() < deadline:
                chunk = self._ser.read(26 - len(buf))
                if chunk:
                    buf.extend(chunk)
            return len(buf) == 26
        except Exception:
            return False

    # --- Movement ---
    def setSpeed(self, s: int) -> None:
        self._speed = int(s)

    def getSpeed(self) -> int:
        return self._speed

    def drive(self, velocity: int, radius: int) -> None:
        hi_v, lo_v = _hi_lo_signed(velocity)
        hi_r, lo_r = _hi_lo_signed(radius)
        self.send([DRIVE, hi_v, lo_v, hi_r, lo_r])

    def goStraightAt(self, velocity: int) -> None:
        # straight radius special value: 0x8000
        self.drive(velocity, 0x8000)

    def goForward(self) -> None:
        self.goStraightAt(abs(self._speed))

    def goBackward(self) -> None:
        self.goStraightAt(-abs(self._speed))

    def spinLeft(self) -> None:
        # in-place CCW spin: radius = 1
        self.drive(self._speed, 1)

    def spinRight(self) -> None:
        # in-place CW spin: radius = -1
        self.drive(self._speed, -1)

    def stop(self) -> None:
        self.drive(0, 0)

    # --- Audio ---
    def playNote(self, note: int, duration_64ths: int) -> None:
        # define a one-note song in slot 3 and play it
        self.send([SONG, 3, 1, note & 0xFF, duration_64ths & 0xFF])
        self.send([PLAY, 3])
