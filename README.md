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

From the repository root, start the development server with Python 3.

```sh
python3 -m app.main
```

In another terminal, check that the server is running.

```sh
curl http://127.0.0.1:8000/health
```

The endpoint returns `{"status": "ok"}`. The server reads `APP_HOST` and `APP_PORT` from the environment. See `.env.example` for defaults. The scaffold has no third-party dependencies.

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
| `frontend/` | Frontend code |
| `config/` | Application configuration files |
| `data/` | Local recordings and generated data |
| `tests/` | Automated tests |

The health endpoint and GoPro USB connection check are implemented. Video capture, analysis, storage, and frontend are scaffolded for future implementation.
