"""Draw a MediaPipe left-ear-to-left-hip line on captured video frames."""

import argparse
import subprocess
from collections.abc import Iterator
from contextlib import closing
from fractions import Fraction
from itertools import chain
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import mediapipe as mp
import numpy as np

from app.capture.video import DEFAULT_VIDEO, VideoFrame, capture_frames

LEFT_EAR = 7
LEFT_HIP = 23


class PoseTracker:
    """Track one person's pose across successive frames of a single video."""

    def __init__(self, model_path: Path, frame_rate: Fraction):
        self.frame_rate = frame_rate
        vision = mp.tasks.vision
        self.landmarker = vision.PoseLandmarker.create_from_options(
            vision.PoseLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
                running_mode=vision.RunningMode.VIDEO,
            )
        )

    def close(self) -> None:
        self.landmarker.close()

    def detect(self, rgb: np.ndarray, timestamp_ms: int):
        """Return the MediaPipe result for an RGB image at the given time."""
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        return self.landmarker.detect_for_video(image, timestamp_ms)

    def draw_spine_angle(self, frame: VideoFrame) -> VideoFrame:
        """Return the frame with a line when both landmarks are visible."""
        rgb = np.frombuffer(frame.pixels, dtype=np.uint8).reshape(
            frame.height, frame.width, 3
        )
        scale = min(1, 960 / max(frame.width, frame.height))
        model_rgb = rgb
        if scale < 1:
            model_rgb = cv2.resize(
                rgb,
                (max(1, round(frame.width * scale)), max(1, round(frame.height * scale))),
                interpolation=cv2.INTER_AREA,
            )
        timestamp_ms = round(1000 * frame.index / self.frame_rate)
        result = self.detect(model_rgb, timestamp_ms)
        if not result.pose_landmarks:
            return frame

        landmarks = result.pose_landmarks[0]
        ear, hip = landmarks[LEFT_EAR], landmarks[LEFT_HIP]
        if any(
            point.visibility is None
            or point.visibility < 0.5
            or not (0 <= point.x < 1 and 0 <= point.y < 1)
            for point in (ear, hip)
        ):
            return frame

        annotated = rgb.copy()
        cv2.line(
            annotated,
            (int(ear.x * frame.width), int(ear.y * frame.height)),
            (int(hip.x * frame.width), int(hip.y * frame.height)),
            (0, 255, 255),
            thickness=max(2, round(frame.height / 360)),
            lineType=cv2.LINE_AA,
        )
        return VideoFrame(frame.index, frame.width, frame.height, annotated.tobytes())


def annotate_video(
    source: Path, destination: Path, model: Path, *, preserve_audio: bool = False
) -> tuple[int, int]:
    """Write a constant-frame-rate MP4 and return frame and overlay counts."""
    if destination.exists():
        raise FileExistsError(f"Output already exists: {destination}")
    rate = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0",
            str(source),
        ],
        text=True,
    ).strip()
    frame_rate = Fraction(rate)

    with (
        closing(PoseTracker(model, frame_rate)) as tracker,
        closing(capture_frames(source)) as frames,
        TemporaryDirectory(dir=destination.parent) as temp_dir,
    ):
        first = next(frames, None)
        if first is None:
            raise ValueError(f"No frames decoded from {source}")
        encoded = Path(temp_dir) / "annotated.mp4"
        counts = _encode_overlay(first, frames, tracker, encoded)
        if preserve_audio:
            with_audio = Path(temp_dir) / "annotated-audio.mp4"
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(encoded), "-i", str(source),
                "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "copy", "-c:a", "aac",
                "-movflags", "+faststart", str(with_audio),
            ], check=True)
            encoded = with_audio
        destination.hardlink_to(encoded)
        return counts


def _encode_overlay(
    first: VideoFrame,
    frames: Iterator[VideoFrame],
    tracker: PoseTracker,
    destination: Path,
) -> tuple[int, int]:
    with subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo",
            "-pixel_format", "rgb24", "-video_size", f"{first.width}x{first.height}",
            "-framerate", str(tracker.frame_rate), "-i", "pipe:0",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:v", "libx264", "-preset", "ultrafast", "-threads:v", "4",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destination),
        ],
        stdin=subprocess.PIPE,
    ) as encoder:
        assert encoder.stdin is not None
        count = drawn = 0
        try:
            for frame in chain((first,), frames):
                annotated = tracker.draw_spine_angle(frame)
                encoder.stdin.write(annotated.pixels)
                count += 1
                drawn += annotated is not frame
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("FFmpeg failed to encode the pose overlay")
        finally:
            if encoder.poll() is None:
                encoder.terminate()
    return count, drawn


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("output/sample-pose.mp4"))
    args = parser.parse_args()
    count, drawn = annotate_video(args.source, args.output, args.model)
    print(f"Drew the line on {drawn}/{count} frames in {args.output}")


if __name__ == "__main__":
    main()
