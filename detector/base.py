"""What every rabbit detector can do, whatever kind of model is behind it."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np

from dataset.dataset import Box


@dataclass(frozen=True)
class FoundRabbit:
    name: str  # "axel" or "ruby"
    box: Box  # where the rabbit is, in pixels of the original photo
    confidence: float  # how sure the model is, from 0 to 1


class RabbitDetector(ABC):
    @abstractmethod
    def find_rabbits(self, image: np.ndarray) -> list[FoundRabbit]:
        """Find the rabbits in a black and white photo.

        Returns at most one Axel and one Ruby. A rabbit that isn't found is left out.
        """
