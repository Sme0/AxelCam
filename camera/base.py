"""What every camera can do, whatever the device behind it."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

import numpy as np


@dataclass(frozen=True)
class Photo:
    image: np.ndarray  # black and white: height x width, 0 (black) to 255 (white)
    taken_at: datetime


class Camera(ABC):
    @abstractmethod
    def start(self) -> None:
        """Turn the camera on and get it ready to take photos."""

    @abstractmethod
    def take_photo(self) -> Photo:
        """Take a new photo.

        Raises an error if the camera isn't started or stops responding.
        Never returns an old photo.
        """

    @abstractmethod
    def stop(self) -> None:
        """Turn the camera off."""
