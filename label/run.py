"""Run the labelling page on the Pi: python3 -m label.run"""

import socket
import tomllib
from pathlib import Path

from dataset.dataset import Dataset
from label.server import make_server

PROJECT = Path(__file__).resolve().parent.parent


def main() -> None:
    settings = tomllib.loads((PROJECT / "settings.toml").read_text())
    server = make_server(Dataset(PROJECT / "training_data"), **settings["label"])
    name = socket.gethostname().removesuffix(".local")
    print(f"Labelling page: http://{name}.local:{server.server_port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped")


if __name__ == "__main__":
    main()
