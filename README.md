
# Blink_Communication-Graduation-Project-
=======
# Blink Communication: Computer Vision Module

A hands-free communication system driven by eye gestures. A regular webcam watches the user's face, and deliberate winks and long blinks are converted into commands (**NEXT**, **PREVIOUS**, **CONFIRM**) that are streamed to the application over WebSocket. Designed to help people with limited motor ability interact with a computer without touching anything.

## Gestures

| Gesture | Command |
|---|---|
| Right-eye wink | `NEXT` |
| Left-eye wink | `PREVIOUS` |
| Long blink (both eyes) | `CONFIRM` |
| Normal blink | Ignored |

## How it works

```
Webcam -> Preprocessing -> MediaPipe Face Landmarker -> Eye measurement (EAR + blendshapes)
       -> One Euro filtering -> Gesture state machine -> WebSocket
```

1. **Capture** (`capture.py`): OpenCV reads frames; frames stay in memory only and are never saved to disk.
2. **Preprocessing** (`preprocess.py`): adaptive **gamma correction** for lighting and **CLAHE** for local contrast around the face.
3. **Face tracking** (`face_landmarker.py`): MediaPipe Face Landmarker returns 468 landmarks plus eye-blink blendshapes.
4. **Eye openness** (`eye_measurements.py`, `pipeline.py`): Eye Aspect Ratio (EAR) fused with the MediaPipe blink blendshape and normalized per user to a 0 (open) to 1 (closed) closure value.
5. **Head pose** (`head_pose.py`, `signals.py`): yaw/pitch/roll via `solvePnP`, used to compensate EAR and to suppress gestures while the head is turned or moving fast.
6. **Smoothing** (`one_euro.py`): One Euro Filter, low jitter at rest and low lag during fast blinks.
7. **Gesture recognition** (`state_machine.py`): a temporal state machine with hysteresis, cooldown and re-arming. A gesture is never decided from a single frame.
8. **Delivery** (`ws_sender.py`): non-blocking WebSocket sender in its own thread, with auto-reconnect and dropping of stale events.

## Tech stack

- **Python 3.10+**
- **OpenCV**: camera capture, image processing, `solvePnP`, debug preview
- **MediaPipe** (Face Landmarker, Tasks API): landmarks and blendshapes
- **NumPy**: numerical processing
- **websockets**: real-time communication with the application layer

## Installation

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

The Face Landmarker model (`models/face_landmarker.task`) is downloaded automatically on first run, so an internet connection is needed once.

## Running

The code is a Python package with relative imports, so run it from the folder **above** the package folder (not from inside it):

```bash
cd <parent folder of blink_communication_grad_project>

# Diagnose mode: preview window, no WebSocket
python -c "from blink_communication_grad_project.app import run, RunOptions; from blink_communication_grad_project.config import CVConfig; run(CVConfig(), RunOptions(preview=True, send=False))"

# Full mode: send events to the app over WebSocket (default ws://127.0.0.1:8000/ws)
python -c "from blink_communication_grad_project.app import run, RunOptions; from blink_communication_grad_project.config import CVConfig; run(CVConfig(), RunOptions(preview=True, send=True))"
```

Press `q` or `Esc` in the preview window to quit.

### Calibration

On first run (or when the profile version changes) a guided calibration starts automatically (about 40 seconds):

1. Get ready
2. Eyes open
3. Natural blinks
4. Right wink
5. Left wink
6. Long blink

Thresholds are computed from the user's own eyes and saved to `data/calibration.json`. Delete that file to recalibrate (for example after changing camera or lighting).

### Configuration

All thresholds live in `config.py` and can be overridden with `config/cv_config.json`, for example:

```json
{
  "camera": {"index": 1},
  "gesture": {"wink_min_s": 0.15, "long_blink_s": 0.6},
  "preprocess": {"clahe_enabled": false}
}
```

Set `"swap_eyes": true` if left and right are reversed on your camera.

## Project structure

```
app.py               main loop, calibration runner, diagnose mode
calibration.py       per-user calibration wizard and profile storage
capture.py           webcam capture
config.py            all settings (dataclasses + JSON override)
events.py            gesture / progress / blink events
eye_measurements.py  EAR and blendshape scores
face_landmarker.py   MediaPipe wrapper
head_pose.py         head pose estimation
landmarks.py         landmark indices
model_download.py    one-time model download
observation.py       data passed between landmarking and measurement
one_euro.py          One Euro Filter
pipeline.py          signals -> closure -> state machine -> events
preprocess.py        gamma correction + CLAHE
preview.py           OpenCV debug window
signals.py           smoothed, pose-compensated eye signals
state_machine.py     temporal gesture state machine
ws_sender.py         WebSocket sender
```

## Privacy

No images or video are stored or transmitted. The optional signal log (`signal_log`) contains numeric values only.

## Highlights of my contribution

- Added a frame preprocessing stage (adaptive gamma correction and CLAHE) to improve tracking in difficult lighting.
- Extended calibration from natural blinks only to dedicated right-wink, left-wink and long-blink phases, with quality checks and clear error messages.
- Tuned gesture timing for faster, more responsive winks and clicks.
- Added a live per-gesture confidence indicator to the preview window.
- Improved preview behavior (window opens in front) and external camera support.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError` for the package | Run from the parent folder of the package, not from inside it |
| `Cannot open camera index N` | Close other apps using the camera, or change `camera.index` |
| Left/right reversed | Set `swap_eyes` to `true` |
| Calibration fails | Read the message in the terminal; it names the phase to repeat |
| Gestures missed | Check `fps` in the preview (aim for 25+), improve lighting, recalibrate |

