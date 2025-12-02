from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

try:  # Prefer pygame for cross-platform controller support
    import pygame
    from pygame.joystick import Joystick
except Exception:  # pragma: no cover
    pygame = None
    Joystick = None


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
    Minimal Xbox/Controller reader using pygame.
    Exposes: forward/back/left/right booleans and poll() to refresh state.
    """

    def __init__(self, deadzone: float = 0.15):
        self._deadzone = abs(deadzone)
        self._joy: Optional[Joystick] = None if Joystick else None
        self._state = XBoxState()
        # Default axis indices common for Xbox-style controllers in pygame
        # left stick Y is usually axis 1; right stick X is usually axis 3
        self._y_axis_index: int = 1
        self._rx_axis_index: int = 3

    def setup(self) -> bool:
        if pygame is None or Joystick is None:
            return False
        try:
            # Initialize only the joystick subsystem to avoid display requirement
            os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
            pygame.init()
            pygame.joystick.init()

            count = pygame.joystick.get_count()
            if count <= 0:
                return False

            # Find first device that looks like an Xbox/controller; else take first
            selected: Optional[Joystick] = None
            fallback: Optional[Joystick] = None
            for i in range(count):
                j = pygame.joystick.Joystick(i)
                j.init()
                name = (j.get_name() or "").lower()
                if fallback is None:
                    fallback = j
                if (
                    "xbox" in name
                    or "x-box" in name
                    or "microsoft" in name
                    or "controller" in name
                ):
                    selected = j
                    break

            self._joy = selected or fallback
            if self._joy is None:
                return False

            # Heuristic axis mapping: try to detect indices by axis count
            axes = self._joy.get_numaxes()
            # Common layouts:
            # - SDL/pygame on Xbox controller: axes: 0(LX),1(LY),2(LT),3(RX),4(RY),5(RT)
            # - Some drivers: 0(LX),1(LY),2(RX),3(RY)
            if axes >= 4:
                # Prefer RX on 3, else 2
                self._y_axis_index = 1
                self._rx_axis_index = 3 if axes >= 4 else 2
                if axes == 4:
                    # axes: 0,1,2,3 typical
                    self._rx_axis_index = 2  # often RX at 2 when only 4 axes
            elif axes >= 2:
                self._y_axis_index = 1
                self._rx_axis_index = 0  # fallback to LX as spin if RX missing
            else:
                # Not enough axes
                return False

            return True
        except Exception:
            return False

    def poll(self) -> bool:
        if not self._joy:
            return False
        try:
            # Process internal event queue to refresh axis state (best effort)
            try:
                pygame.event.pump()
            except Exception:
                # Some environments without a display may not support event pump;
                # still attempt to read axes directly.
                pass

            # Read and clamp axes to [-1, 1]
            y_val = self._joy.get_axis(self._y_axis_index)
            rx_val = self._joy.get_axis(self._rx_axis_index)

            # Some drivers invert Y (up negative). We keep raw values and
            # interpret direction in forward()/backward().
            self._state.y_axis = max(min(float(y_val), 1.0), -1.0)
            self._state.rx_axis = max(min(float(rx_val), 1.0), -1.0)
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
