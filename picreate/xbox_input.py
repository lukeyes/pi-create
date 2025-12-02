from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

try:
    from evdev import InputDevice, ecodes
except Exception:  # pragma: no cover
    InputDevice = None
    ecodes = None


def _normalize_axis(value: int, min_val: int = -32768, max_val: int = 32767) -> float:
    # Clamp then scale to [-1.0, 1.0]
    v = max(min(value, max_val), min_val)
    span = max_val - min_val
    if span == 0:
        return 0.0
    return ((v - min_val) / span) * 2.0 - 1.0


@dataclass
class XBoxState:
    y_axis: float = 0.0      # left stick vertical (forward/back)
    rx_axis: float = 0.0     # right stick horizontal (spin left/right)


class XBoxInput:
    """
    Minimal Xbox 360 gamepad reader for Linux using evdev.
    Only exposes what's needed by the original app: forward/back/left/right booleans
    plus a poll() method to refresh state.
    """

    def __init__(self, deadzone: float = 0.15):
        self._deadzone = abs(deadzone)
        self._device: Optional[InputDevice] = None if InputDevice else None
        self._state = XBoxState()

    def setup(self) -> bool:
        if InputDevice is None:
            return False
        # Search all input devices for likely Xbox controller by name/capability
        for path in InputDevice.list_devices():
            dev = InputDevice(path)
            name = (dev.name or "").lower()
            if "xbox" in name or "x-box" in name or "microsoft" in name or "controller" in name:
                try:
                    dev.set_nonblocking(True)
                except Exception:
                    pass
                self._device = dev
                return True
        return False

    def poll(self) -> bool:
        if not self._device:
            return False
        try:
            # Drain all pending events to update state
            while True:
                event = self._device.read_one()
                if event is None:
                    break
                if event.type == ecodes.EV_ABS:
                    if event.code == ecodes.ABS_Y:  # left stick vertical
                        self._state.y_axis = _normalize_axis(event.value)
                    elif event.code == ecodes.ABS_RX:  # right stick horizontal
                        self._state.rx_axis = _normalize_axis(event.value)
            return True
        except Exception:
            return False

    def _active(self, v: float) -> bool:
        return abs(v) > self._deadzone

    def left(self) -> bool:
        return self._active(self._state.rx_axis) and self._state.rx_axis < -0.5

    def right(self) -> bool:
        return self._active(self._state.rx_axis) and self._state.rx_axis > 0.5

    def forward(self) -> bool:
        # On many controllers, up is negative on Y axis
        return self._active(self._state.y_axis) and self._state.y_axis < -0.5

    def backward(self) -> bool:
        return self._active(self._state.y_axis) and self._state.y_axis > 0.5
