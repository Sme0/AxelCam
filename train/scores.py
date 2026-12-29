"""Compares the boxes a detector finds with the boxes Sam drew.

Axel's score comes first and is stricter, because the up/down model only sees what's inside
his box. Ruby only has to be told apart from him, so a box on part of her is fine.
"""

from collections import Counter
from dataclasses import dataclass

from dataset.dataset import Box, Label
from detector.base import FoundRabbit

# Overlap is 1 when two boxes match exactly and 0 when they don't touch.
FOUND_OVERLAP = 0.5  # the box is on the right rabbit
CLOSE_OVERLAP = 0.7  # the box is nearly the same as Sam's. Reported, but not a mistake if it isn't
RUBY_INSIDE = 0.5  # how much of the model's box must be on Ruby. It can cover just part of her


@dataclass(frozen=True)
class PhotoScore:
    name: str
    label: Label
    found: list[FoundRabbit]
    axel_mistakes: list[str]
    ruby_mistakes: list[str]

    @property
    def mistakes(self) -> list[str]:
        return self.axel_mistakes + self.ruby_mistakes


def score_photo(name: str, label: Label, found: list[FoundRabbit]) -> PhotoScore:
    found_boxes = {rabbit.name: rabbit.box for rabbit in found}
    axel_mistakes = _axel_mistakes(label, found_boxes.get("axel"))
    ruby_mistakes = _ruby_mistakes(label, found_boxes.get("ruby"))
    return PhotoScore(name, label, found, axel_mistakes, ruby_mistakes)


def summary(scores: list[PhotoScore]) -> str:
    """The results as text, ready to print."""
    axel_photos = [score for score in scores if score.label.axel_box is not None]
    ruby_photos = [score for score in scores if score.label.ruby_box is not None]
    axel_right = sum(not score.axel_mistakes for score in scores)
    close = sum(_axel_overlap(score) >= CLOSE_OVERLAP for score in axel_photos)
    ruby_found = sum(not score.ruby_mistakes for score in ruby_photos)
    swapped = sum(any(" called " in mistake for mistake in score.mistakes) for score in scores)

    lines = [
        "AXEL",
        f"Right (found, or correctly not found): {_share(axel_right, len(scores))}",
    ]
    for posture in ("up", "down"):
        # Looked at separately, because missing Axel when he's down matters most.
        photos = [score for score in axel_photos if score.label.posture == posture]
        found = sum(_axel_overlap(score) >= FOUND_OVERLAP for score in photos)
        lines.append(f"Found when {posture}: {_share(found, len(photos))}")
    lines += [
        f"Box nearly the same as Sam's: {_share(close, len(axel_photos))}",
        *_counted(mistake for score in scores for mistake in score.axel_mistakes),
        "",
        "RUBY (a box on part of her is fine)",
        f"Found: {_share(ruby_found, len(ruby_photos))}",
        *_counted(mistake for score in scores for mistake in score.ruby_mistakes),
        "",
        f"Photos with their names swapped: {swapped}",
    ]
    return "\n".join(lines)


def overlap(first: Box | None, second: Box | None) -> float:
    """The area two boxes share, divided by the area they cover together."""
    if first is None or second is None:
        return 0.0
    shared = _shared_area(first, second)
    return shared / (_area(first) + _area(second) - shared)


def _axel_mistakes(label: Label, box: Box | None) -> list[str]:
    if box is None:
        return ["axel missed"] if label.axel_box is not None else []
    if overlap(box, label.axel_box) >= FOUND_OVERLAP:
        return []
    if overlap(box, label.ruby_box) >= FOUND_OVERLAP:
        return ["ruby called axel"]
    if label.axel_box is None:
        return ["axel found but not labelled"]
    return ["axel box in the wrong place"]


def _ruby_mistakes(label: Label, box: Box | None) -> list[str]:
    if box is None:
        return ["ruby missed"] if label.ruby_box is not None else []
    if label.ruby_box is not None and _shared_area(box, label.ruby_box) >= RUBY_INSIDE * _area(box):
        return []
    if overlap(box, label.axel_box) >= FOUND_OVERLAP:
        return ["axel called ruby"]
    # Sam leaves her out when she's barely visible, so finding her anyway isn't a mistake.
    return ["ruby box in the wrong place"] if label.ruby_box is not None else []


def _axel_overlap(score: PhotoScore) -> float:
    boxes = [rabbit.box for rabbit in score.found if rabbit.name == "axel"]
    return overlap(boxes[0], score.label.axel_box) if boxes else 0.0


def _area(box: Box) -> int:
    return box.width * box.height


def _shared_area(first: Box, second: Box) -> int:
    width = min(first.left + first.width, second.left + second.width) - max(first.left, second.left)
    height = min(first.top + first.height, second.top + second.height) - max(first.top, second.top)
    return max(width, 0) * max(height, 0)


def _counted(mistakes) -> list[str]:
    return [f"  {mistake}: {count}" for mistake, count in Counter(mistakes).most_common()]


def _share(count: int, total: int) -> str:
    return f"{count} of {total} ({count / total:.0%})" if total else "no photos to test"
