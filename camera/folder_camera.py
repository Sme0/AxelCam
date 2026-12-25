"""A camera that reads saved images from a folder, for testing without the Pi."""

from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from camera.base import Camera, Photo

IMAGE_TYPES = {".jpg", ".jpeg", ".png"}


class FolderCamera(Camera):
    def __init__(self, folder: Path | str):
        self._folder = Path(folder)
        self._remaining: list[Path] | None = None  # None means not started

    def start(self) -> None:
        paths = sorted(
            path for path in self._folder.iterdir() if path.suffix.lower() in IMAGE_TYPES
        )
        if not paths:
            raise FileNotFoundError(f"No JPEG or PNG images in {self._folder}")
        self._remaining = paths

    def take_photo(self) -> Photo:
        if self._remaining is None:
            raise RuntimeError("Call start() before take_photo()")
        if not self._remaining:
            raise RuntimeError(f"No more images in {self._folder}")
        image = self._read_black_and_white(self._remaining.pop(0))
        return Photo(image, datetime.now().astimezone())

    def stop(self) -> None:
        self._remaining = None

    def _read_black_and_white(self, path: Path) -> np.ndarray:
        with Image.open(path) as image:
            upright = ImageOps.exif_transpose(image)  # phones often save photos sideways
            return np.array(upright.convert("L"))  # "L" is black and white
