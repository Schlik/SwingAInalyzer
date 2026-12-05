# Golf Swing Analyzer

A Python project scaffold for capturing golf swings, analyzing movement, and storing recordings and results.

## Development progress

**1 of 20 tasks complete.** The GoPro USB connection is verified. The next task is to display the live video feed.

### Phase 1 — Camera integration

- [x] Connect to GoPro
   -- python3 -m app.capture.gopro --serial-suffix 297
- [ ] Display live video feed
- [ ] Measure FPS and latency
- [ ] Record and replay video

### Phase 2 — Swing capture

- [ ] Implement rolling frame buffer
- [ ] Detect swing initiation
- [ ] Automatically save individual swings
- [ ] Create practice sessions

### Phase 3 — Biomechanics

- [ ] Implement skeletal tracking
- [ ] Calculate joint angles
- [ ] Identify swing phases
- [ ] Generate annotated replay

### Phase 4 — Dashboard

- [ ] Frame-by-frame playback
- [ ] Slow-motion review
- [ ] Swing comparison
- [ ] Historical metrics

### Phase 5 — Advanced analysis

- [ ] Golf club tracking
- [ ] Personalized swing feedback
- [ ] Professional swing comparisons
- [ ] Dual-camera synchronization

## Run locally

From the repository root, install the dependencies and start the app with Python 3.

```sh
python3 -m pip install -r requirements.txt
python3 -m app.main
```

Swing Analyzer opens in its own desktop window. On Linux, native mode needs a
compatible system webview. See the [NiceGUI native mode setup](https://nicegui.io/documentation/section_configuration_deployment#native-mode).
For a Qt-based setup on Ubuntu or WSL, install the Qt system libraries and
Python bindings before launching:

```sh
sudo apt install libnspr4 libnss3 libxkbfile1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-util1 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-xkb1
python3 -m pip install 'pywebview[qt]>=6,<7'
```

Use **Open Video** to select a recording from `input/` and play it in the video
pane. Playback depends on the desktop webview's codecs. On Ubuntu or WSL with
GTK, HEVC recordings may need `sudo apt install gstreamer1.0-libav`.
After the video loads, choose **Detect Swings in Video** to create a separate
MP4 for each detected swing under `output/clips/`. Select a clip in the left sidebar
to play it in the video pane. Detection uses the FFmpeg and pose model setup
described below. Select a clip, check **Draw Spine Angle**, and click
**Apply processing** to draw the ear-to-hip line on that clip. With the box
checked, selecting another clip applies the overlay automatically. The export
controls are placeholders.
Edit `app/frontend/dashboard.py` for the controls and labels, and
`app/frontend/dashboard.css` for the layout and colors.

In another terminal, check that the server is running.

```sh
curl http://127.0.0.1:8000/health
```

The endpoint returns `{"status": "ok"}`. The server reads `APP_HOST` and `APP_PORT` from the environment. See `.env.example` for defaults.

## Draw the left ear-to-hip line on a recording

With `ffmpeg` and `ffprobe` installed, run these commands from the repository root.
On Ubuntu or WSL, MediaPipe may also require the `libgles2` system package.

```sh
mkdir -p input output
python3 -m pip install -r requirements.txt
curl -fL https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task -o data/pose_landmarker_full.task
```

Place your recording at `input/sample.MP4`, then run:

```sh
python3 -m app.analysis.pose_tracker --model data/pose_landmarker_full.task
```

The command reads `input/sample.MP4` and writes a silent replay to
`output/sample-pose.mp4`. It draws a cyan line between the golfer's left ear and
left hip when MediaPipe reports both landmarks with sufficient visibility.
Pass a different source as a positional argument or choose a new output path
with `--output`.

## Trim a recording to its swings

Use the same FFmpeg and MediaPipe setup as the pose overlay. The detector prints
the selected ranges in seconds and exports them to `output/trimmed-session.mp4`.

```sh
python3 -m app.analysis.swing_detector input/session.mp4
```

Add `--preview` to review the suggested ranges before exporting. Pass the ranges
you want to keep in chronological order. The command joins them into a new MP4
and keeps the recording's audio when present.

```sh
python3 -m app.analysis.swing_detector input/session.mp4 \
  --range 25.9-30.1 --range 45.4-49.7
```

Use `--output` to choose a different destination. The suggestions are based on
pose and can miss swings when wrists are obscured
or include a full practice swing. Explicit ranges require only FFmpeg and ffprobe.

## Connect a GoPro over USB

Use a GoPro model and firmware that support USB command and control. Check the
[Open GoPro compatibility table](https://gopro.github.io/OpenGoPro/docs/).

1. Power on the camera and plug it into the computer running Python with a USB data cable.
2. Find the last three digits of the camera's serial number.
3. Run the connection check with those digits in place of `123`.

   ```sh
   python3 -m app.capture.gopro --serial-suffix 123
   ```

The command enables wired control and prints the camera's settings and status.
You can also export `GOPRO_SERIAL_SUFFIX` in your shell and omit the flag. The
command exits with an error if the camera does not respond as expected.

## Project layout

| Path | Purpose |
| --- | --- |
| `app/capture/` | GoPro and webcam capture, plus frame buffering |
| `app/analysis/` | Pose and club tracking, swing detection and phases, biomechanics, and feedback |
| `app/storage/` | Database and video storage |
| `app/api/` | HTTP routes |
| `app/main.py` | Local server entry point |
| `app/frontend/` | NiceGUI layout and assets for the swing analyzer |
| `config/` | Application configuration files |
| `data/` | Local recordings and generated data |
| `tests/` | Automated tests |

The health endpoint, GoPro USB connection check, video file capture, pose overlay, and swing trimming are implemented. The NiceGUI dashboard opens and plays local recordings. Live video capture, other analysis, and storage are scaffolded for future implementation.
