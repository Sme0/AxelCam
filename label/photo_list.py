"""Chooses which photos the labelling page shows."""

from datetime import timedelta

from dataset.dataset import Dataset


def spaced_out(dataset: Dataset, gap: timedelta) -> list[str]:
    """Photos at least this far apart, so you don't see near-identical ones."""
    chosen = []
    next_time = None
    for name in dataset.image_names():
        taken_at = dataset.taken_at(name)
        if next_time is None or taken_at >= next_time:
            chosen.append(name)
            next_time = taken_at + gap
    return chosen


def around(dataset: Dataset, middle: str, nearby: timedelta) -> list[str]:
    """Every photo within this long before or after one photo."""
    middle_time = dataset.taken_at(middle)
    return [
        name
        for name in dataset.image_names()
        if abs(dataset.taken_at(name) - middle_time) <= nearby
    ]
