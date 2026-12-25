"""The Raspberry Pi camera. Only import this file on the Pi."""

import time
from datetime import datetime

from libcamera import ColorSpace, controls
from picamera2 import Picamera2

from camera.base import Camera, Photo

FRAMES_PER_SECOND = 15  # also limits each exposure to 1/15 of a second
TIMEOUT_SECONDS = 10
SETTLE_SECONDS = 1  # time for the brightness and lens to settle after starting


class PiCamera(Camera):
    def __init__(self, width: int = 2304, height: int = 1296, lens_position: float | None = None):
        """lens_position is 1 / distance in metres, so 0.5 focuses at 2 m.

        Without it, the camera autofocuses once in start() and then stays there.
        """
        self._width = width
        self._height = height
        self._lens_position = lens_position
        self._device: Picamera2 | None = None  # None means not started

    def start(self) -> None:
        if self._device is not None:
            raise RuntimeError("The camera is already started")
        self._device = Picamera2()
        try:
            self._device.configure(self._configuration())
            self._device.start()
            self._lock_focus()
            time.sleep(SETTLE_SECONDS)
        except BaseException:
            self.stop()  # don't leave the camera switched on after a failed start
            raise

    def take_photo(self) -> Photo:
        if self._device is None:
            raise RuntimeError("Call start() before take_photo()")
        try:
            # flush=True skips any frame captured before now.
            request = self._device.capture_request(wait=TIMEOUT_SECONDS, flush=True)
        except TimeoutError:
            self._device.cancel_all_and_flush()  # so that stop() still works
            raise
        taken_at = datetime.now().astimezone()
        try:
            frame = request.make_array("main")
        finally:
            request.release()
        # The brightness comes first in the frame, followed by the colour, which we drop.
        return Photo(frame[: self._height, : self._width].copy(), taken_at)

    def stop(self) -> None:
        if self._device is not None:
            device, self._device = self._device, None
            device.close()

    def _configuration(self) -> dict:
        return self._device.create_video_configuration(
            main={"size": (self._width, self._height), "format": "YUV420"},
            colour_space=ColorSpace.Sycc(),  # uses the full 0 to 255 brightness range
            controls={"FrameRate": FRAMES_PER_SECOND},
        )

    def _lock_focus(self) -> None:
        if self._lens_position is not None:
            self._device.set_controls(
                {"AfMode": controls.AfModeEnum.Manual, "LensPosition": self._lens_position}
            )
            return
        try:
            focused = self._device.autofocus_cycle(wait=TIMEOUT_SECONDS)
        except TimeoutError:
            self._device.cancel_all_and_flush()
            raise
        if not focused:
            raise RuntimeError("Autofocus failed. Try again, or set lens_position")
