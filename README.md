# AxelCam

A Raspberry Pi camera that watches Axel's pen, to work out whether he is sitting up or needs picking up.

Axel is a small, dark grey rabbit. Ruby, who is larger and white, comes and goes, and only Axel counts. AxelCam is an extra pair of eyes, not a replacement for checking on him.

## How it works

1. **Collect:** the Pi saves a black and white photo of the pen every 2 minutes.
2. **Label:** you mark each photo as `up`, `down` or `unclear` on a web page, and check or draw a box around each rabbit. A model suggests the boxes.
3. **Train:** the Mac learns from the labelled photos.
4. **Monitor:** the Pi uses the trained model to work out how Axel is doing.

Everything stays on the Pi and the Mac. Photos never go to a cloud service, and aren't in git.

**So far:** collecting, labelling and training a model to find the rabbits work. Working out his posture, monitoring, the viewing website and alerts aren't built yet. See [PLAN.md](PLAN.md) for the full plan and design decisions.

## Commands

Run the Python commands from the project folder.

### Connect and update

| Command | Where | What it does |
|---|---|---|
| `ssh pi5` | Mac | Connects to the Pi |
| `git pull` | Pi | Gets the latest code from GitHub |

### Collect photos

| Command | Where | What it does |
|---|---|---|
| `nohup python3 -u -m collect.run >> collect.log 2>&1 &` | Pi | Saves a photo every 2 minutes, and keeps going after you close `ssh` |
| `pgrep -af collect.run` | Pi | Shows whether it's running. No output means it isn't |
| `tail collect.log` | Pi | Shows the latest messages, including any error that stopped it |
| `pkill -INT -f collect.run` | Pi | Stops it, the same as pressing Ctrl+C. Works from a new `ssh` session |
| `python3 -m collect.run --once` | Pi | Saves one photo and exits |

Only one collector can run at a time, because they share the camera. Stop it before using `--once` or starting it again. It doesn't restart by itself if the Pi turns off.

### Label photos

| Command | Where | What it does |
|---|---|---|
| `python3 -m label.run` | Pi | Starts the labelling page. Press Ctrl+C to stop |

Then open <http://pi5.local:8001> on the Mac, on the home Wi-Fi. The controls are shown on the page. It can run at the same time as collecting, in a second terminal window.

### Copy photos and labels to the Mac

| Command | Where | What it does |
|---|---|---|
| `rsync -a pi5:AxelCam/training_data/ training_data/` | Mac | Copies anything new or changed from the Pi, for training and as a backup |

It never deletes anything, so a label you clear on the Pi stays on the Mac. If it's interrupted, run it again. Only label on the Pi, because the copy goes one way. The command assumes the project is in `~/AxelCam` on the Pi.

### Train the rabbit detector

| Command | Where | What it does |
|---|---|---|
| `.venv/bin/python -m train.run` | Mac | Trains on the labelled photos, tests the model, and prints the results |

Copy the latest photos and labels to the Mac first. Each run makes a new folder in `models/`, with the model, `results.txt` and a picture of every mistake (your boxes in green, the model's in red).

### Use a new model for the suggested boxes

| Command | Where | What it does |
|---|---|---|
| `rsync -a models/2026-12-29_10-59-56 pi5:AxelCam/models/` | Mac | Copies a model to the Pi. Change the date to the one you want |

Then set `suggestion_model` in `settings.toml` to that model, and restart the labelling page.

### Check on the Pi

| Command | Where | What it does |
|---|---|---|
| `ls training_data/images \| wc -l` | Pi | Counts the photos |
| `ls training_data/labels \| wc -l` | Pi | Counts the labels |
| `df -h .` | Pi | Shows how much storage is left |

### First-time setup

| Command | Where | What it does |
|---|---|---|
| `sudo apt install python3-picamera2` | Pi | Installs the camera library, if it isn't there already |
| `sudo apt install python3-onnxruntime` | Pi | Installs what runs the model that suggests boxes |
| `python3 -m venv .venv` | Mac | Creates a Python environment for the project |
| `.venv/bin/pip install -r requirements-train.txt` | Mac | Installs the libraries into it, including the big ones for training |

Needs Python 3.11 or newer.

## Settings

Change these in `settings.toml`, then restart the program.

| Setting | What it does |
|---|---|
| `lens_position` | Focus: 1 / distance in metres, so 0.5 is 2 metres away |
| `seconds_between_photos` | Time between photos when collecting |
| `min_free_gb` | Stops saving photos when there is less storage left than this |
| `photos_per_batch` | How many photos the labelling page shows at once, including the photo before |
| `minutes_between_photos` | Minimum gap between photos on the labelling page, to skip near-identical ones |
| `nearby_minutes` | **Show nearby** shows photos up to this long before and after the one you pick |
| `copy_within_minutes` | `C` only copies if the photo before was taken at most this long earlier |
| `port` | The number at the end of the labelling page's address |
| `suggestion_model` | The model that suggests boxes on the labelling page. `""` turns it off |
| `min_confidence` | Ignores rabbits the model is less sure about than this, from 0 to 1 |
| `epochs` | How many times training goes through all the photos |
| `gap_minutes` | Leaves out photos this close to a test period, because they look the same |
| `test_periods` | Photos taken in these times (UTC) are only used for testing |

## Folders

| Folder | What's in it |
|---|---|
| `camera/` | Taking photos |
| `collect/` | Saving photos on a timer |
| `dataset/` | Saving and loading photos and labels |
| `label/` | The labelling page |
| `detector/` | Finding the rabbits in a photo |
| `train/` | Training and testing the model |
| `models/` | The trained models (not in git) |
| `training_data/` | The photos and labels (not in git) |
