"""Finds the rabbits with a trained YOLO model.

It only needs onnxruntime, which is small enough for the Pi. The much bigger
training libraries are only used in train/yolo_trainer.py, on the Mac.
"""

import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import onnxruntime
from PIL import Image

from dataset.dataset import Box
from detector.base import FoundRabbit, RabbitDetector

# YOLO knows the rabbits by number: Axel is 0 and Ruby is 1.
# A model has to be retrained if this order changes.
RABBIT_NAMES = ("axel", "ruby")

PADDING_GREY = 114  # the shade YOLO uses to fill empty space when training

# The Pi's onnxruntime registers its own parts twice, and prints this for each one.
# \1 means the second place must be the same as the first, so it's only a harmless repeat.
REPEAT_MESSAGE = re.compile(
    rb"Schema error: Trying to register schema with name [^\n]*? from file (\S+ line \d+), "
    rb"but it is already registered from file \1\s*\n"
)


class YoloDetector(RabbitDetector):
    def __init__(self, model_path: Path | str, min_confidence: float):
        with _hide_repeat_messages():
            self._model = onnxruntime.InferenceSession(
                str(model_path), providers=["CPUExecutionProvider"]
            )
        self._min_confidence = min_confidence
        # The model only accepts one picture size, which is saved inside its file.
        model_input = self._model.get_inputs()[0]
        self._input_name = model_input.name
        _, _, self._height, self._width = model_input.shape
        # Without this check, the wrong kind of file would just never find any rabbits.
        if self._model.get_outputs()[0].shape[-1] != 6:
            raise ValueError(f"{model_path} doesn't give 6 numbers for each possible rabbit")

    def find_rabbits(self, image: np.ndarray) -> list[FoundRabbit]:
        # 1. Shrink the photo, then centre it on a grey background of the right size.
        small = shrink(image, self._width, self._height)
        small_height, small_width = small.shape
        left = (self._width - small_width) // 2
        top = (self._height - small_height) // 2
        padded = np.full((self._height, self._width), PADDING_GREY, dtype=np.uint8)
        padded[top : top + small_height, left : left + small_width] = small

        # 2. YOLO expects red, green and blue, from 0 to 1. Ours is black and white,
        #    so all three are the same.
        colours = np.stack([padded] * 3).astype(np.float32) / 255
        one_photo = colours[np.newaxis]  # the model takes a list of photos

        # 3. Each row of the answer is a possible rabbit:
        #    left, top, right, bottom, confidence, rabbit number
        rows = self._model.run(None, {self._input_name: one_photo})[0][0]

        # 4. There is only one of each rabbit, so keep the most confident row for each.
        found = []
        for number, name in enumerate(RABBIT_NAMES):
            matches = rows[(rows[:, 5] == number) & (rows[:, 4] >= self._min_confidence)]
            if len(matches) == 0:
                continue
            best = matches[matches[:, 4].argmax()]
            # Undo the padding and shrinking, to get pixels in the original photo.
            corners = (best[:4] - [left, top, left, top]) * (image.shape[1] / small_width)
            box = _box_inside(corners, image)
            if box is not None:
                found.append(FoundRabbit(name, box, float(best[4])))
        return found


def shrink(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Shrink a photo to fit inside this size, without stretching it.

    Training uses this too, so the model sees photos prepared in the same way.
    """
    scale = min(width / image.shape[1], height / image.shape[0])
    size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
    return np.array(Image.fromarray(image).resize(size, Image.Resampling.BILINEAR))


def _box_inside(corners: np.ndarray, image: np.ndarray) -> Box | None:
    """Turn corners into a Box, cutting off anything outside the photo."""
    height, width = image.shape
    left, right = (int(round(x)) for x in np.clip(corners[[0, 2]], 0, width))
    top, bottom = (int(round(y)) for y in np.clip(corners[[1, 3]], 0, height))
    if right <= left or bottom <= top:
        return None
    return Box(left, top, right - left, bottom - top)


@contextmanager
def _hide_repeat_messages():
    """Hide onnxruntime's harmless repeat messages, but still show anything else.

    They don't come from Python, so the only way to catch them is to send the terminal's
    error output (number 2) to a temporary file, then print what's left afterwards.
    """
    sys.stderr.flush()
    terminal = os.dup(2)
    with tempfile.TemporaryFile() as messages:
        os.dup2(messages.fileno(), 2)
        try:
            yield
        finally:  # even if loading the model fails
            sys.stderr.flush()
            os.dup2(terminal, 2)
            os.close(terminal)
            messages.seek(0)
            os.write(2, REPEAT_MESSAGE.sub(b"", messages.read()))
