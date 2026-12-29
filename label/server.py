"""Serves the labelling page to browsers on the home Wi-Fi."""

import ipaddress
import json
import socket
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from dataset.dataset import Box, Dataset, Label
from detector.base import RabbitDetector
from label.photo_list import around, spaced_out

PAGE = Path(__file__).with_name("page.html")


def make_server(
    dataset: Dataset,
    photos_per_batch: int,
    minutes_between_photos: float,
    nearby_minutes: float,
    copy_within_minutes: float,
    port: int,
    detector: RabbitDetector | None = None,  # None means no boxes are suggested
) -> ThreadingHTTPServer:
    gap = timedelta(minutes=minutes_between_photos)
    nearby = timedelta(minutes=nearby_minutes)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if not self._is_our_address():
                return
            url = urlsplit(self.path)
            try:
                if url.path == "/":
                    self._reply(200, "text/html; charset=utf-8", PAGE.read_bytes())
                elif url.path == "/photos":
                    middle = parse_qs(url.query).get("around")
                    if middle:
                        names = around(dataset, middle[0], nearby)
                    else:
                        names = spaced_out(dataset, gap)
                    photos = [_photo_details(dataset, name) for name in names]
                    self._json(200, {
                        "photos_per_batch": photos_per_batch,
                        "copy_within_minutes": copy_within_minutes,
                        "photos": photos,
                    })
                elif url.path.startswith("/suggestion/"):
                    name = url.path.removeprefix("/suggestion/")
                    dataset.taken_at(name)  # an error unless it's a real photo name
                    self._json(200, _suggested_boxes(dataset, detector, name))
                elif url.path.startswith("/image/"):
                    name = url.path.removeprefix("/image/")
                    dataset.taken_at(name)  # an error unless it's a real photo name
                    self._reply(200, "image/jpeg", _jpeg(dataset, name))
                else:
                    self._json(404, {"error": "Not found"})
            except (ValueError, FileNotFoundError) as error:
                self._json(404, {"error": str(error)})

        def do_POST(self):
            if not self._is_our_address():
                return
            if self.path != "/labels" or self.headers.get("Content-Type") != "application/json":
                self._json(404, {"error": "Not found"})
                return
            try:
                values = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                # Check every label before saving any of them.
                labels = {name: _label(value) for name, value in values.items()}
                for name, label in labels.items():
                    dataset.taken_at(name)
                    if label is None:
                        dataset.delete_label(name)
                    else:
                        dataset.save_label(name, label)
            except (ValueError, KeyError, TypeError, OSError) as error:
                self._json(400, {"error": str(error)})
                return
            self._json(200, {"saved": len(labels)})

        def _is_our_address(self) -> bool:
            """Stops other websites open in the browser from reaching the photos."""
            host = self.headers.get("Host", "").split(":")[0].lower()
            if host in _our_names() or _is_ip_address(host):
                return True
            self._json(403, {"error": "Forbidden"})
            return False

        def _json(self, code: int, value: dict) -> None:
            self._reply(code, "application/json", json.dumps(value).encode())

        def _reply(self, code: int, kind: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass  # don't print a line for every photo shown

    return ThreadingHTTPServer(("", port), Handler)


def _our_names() -> tuple[str, ...]:
    name = socket.gethostname().lower().removesuffix(".local")
    return ("localhost", name, f"{name}.local")


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _photo_details(dataset: Dataset, name: str) -> dict:
    label = dataset.load_label(name)
    return {
        "name": name,
        "taken_at": dataset.taken_at(name).isoformat(),
        "posture": label.posture if label else None,
        "axel_box": _box_values(label.axel_box) if label else None,
        "ruby_box": _box_values(label.ruby_box) if label else None,
    }


def _suggested_boxes(dataset: Dataset, detector: RabbitDetector | None, name: str) -> dict:
    """The boxes a model would draw. Only sent to the page, never saved as a label."""
    boxes = {"axel_box": None, "ruby_box": None}
    if detector is not None:
        for rabbit in detector.find_rabbits(dataset.load_image(name)):
            boxes[f"{rabbit.name}_box"] = _box_values(rabbit.box)
    return boxes


def _box_values(box: Box | None) -> list[int] | None:
    return None if box is None else [box.left, box.top, box.width, box.height]


def _label(value: dict | None) -> Label | None:
    if value is None:
        return None
    return Label(
        posture=value["posture"],
        axel_box=Box(*value["axel_box"]) if value["axel_box"] else None,
        ruby_box=Box(*value["ruby_box"]) if value["ruby_box"] else None,
    )


def _jpeg(dataset: Dataset, name: str) -> bytes:
    output = BytesIO()
    Image.fromarray(dataset.load_image(name)).save(output, "JPEG", quality=90)
    return output.getvalue()
