"""The training images and their labels. Nothing else touches the files in training_data/."""

import json
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from camera.base import Photo

POSTURES = ("up", "down", "unclear")
JPEG_QUALITY = 90


@dataclass(frozen=True)
class Box:
    """Where a rabbit is in an image, in pixels."""

    left: int
    top: int
    width: int
    height: int

    def __post_init__(self):
        if self.left < 0 or self.top < 0 or self.width <= 0 or self.height <= 0:
            raise ValueError(f"Not a valid box: {self}")


@dataclass(frozen=True)
class Label:
    posture: str  # Axel's: "up", "down" or "unclear"
    axel_box: Box | None  # None if he can't be seen
    ruby_box: Box | None

    def __post_init__(self):
        if self.posture not in POSTURES:
            raise ValueError(f"Posture must be one of {POSTURES}, not {self.posture!r}")
        if self.posture != "unclear" and self.axel_box is None:
            raise ValueError(f"A label of {self.posture!r} needs an axel_box")


class Dataset:
    def __init__(self, folder: Path | str = "training_data"):
        self._images = Path(folder) / "images"
        self._labels = Path(folder) / "labels"
        self._images.mkdir(parents=True, exist_ok=True)
        self._labels.mkdir(parents=True, exist_ok=True)

    def add_photo(self, photo: Photo) -> str:
        """Save a photo and return its name. Never overwrites an existing image."""
        # UTC keeps names in time order when the clocks change.
        taken_at = photo.taken_at.astimezone(UTC)
        name = f"{taken_at:%Y-%m-%d_%H-%M-%S}-{taken_at.microsecond // 1000:03d}"
        path = self._image_path(name)
        if path.exists():
            raise FileExistsError(f"There is already an image called {name}")
        jpeg = BytesIO()
        Image.fromarray(photo.image).save(jpeg, "JPEG", quality=JPEG_QUALITY)
        _write(path, jpeg.getvalue())
        return name

    def image_names(self) -> list[str]:
        """Every image, oldest first."""
        return sorted(path.stem for path in self._images.glob("*.jpg"))

    def unlabelled_names(self) -> list[str]:
        """Every image without a label, oldest first."""
        return [name for name in self.image_names() if not self._label_path(name).exists()]

    def load_image(self, name: str) -> np.ndarray:
        with Image.open(self._image_path(name)) as image:
            return np.array(image.convert("L"))  # "L" is black and white

    def save_label(self, name: str, label: Label) -> None:
        """Save the label for an image, replacing any label it already has."""
        if not self._image_path(name).exists():
            raise FileNotFoundError(f"There is no image called {name}")
        values = {
            "posture": label.posture,
            "axel_box": _box_to_list(label.axel_box),
            "ruby_box": _box_to_list(label.ruby_box),
        }
        _write(self._label_path(name), json.dumps(values, indent=2).encode())

    def load_label(self, name: str) -> Label | None:
        """The label for an image, or None if it hasn't been labelled."""
        path = self._label_path(name)
        if not path.exists():
            return None
        values = json.loads(path.read_text())
        return Label(
            posture=values["posture"],
            axel_box=_box_from_list(values["axel_box"]),
            ruby_box=_box_from_list(values["ruby_box"]),
        )

    def delete_label(self, name: str) -> None:
        """Make an image unlabelled again."""
        self._label_path(name).unlink(missing_ok=True)

    def taken_at(self, name: str) -> datetime:
        """When a photo was taken, worked out from its name."""
        return datetime.strptime(name, "%Y-%m-%d_%H-%M-%S-%f").replace(tzinfo=UTC)

    def free_gb(self) -> float:
        """How much space is left where the images are stored."""
        return shutil.disk_usage(self._images).free / 1e9

    def _image_path(self, name: str) -> Path:
        return self._images / f"{name}.jpg"

    def _label_path(self, name: str) -> Path:
        return self._labels / f"{name}.json"


def _box_to_list(box: Box | None) -> list[int] | None:
    return None if box is None else [box.left, box.top, box.width, box.height]


def _box_from_list(values: list[int] | None) -> Box | None:
    return None if values is None else Box(*values)


def _write(path: Path, content: bytes) -> None:
    """Write to a temporary file first, so a crash can't leave half a file."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
