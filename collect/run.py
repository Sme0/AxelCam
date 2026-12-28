"""Collect training images on the Pi: python3 -m collect.run

Add --once to take a single photo and exit.
"""

import argparse
import tomllib
from pathlib import Path

from camera.pi_camera import PiCamera
from collect.collector import Collector
from dataset.dataset import Dataset

PROJECT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect training images on the Pi.")
    parser.add_argument("--once", action="store_true", help="take a single photo and exit")
    args = parser.parse_args()

    settings = tomllib.loads((PROJECT / "settings.toml").read_text())
    # The names in settings.toml match the arguments, so a misspelt one is an error.
    camera = PiCamera(**settings["camera"])
    collector = Collector(camera, Dataset(PROJECT / "training_data"), **settings["collect"])
    if args.once:
        collector.run_once()
        return
    print("Collecting photos. Press Ctrl+C to stop.")
    try:
        collector.run()
    except KeyboardInterrupt:
        print("Stopped")


if __name__ == "__main__":
    main()
