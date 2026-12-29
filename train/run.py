"""Train the rabbit detector on the Mac, then test it: python3 -m train.run

Each run gets its own folder in models/, so an older model is never overwritten.
"""

import tomllib
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw

from dataset.dataset import Box, Dataset
from detector.yolo_detector import YoloDetector
from train.scores import PhotoScore, score_photo, summary
from train.split import Period, split_by_time
from train.yolo_trainer import YoloTrainer

PROJECT = Path(__file__).resolve().parent.parent
MODELS = PROJECT / "models"


def main() -> None:
    settings = tomllib.loads((PROJECT / "settings.toml").read_text())
    train_settings = settings["train"]
    dataset = Dataset(PROJECT / "training_data")

    # 1. Hold some photos back for testing.
    periods = [Period(**period) for period in train_settings["test_periods"]]
    split = split_by_time(dataset, periods, timedelta(minutes=train_settings["gap_minutes"]))
    print(f"Training on {len(split.train_names)} photos, testing on {len(split.test_names)}")

    # 2. Train on the rest.
    folder = MODELS / f"{datetime.now():%Y-%m-%d_%H-%M-%S}"
    folder.mkdir(parents=True)
    model_path = folder / "rabbits.onnx"
    YoloTrainer(dataset, MODELS, train_settings["epochs"]).train(split.train_names, model_path)

    # 3. Test the saved model in the same way the Pi will use it.
    detector = YoloDetector(model_path, **settings["detector"])
    scores = [
        score_photo(name, dataset.load_label(name), detector.find_rabbits(dataset.load_image(name)))
        for name in split.test_names
    ]
    results = (
        f"Trained on {len(split.train_names)} photos, tested on {len(split.test_names)}\n"
        + summary(scores)
    )
    (folder / "results.txt").write_text(results + "\n")

    # 4. Save a picture of every mistake, to look through.
    mistakes = folder / "mistakes"
    mistakes.mkdir()
    for score in scores:
        if score.mistakes:
            _draw(dataset, score).save(mistakes / f"{score.name}.jpg")

    print(f"\n{results}\n\nSaved in {folder}")


def _draw(dataset: Dataset, score: PhotoScore) -> Image.Image:
    """The photo with Sam's boxes in green and the model's in red."""
    picture = Image.fromarray(dataset.load_image(score.name)).convert("RGB")
    draw = ImageDraw.Draw(picture)
    for name, box in (("axel", score.label.axel_box), ("ruby", score.label.ruby_box)):
        if box is not None:
            _draw_box(draw, box, f"Sam: {name}", "lime", text_below=False)
    for rabbit in score.found:
        text = f"Model: {rabbit.name} {rabbit.confidence:.0%}"
        _draw_box(draw, rabbit.box, text, "red", text_below=True)
    draw.text((20, 20), ", ".join(score.mistakes), fill="yellow", font_size=48)
    return picture


def _draw_box(draw: ImageDraw.ImageDraw, box: Box, text: str, colour: str, text_below: bool) -> None:
    bottom = box.top + box.height
    draw.rectangle((box.left, box.top, box.left + box.width, bottom), outline=colour, width=5)
    draw.text((box.left, bottom + 5 if text_below else box.top - 42), text, fill=colour, font_size=34)


if __name__ == "__main__":
    main()
