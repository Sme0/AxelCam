"""Run the labelling page on the Pi: python3 -m label.run"""

import socket
import tomllib
from pathlib import Path

from dataset.dataset import Dataset
from detector.base import RabbitDetector
from label.server import make_server

PROJECT = Path(__file__).resolve().parent.parent


def main() -> None:
    settings = tomllib.loads((PROJECT / "settings.toml").read_text())
    label_settings = settings["label"]
    detector = _load_detector(label_settings.pop("suggestion_model"), settings["detector"])
    server = make_server(Dataset(PROJECT / "training_data"), **label_settings, detector=detector)
    name = socket.gethostname().removesuffix(".local")
    print(f"Labelling page: http://{name}.local:{server.server_port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped")


def _load_detector(model: str, detector_settings: dict) -> RabbitDetector | None:
    """The model that suggests boxes, or None if there isn't one."""
    model_path = PROJECT / model
    if not model_path.is_file():
        print(f"No boxes will be suggested, because there is no model at {model_path}")
        return None
    # Imported here so the page still works without a model or onnxruntime.
    try:
        from detector.yolo_detector import YoloDetector
    except ModuleNotFoundError as error:
        print(f"No boxes will be suggested, because {error.name} isn't installed")
        return None
    return YoloDetector(model_path, **detector_settings)


if __name__ == "__main__":
    main()
