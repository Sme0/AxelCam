"""Chooses which photos to train on, and which to hold back for testing."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from dataset.dataset import Dataset


@dataclass(frozen=True)
class Period:
    start: datetime
    end: datetime

    def __post_init__(self):
        if self.start >= self.end:
            raise ValueError(f"A test period must start before it ends: {self}")


@dataclass(frozen=True)
class Split:
    train_names: list[str]
    test_names: list[str]


def split_by_time(dataset: Dataset, test_periods: list[Period], gap: timedelta) -> Split:
    """Hold back every labelled photo taken in the test periods.

    Photos taken minutes apart look almost the same. Picking test photos at random would
    let the model see near-copies of them in training, and make it look better than it is.
    For the same reason, photos within `gap` of a test period aren't used at all.
    """
    train_names, test_names = [], []
    for name in dataset.image_names():
        if dataset.load_label(name) is None:
            continue
        taken_at = dataset.taken_at(name)
        if any(period.start <= taken_at < period.end for period in test_periods):
            test_names.append(name)
        elif not any(
            period.start - gap <= taken_at < period.end + gap for period in test_periods
        ):
            train_names.append(name)
    if not train_names or not test_names:
        raise ValueError("There must be labelled photos both inside and outside the test periods")
    return Split(train_names, test_names)
