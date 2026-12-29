"""Compares the boxes a detector finds with the boxes Sam drew."""

from collections import Counter
from dataclasses import dataclass

from dataset.dataset import Box, Label
from detector.base import FoundRabbit

# Overlap is 1 when two boxes match exactly and 0 when they don't touch.
GOOD_OVERLAP = 0.7  # close enough that the box wouldn't need redrawing
FOUND_OVERLAP = 0.5  # the right rabbit, even if the box is a bit off


@dataclass(frozen=True)
class PhotoScore:
    name: str
    label: Label
    found: list[FoundRabbit]
    mistakes: list[str]  # empty if nothing needs correcting


def score_photo(name: str, label: Label, found: list[FoundRabbit]) -> PhotoScore:
    drawn_boxes = {"axel": label.axel_box, "ruby": label.ruby_box}
    found_boxes = {rabbit.name: rabbit.box for rabbit in found}
    mistakes = []
    for rabbit, other in (("axel", "ruby"), ("ruby", "axel")):
        drawn_box, found_box = drawn_boxes[rabbit], found_boxes.get(rabbit)
        if found_box is None:
            if drawn_box is not None:
                mistakes.append(f"{rabbit} missed")
            continue
        own_overlap = overlap(found_box, drawn_box)
        other_overlap = overlap(found_box, drawn_boxes[other])
        if other_overlap >= FOUND_OVERLAP and other_overlap > own_overlap:
            mistakes.append(f"{other} called {rabbit}")
        elif drawn_box is None:
            mistakes.append(f"{rabbit} found but not labelled")
        elif own_overlap < GOOD_OVERLAP:
            mistakes.append(f"{rabbit} box needs redrawing")
    return PhotoScore(name, label, found, mistakes)


def summary(scores: list[PhotoScore]) -> str:
    """The results as text, ready to print."""
    correct = sum(not score.mistakes for score in scores)
    lines = [f"No box changes needed: {_share(correct, len(scores))}"]
    for posture in ("up", "down"):
        # Looked at separately, because missing Axel when he's down matters most.
        photos = [score for score in scores if score.label.posture == posture]
        found = sum(_axel_found(score) for score in photos)
        lines.append(f"Axel found when {posture}: {_share(found, len(photos))}")
    counts = Counter(mistake for score in scores for mistake in score.mistakes)
    lines.append("Mistakes:" if counts else "Mistakes: none")
    lines += [f"  {mistake}: {count}" for mistake, count in counts.most_common()]
    return "\n".join(lines)


def overlap(first: Box | None, second: Box | None) -> float:
    """The area two boxes share, divided by the area they cover together."""
    if first is None or second is None:
        return 0.0
    width = min(first.left + first.width, second.left + second.width) - max(first.left, second.left)
    height = min(first.top + first.height, second.top + second.height) - max(first.top, second.top)
    if width <= 0 or height <= 0:
        return 0.0
    shared = width * height
    return shared / (first.width * first.height + second.width * second.height - shared)


def _axel_found(score: PhotoScore) -> bool:
    return any(
        rabbit.name == "axel" and overlap(rabbit.box, score.label.axel_box) >= FOUND_OVERLAP
        for rabbit in score.found
    )


def _share(count: int, total: int) -> str:
    return f"{count} of {total} ({count / total:.0%})" if total else "no photos to test"
