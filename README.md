# Golf Swing Analyzer

A Python project scaffold for capturing golf swings, analyzing movement, and storing recordings and results.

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
