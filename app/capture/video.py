"""Stream decoded frames from a video file for downstream analysis."""

import argparse
import json
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

DEFAULT_VIDEO = Path("input/sample.MP4")


@dataclass(frozen=True)
class VideoFrame:
    """A zero-indexed frame with tightly packed, row-major RGB24 pixels."""

    index: int
    width: int
    height: int
    pixels: bytes


def capture_frames(path: Path = DEFAULT_VIDEO) -> Iterator[VideoFrame]:
    """Yield video frames in presentation order using ffprobe and ffmpeg."""
    metadata = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "json", str(path),
        ]
    )
    streams = json.loads(metadata)["streams"]
    if not streams:
        raise ValueError(f"No video stream found in {path}")
    width, height = streams[0]["width"], streams[0]["height"]
    frame_size = width * height * 3

    with subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-noautorotate",
            "-i", str(path), "-map", "0:v:0",
            "-fps_mode", "passthrough", "-pix_fmt", "rgb24",
            "-c:v", "rawvideo", "-threads:v", "1", "-f", "rawvideo", "pipe:1",
        ],
        stdout=subprocess.PIPE,
    ) as decoder:
        assert decoder.stdout is not None
        try:
            index = 0
            while pixels := decoder.stdout.read(frame_size):
                if len(pixels) != frame_size:
                    raise RuntimeError(f"Incomplete frame {index} in {path}")
                yield VideoFrame(index, width, height, pixels)
                index += 1

            if decoder.wait():
                raise RuntimeError(f"FFmpeg failed to decode {path}")
        finally:
            if decoder.poll() is None:
                decoder.terminate()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument(
        "--break-frame", type=int, metavar="INDEX",
        help="Pause in the debugger at this zero-based frame index.",
    )
    args = parser.parse_args()
    if args.break_frame is not None and args.break_frame < 0:
        parser.error("--break-frame requires a non-negative index")

    count = 0
    for frame in capture_frames(args.path):
        count += 1
        if frame.index == args.break_frame:
            print(f"Frame {frame.index}: {frame.width}x{frame.height} RGB24")
            breakpoint()

    if args.break_frame is not None and args.break_frame >= count:
        parser.error(f"frame {args.break_frame} is outside the {count}-frame video")
    print(f"Decoded {count} frames from {args.path}")


if __name__ == "__main__":
    main()
