"""Takes photos on a timer and saves them as training images."""

import time

from camera.base import Camera
from dataset.dataset import Dataset


class Collector:
    def __init__(
        self,
        camera: Camera,
        dataset: Dataset,
        seconds_between_photos: float,
        min_free_gb: float,
    ):
        self._camera = camera
        self._dataset = dataset
        self._seconds_between_photos = seconds_between_photos
        self._min_free_gb = min_free_gb
        self._storage_full = False

    def run(self) -> None:
        """Keep saving photos until stopped, or until the camera fails."""
        self._camera.start()
        try:
            while True:
                started = time.monotonic()
                self._save_photo()
                time_taken = time.monotonic() - started
                time.sleep(max(0, self._seconds_between_photos - time_taken))
        finally:
            self._camera.stop()

    def run_once(self) -> None:
        """Save one photo, then turn the camera off."""
        self._camera.start()
        try:
            self._save_photo()
        finally:
            self._camera.stop()

    def _save_photo(self) -> None:
        photo = self._camera.take_photo()
        was_full = self._storage_full
        self._storage_full = self._dataset.free_gb() < self._min_free_gb
        if self._storage_full:
            if not was_full:  # say it once, not every few seconds
                print(f"Storage full: less than {self._min_free_gb} GB left. Not saving photos.")
            return
        print(f"Saved {self._dataset.add_photo(photo)}")
