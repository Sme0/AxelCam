"""Trains YOLO to find the rabbits. Only used on the Mac."""

import json
import os
import shutil
import tempfile
from pathlib import Path

from PIL import Image

from dataset.dataset import Box, Dataset
from detector.yolo_detector import RABBIT_NAMES, shrink

STARTING_MODEL = "yolo26n.pt"  # already trained on everyday photos. "n" is nano, the smallest
PHOTO_WIDTH = 640  # photos are shrunk to this width
MODEL_SIZE = (384, 640)  # height, width. YOLO needs multiples of 32, and 360 isn't one


class YoloTrainer:
    def __init__(self, dataset: Dataset, models_folder: Path, epochs: int):
        self._dataset = dataset
        self._models_folder = models_folder
        self._epochs = epochs  # how many times it goes through all the training photos

    def train(self, names: list[str], save_to: Path) -> None:
        """Train on these photos and save the finished model as an ONNX file."""
        YOLO = _load_yolo(self._models_folder)
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder).resolve()
            settings_file = self._write_training_files(names, work)

            # Start from a model that already understands photos, and teach it our rabbits.
            # It is downloaded the first time.
            model = YOLO(self._models_folder / STARTING_MODEL)
            model.train(
                data=settings_file,
                epochs=self._epochs,
                imgsz=PHOTO_WIDTH,
                device="mps",  # the Mac's graphics chip
                cache="ram",  # keep the small photos in memory, which is quicker
                amp=False,  # a speed-up meant for other graphics cards
                val=False,  # we do our own testing, on photos it has never seen
                plots=False,
                project=work,
                name="run",
            )

            # Use the model from the end of training, in the format the Pi can run.
            trained = YOLO(work / "run" / "weights" / "last.pt")
            exported = trained.export(
                format="onnx",
                imgsz=MODEL_SIZE,
                device="cpu",
                simplify=False,
                nms=False,  # gives one row per possible rabbit, which YoloDetector reads
            )
            shutil.copy(exported, save_to)

    def _write_training_files(self, names: list[str], work: Path) -> Path:
        """Copy the photos and labels into the layout YOLO expects."""
        images, labels = work / "images", work / "labels"
        images.mkdir()
        labels.mkdir()
        for name in names:
            image = self._dataset.load_image(name)
            small = shrink(image, PHOTO_WIDTH, PHOTO_WIDTH)
            Image.fromarray(small).save(images / f"{name}.png")

            # One line for each rabbit. No lines means there are no rabbits to find.
            label = self._dataset.load_label(name)
            boxes = (label.axel_box, label.ruby_box)  # the same order as RABBIT_NAMES
            lines = [
                _yolo_line(number, box, *image.shape)
                for number, box in enumerate(boxes)
                if box is not None
            ]
            (labels / f"{name}.txt").write_text("\n".join(lines))

        settings_file = work / "data.yaml"
        # YOLO insists on "val" photos. We don't use its scores, so these are the same ones.
        settings = {
            "path": str(work),
            "train": "images",
            "val": "images",
            "names": dict(enumerate(RABBIT_NAMES)),
        }
        settings_file.write_text(json.dumps(settings))  # JSON is also valid YAML
        return settings_file


def _load_yolo(models_folder: Path):
    """Load the YOLO library with its usage statistics turned off.

    It decides whether it's online as it loads, so this has to happen before the import.
    That's why the import isn't at the top of the file.
    """
    os.environ["YOLO_OFFLINE"] = "true"  # stops it sending anything
    os.environ["YOLO_AUTOINSTALL"] = "false"  # stops it installing extra libraries
    # Keep its settings in our models folder, not elsewhere on the Mac.
    config_folder = models_folder / "yolo_settings"
    config_folder.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_folder)

    from ultralytics import YOLO, settings

    settings.update({"sync": False})
    return YOLO


def _yolo_line(number: int, box: Box, photo_height: int, photo_width: int) -> str:
    """YOLO wants the middle and size of a box, as fractions of the photo."""
    right = min(box.left + box.width, photo_width)
    bottom = min(box.top + box.height, photo_height)
    middle_x = (box.left + right) / 2 / photo_width
    middle_y = (box.top + bottom) / 2 / photo_height
    width = (right - box.left) / photo_width
    height = (bottom - box.top) / photo_height
    return f"{number} {middle_x:.6f} {middle_y:.6f} {width:.6f} {height:.6f}"
