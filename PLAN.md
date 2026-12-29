# AxelCam plan

Watch Axel's pen and work out whether he is sitting up or needs picking up.

**First goal:** a position classifier we trust. Alerts are designed after that.

AxelCam is an extra pair of eyes, not a replacement for checking on him.

## Sam's decisions

**How we work**

1. **Sam approves every code decision before it is written.** Agreeing to a plan or structure is not permission to start coding.
2. **All coding happens on the Mac.** Code gets to the Pi through the private GitHub repo (`Sme0/AxelCam`): push from the Mac, pull on the Pi.
3. **Nothing is copied to, run on or changed on the Pi unless Sam says so.**

**How the code is structured**

1. **Camera code is hidden behind a function.** The rest of the code asks for a photo and never deals with the input device.
2. **Training images can be added freely at any time.**
3. **Training is its own set of rerunnable code,** so it can be repeated as images are added.
4. **The final system is separate code** that uses the same camera code.

**What it does**

1. Images are always black and white.
2. Any lying down counts as `DOWN`. 30 seconds is the absolute minimum before it is confirmed.
3. Sam labels the postures, not AI, with a tool that makes it quick.
4. The classifier comes first. Alerts are discussed afterwards.
5. A viewing website on home Wi-Fi, with access from anywhere if it isn't too complex. It is built after the model is trained.
6. Photos are labelled on a page that shows them in batches. Sam clicks the ones where Axel is down. Batches are small enough that each photo is big enough to see him.
7. Collecting photos needs nothing from Sam while it runs: no watching, and no button to press when Axel falls.

**Everything else in this plan is a proposal** until Sam approves it. No code has been approved yet.

## States

| State | Meaning |
|---|---|
| `UP` | Axel is visible and sitting, standing or moving normally |
| `DOWN` | Axel is lying down in any way, usually on his side |
| `UNCLEAR` | Axel can't be seen, is blocked, or the model isn't confident |

- Only Axel counts. Ruby lying down must never produce `DOWN`.
- Axel can't leave the pen, so a long `UNCLEAR` is a problem in itself (he's hidden, being held, or the camera has moved). It is shown clearly and never treated as "he's fine".

## What we're working with

**Pen:** about 2 x 3 m, camera fixed to the side about 2 m up, whole pen in view.

**Rabbits:** Axel is a small, dark grey dwarf and always in the pen. Ruby is larger, white, and comes and goes.

**Pi (`ssh pi5`, checked 2026-12-25):**

- Pi 5, 8 GB RAM, 64-bit Debian 13 (trixie), Python 3.13
- 49 GB free on the microSD card
- Camera Module 3 NoIR, standard lens (`imx708_noir`), detected; `picamera2` installed
- SSH key login works; 42 °C with no throttling

**IR lamp:** 850 nm, powered separately and not controlled by the Pi.

**Training machine:** the Mac (M3 Pro, 18 GB).

## How it works

```
camera -> greyscale frame -> find Axel -> crop -> upright or down? -> smooth over time -> state
```

1. **Capture** a 2304 x 1296 greyscale frame about once a second.
2. **Find the rabbits** with a small object detector that knows `axel` and `ruby`.
3. **Classify the crop** of Axel as upright or down, with a small image classifier.
4. **Smooth** over several frames so one odd frame can't change the state.

**Why two steps?** Axel is small in a wide view. Shrinking the whole frame to a normal classifier size would leave him only a few pixels tall. Finding him first lets us judge his posture from a sharp crop, and keeps Ruby out of the decision.

Everything runs on the Pi. No images go to a cloud service.

### Image consistency

- Always greyscale, day and night.
- Focus locked once the camera is mounted, checked in both daylight and IR light.
- Auto-exposure stays on, with a limit on exposure time to reduce blur.
- Greyscale doesn't remove shadows or brightness changes, so training needs both day and night images.

## Phase 1: Mount and capture

- [ ] Mount the camera firmly. If it moves later, we may need more training images.
- [ ] Position the lamp to avoid glare and dark corners, with cables out of chewing range.
- [ ] Set and lock focus; compare day and night test shots.
- [x] Build image collection:
  - saves one photo every 2 minutes, set in `settings.toml`
  - stops saving before the card fills up
- [ ] Start collection automatically with `systemd` once the camera is mounted.

Always pick him up as normal; never leave him down for a photo.

**Storage:** about 17,000 photos a day, an estimated 3 to 7 GB. The Pi would fill up in 1 to 2 weeks, so photos need copying to the Mac and clearing off regularly.

**Done when:** it runs for 24 hours unattended with clear day and night images.

## Phase 2: Label

You decide every posture label. The tool never suggests one.

- [x] Build the labelling page:
  - shows photos in small batches, big enough to see Axel in each one
  - boxes and up, down or unclear are all done on the same page
  - the controls are always shown on the page
- [x] Copy photos and labels to the Mac, for training and as a backup: one `rsync` command, in the README.
- [ ] Skip near-identical frames so you aren't labelling the same picture repeatedly.

**First target (a starting guess, adjusted by results):**

- 300+ `up` images across the pen, day and night
- 300+ `down` images from at least 20 separate falls, day and night
- 100+ images with Ruby, including her lying down and close to Axel
- 100+ empty, blocked or unclear images

Separate falls matter more than the image count: 300 frames of one fall teach the model very little.

## Phase 3: Train and test

- [x] Build training and testing for the rabbit detector.
- [x] Suggest boxes on the labelling page with the first detector.
- [ ] Retrain the detector with more days of photos.
- [ ] Train the posture classifier on the Mac, once there are more `down` photos.
- [ ] Hold back whole falls and whole days for testing. Randomly splitting frames would put near-identical images in both sets and make the results look better than they are.
- [ ] Review every mistake by eye, then collect more of whatever it gets wrong.
- [ ] Export to a Pi-friendly format (ONNX first) and measure real speed and temperature.

**Targets on held-back data:**

| Measure | Target |
|---|---|
| Falls detected | All of them, across at least 10 held-back falls |
| Time to confirm `DOWN` | Within 60 seconds of him going down |
| False `DOWN` | No more than 1 a day |
| Ruby mistaken for Axel being down | None |
| Speed on the Pi | At least 1 frame a second |

A missed fall is worse than a false one, so thresholds lean towards `DOWN`.

## Phase 4: Run live, without alerts

- [ ] Run the classifier on the Pi as a service that restarts itself after a crash.
- [ ] Confirm `DOWN` after **45 seconds** (adjustable, never below 30). Brief `UNCLEAR` frames don't reset the timer; clear `UP` frames do.
- [ ] Build the viewing website: live view, current state, time in that state, and history with snapshots.
- [ ] Add a "that's wrong" button that sends the frame back for labelling.
- [ ] Show a clear fault if frames stop arriving, so a frozen picture never looks like "up".

**Done when:** it meets the targets for a full week of normal life.

## Phase 5: Alerts (to discuss)

To decide: phone notification, sound or lights; who gets them; how often they repeat; and whether you can acknowledge one. We also need alerts for a long `UNCLEAR`, and for the Pi itself going offline, which has to be detected by something other than the Pi.

## Access away from home

The page starts on home Wi-Fi only. Tailscale is the likely option for remote access: a private connection between your devices and the Pi, with little setup. We won't open a router port, because that would expose the camera to the internet.

## Folder structure (approved)

```
AxelCam/
  camera/        taking photos
  dataset/       saving and loading training images and labels
  collect/       takes a photo every 2 minutes   runs on the Pi
  label/         the labelling page              runs on the Pi, opened on the Mac
  detector/      finds the rabbits in a photo    used on the Mac and the Pi
  train/         train and test, rerunnable      runs on the Mac
  monitor/       works out if he's up or down    runs on the Pi
  website/       the viewing website, later      runs on the Pi, opened on a phone
  training_data/ photos, labels and fall times   not in git
  models/        trained models                  not in git
```

- `collect`, `label`, `train` and `monitor` are the parts you run. They use `camera`, `dataset` and `detector`, and never depend on each other.
- **There are two separate pages.** The labelling page is for marking photos and comes next. The viewing website is for checking on Axel, and is built once the model is trained.
- **Adding images later:** add images, label them, then rerun training and testing.

The files inside each folder, libraries, storage format and settings are still to be decided, one at a time.

## Camera design (approved)

```
camera/
  base.py            Camera (abstract class) and Photo
  pi_camera.py       PiCamera: the real camera on the Pi
  folder_camera.py   FolderCamera: reads saved images from a folder
```

Every camera has the same three functions:

| Function | What it does |
|---|---|
| `start()` | Turns the camera on and gets it ready, including locking the focus on the Pi |
| `take_photo()` | Returns a `Photo` |
| `stop()` | Turns the camera off |

A `Photo` has `image` (black and white, as a NumPy array) and `taken_at` (date and time).

- `collect` and `monitor` are given a `Camera` and don't know which kind it is.
- The Pi-only library is used only in `pi_camera.py`, so the Mac never needs it.
- `take_photo()` reports an error if the camera isn't started or stops responding. It never returns an old photo.
- `FolderCamera` lets us test on the Mac. `PiCamera` is only tested on the Pi when Sam says so.

## Image and label storage (approved)

```
training_data/
  images/
    2026-12-25_20-14-03-512.jpg     named by when it was taken (UTC)
  labels/
    2026-12-25_20-14-03-512.json    Sam's label for that image
```

A label file:

```json
{
  "posture": "down",
  "axel_box": [812, 540, 210, 160],
  "ruby_box": null
}
```

- `posture` is Axel's: `up`, `down` or `unclear`. Sam always chooses it. `unclear` includes Axel not being visible.
- `axel_box` and `ruby_box` are left, top, width and height in pixels, or `null` if that rabbit can't be seen.
- An image without a label file hasn't been labelled yet.
- Images and labels are kept apart, so saving or copying images can never overwrite labels.
- `training_data/` isn't in git, and labels are made on the Pi's SD card, so they need copying to the Mac regularly.

## Dataset design (approved)

`Dataset` in `dataset/dataset.py` is the only code that reads or writes files in `training_data/` (the repository pattern).

| Function | What it does |
|---|---|
| `add_photo(photo)` | Saves a `Photo` from any camera and returns its name. Never overwrites |
| `image_names()` | Every image, oldest first |
| `unlabelled_names()` | Only the images without a label |
| `load_image(name)` | The black and white picture |
| `save_label(name, label)` | Saves a label, or replaces the old one |
| `load_label(name)` | The label, or `None` if there isn't one |
| `delete_label(name)` | Makes an image unlabelled again |
| `taken_at(name)` | When the photo was taken |
| `free_gb()` | How much space is left |

- A `Label` has `posture`, `axel_box` and `ruby_box`. A `Box` has `left`, `top`, `width` and `height`.
- A misspelt posture is an error, and so is `up` or `down` without an `axel_box`.
- It only stores and loads. When to save a photo belongs in `collect`; splitting into training and test sets belongs in `train`.

## Collection design (approved)

```
collect/
  collector.py    takes photos and saves one every 2 minutes
  run.py          reads the settings and starts everything
settings.toml     timings, focus and storage limit
```

- Only one program can use the camera at a time, so `Collector` takes every photo while collecting.
- If the camera fails, collection stops with an error instead of carrying on without saving.
- Started on the Pi with `python3 -m collect.run`, from the project folder. Add `--once` to take a single photo and exit.

## Labelling page design (approved)

Runs on the Pi with `python3 -m label.run`, even while photos are being collected. Opened on the Mac at `http://pi5.local:8001`. Home Wi-Fi only, with no password for now. It shows 4 photos at a time, at least a minute apart: the photo before, then 3 to label. Both numbers are in `settings.toml`.

| Control | What it does |
|---|---|
| `U` or up arrow | Marks Axel `up` (green), and accepts any dashed boxes |
| `D`, down arrow or click | Marks him `down` (red), and accepts any dashed boxes. Again to change it back |
| `X` | Marks the photo `unclear`, and accepts any dashed boxes. No box needed. Again to change it back |
| Drag | Draws or redraws Axel's box. Marks him `up` if there's no posture yet |
| Shift and drag | Draws or redraws Ruby's box (blue) |
| Shift and click | Removes Ruby's box |
| `C` | Copies everything from the photo shown before it: up, down or unclear, and the boxes. Refuses if that photo was taken more than 30 minutes earlier (set in `settings.toml`) |
| Hold Space | Shows the photo bigger |
| Backspace | Clears the photo and brings back the dashed boxes. Again to remove those too |
| Show nearby | Shows every photo within 10 minutes of that one, for labelling a fall (set in `settings.toml`) |

- Photos left alone stay unlabelled. They are never saved as `up`.
- Only unlabelled photos are shown, plus the photo before them, so you can see what `C` copies. **Show labelled photos** brings back the rest, to check or change them.
- A photo marked `up` or `down` without Axel's box is highlighted, and nothing is saved until it is fixed.
- A model suggests boxes, shown dashed. It never suggests a posture.

## Rabbit detector design (approved)

```
detector/
  base.py            RabbitDetector (abstract class) and FoundRabbit
  yolo_detector.py   YoloDetector: finds the rabbits with a trained YOLO model
train/
  split.py           chooses the training and test photos
  yolo_trainer.py    YoloTrainer: trains YOLO and saves the model
  scores.py          compares the model's boxes with Sam's
  run.py             trains, tests and saves the results
```

- **Model:** YOLO26n, already trained on everyday photos, then trained on ours to find `axel` and `ruby`.
- `find_rabbits(image)` returns at most one Axel and one Ruby, each with a name, `Box` and confidence. The rest of the code uses only this, so the model can be swapped.
- Only `yolo_detector.py` and `yolo_trainer.py` know about YOLO. The Pi needs only `onnxruntime`, not the big training libraries.
- YOLO's usage statistics are turned off, and training happens on the Mac.
- Each run saves the model, its results and a picture of every mistake in a new folder in `models/`.

**Test photos:** whole periods are held back, set in `settings.toml`. Photos within 10 minutes of one aren't used at all, because they look almost the same.

| Held back (UTC) | Why |
|---|---|
| 28 Dec 23:00 to 29 Dec 00:30 | Night, with one down spell |
| 29 Dec 06:00 to 08:00 | Early morning, with another down spell |

**First model (29 Dec):** 47 of 105 test photos needed no box changes, and names were never swapped. The test was strict and many other boxes were still good, so Sam chose to start using its suggestions. The aim is still about 9 in 10.

**How it's scored:** Axel and Ruby separately, with Axel first.

- **Axel** is right if at least half overlaps with Sam's box, or if neither has one. How often the boxes are nearly the same (70% overlap) is shown too.
- **Ruby** is right if at least half of the model's box is on her, so boxing only part of her is fine. Finding her when Sam left her out as barely visible isn't a mistake.
- Swapped names count as a mistake, and are also shown on their own.

**Next test:** use hours from a new day. 31 of the current test photos now have the model's own boxes, so they'd score too well.

**Suggesting boxes on the labelling page:**

- Suggestions are worked out when the page shows a photo, and are never saved. A photo stays unlabelled until Sam confirms it, so the model never learns from its own unchecked guesses.
- It only suggests boxes. Sam still chooses every posture, which also accepts the boxes.
- `suggestion_model` in `settings.toml` chooses the model. Without one, the page works as before.

## Live view design (approved, built later with the viewing website)

It starts with fast pictures, a few a second, made with `take_photo()`. `LiveView` is an abstract class, so it can be switched by changing the one line that chooses which to use. `FastPictures` comes first; `SmoothVideo` could be added later, and would need a video function in `PiCamera`.

| Function | What it does |
|---|---|
| `page_html()` | What the page shows in the live view area |
| `new_photo(photo)` | Called each time a photo is taken |
| `send_to(browser)` | Sends the live view to whoever is watching |

## Main risks

| Risk | Response |
|---|---|
| Too few `DOWN` examples | A photo every 2 minutes, day and night; keep collecting after launch |
| Axel is dark and may blend into shadows at night | Check lamp position in Phase 1, before collecting data |
| Ruby blocks or cuddles up to Axel | Label these cases on purpose; use `UNCLEAR` if unclear |
| Camera gets knocked | Firm mount; compare the view with a reference image |
| microSD fills or wears out | Storage limit, regular copies to the Mac |

## Still to confirm

**Code decisions, in order**

1. Starting collection and the labelling page automatically when the Pi turns on
2. Then training, the final system and the viewing website, each agreed before it is written

**Setup questions**

1. Does the IR lamp stay on, or switch on by itself in the dark?
2. Is there Wi-Fi and a power socket where the Pi will be mounted?
3. Is 45 seconds a good starting point for confirming `DOWN`?
