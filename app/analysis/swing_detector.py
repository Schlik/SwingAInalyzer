"""Suggest golf swing ranges and export selected ranges from a recording."""

from __future__ import annotations

import argparse
import math
import subprocess
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory, mkdtemp
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numpy.typing import NDArray

SAMPLE_RATE = 20
SAMPLE_SIZE = 480
DEFAULT_MODEL = Path("data/pose_landmarker_full.task")
ANALYSIS_PERCENT = 80


@dataclass(frozen=True)
class SwingClip:
    path: Path
    start: float
    end: float


def sample_pose(
    source: Path, model: Path, *, on_frame: Callable[[int], None] | None = None
) -> NDArray:
    """Sample wrists relative to the hips, in units of torso length."""
    import numpy as np

    from app.analysis.pose_tracker import PoseTracker

    size = SAMPLE_SIZE
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(source),
        "-map", "0:v:0", "-an",
        "-vf", f"fps={SAMPLE_RATE}:start_time=0,scale={size}:{size}:"
        f"force_original_aspect_ratio=decrease,pad={size}:{size}:(ow-iw)/2:(oh-ih)/2",
        "-pix_fmt", "rgb24", "-c:v", "rawvideo", "-threads:v", "1",
        "-f", "rawvideo", "pipe:1",
    ]
    positions = []
    with closing(PoseTracker(model, SAMPLE_RATE)) as tracker, subprocess.Popen(
        command, stdout=subprocess.PIPE
    ) as decoder:
        try:
            while pixels := decoder.stdout.read(size * size * 3):
                if len(pixels) != size * size * 3:
                    raise RuntimeError("Incomplete frame from FFmpeg")
                rgb = np.frombuffer(pixels, dtype=np.uint8).reshape(size, size, 3)
                result = tracker.detect(rgb, len(positions) * 1000 // SAMPLE_RATE)
                position = (np.nan, np.nan)
                if result.pose_landmarks:
                    points = result.pose_landmarks[0]
                    wrists = [points[i] for i in (15, 16) if points[i].visibility >= 0.5]
                    torso = [points[i] for i in (11, 12, 23, 24)]
                    if wrists and all(point.visibility >= 0.5 for point in torso):
                        shoulders, hips = np.array_split(
                            np.array([(point.x, point.y) for point in torso]), 2
                        )
                        hip = hips.mean(axis=0)
                        length = np.linalg.norm(shoulders.mean(axis=0) - hip)
                        if length > 0.03:
                            wrist = np.mean([(point.x, point.y) for point in wrists], axis=0)
                            position = (wrist - hip) / length
                positions.append(position)
                if on_frame is not None:
                    on_frame(len(positions))
            if decoder.wait():
                raise RuntimeError("FFmpeg failed to decode the recording")
        finally:
            if decoder.poll() is None:
                decoder.terminate()
    return np.array(positions).reshape(-1, 2)


def suggest_ranges(positions: NDArray) -> list[tuple[float, float]]:
    """Find fast wrist sweeps bracketed by raised hands."""
    import numpy as np

    # Measure displacement across 150 ms to smooth landmark jitter.
    sweeps = np.linalg.norm(positions[3:] - positions[:-3], axis=1)
    radius = SAMPLE_RATE
    ranges = []
    for index in range(radius, len(sweeps) - radius):
        score = sweeps[index]
        if not np.isfinite(score) or score < 0.85:
            continue
        if score < np.nanmax(sweeps[index - radius:index + radius + 1]):
            continue
        before = positions[index - radius:index, 1]
        after = positions[index + 3:index + radius + 3, 1]
        if not (np.any(before < -0.55) and np.any(after < -0.55)):
            continue
        center = (index + 1.5) / SAMPLE_RATE
        start, end = max(0, center - 2.0), min((len(positions) - 1) / SAMPLE_RATE, center + 2.0)
        if ranges and start <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], end)
        else:
            ranges.append((start, end))
    return ranges


def video_duration(source: Path) -> float:
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(source),
    ]))


def export_ranges(
    source: Path, destination: Path, ranges: list[tuple[float, float]]
) -> None:
    """Encode selected ranges and concatenate them in source order."""
    duration = video_duration(source)
    previous_end = 0
    for start, end in ranges:
        if not (math.isfinite(start) and previous_end <= start < end <= duration):
            raise ValueError(f"Invalid or overlapping range {start:g}-{end:g} for {duration:g}s video")
        previous_end = end
    if not ranges:
        raise ValueError("No ranges to export")
    if destination.exists():
        raise FileExistsError(f"Output already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as work:
        work = Path(work)
        clips = []
        for index, (start, end) in enumerate(ranges):
            clip = f"clip-{index}.mp4"
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-ss", str(start), "-i", str(source),
                "-t", str(end - start), "-map", "0:v:0", "-map", "0:a:0?",
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
                "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(work / clip),
            ], check=True)
            clips.append(f"file '{clip}'\n")
        manifest = work / "clips.txt"
        manifest.write_text("".join(clips))
        result = work / "result.mp4"
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-f", "concat", "-safe", "1",
            "-i", str(manifest), "-c", "copy", "-movflags", "+faststart", str(result),
        ], check=True)
        destination.hardlink_to(result)


def detect_clips(
    source: Path,
    output: Path,
    model: Path = DEFAULT_MODEL,
    *,
    on_progress: Callable[[int], None] | None = None,
) -> list[SwingClip]:
    """Detect swings and export each one as a separate MP4."""
    if not model.is_file():
        raise FileNotFoundError(f"Pose model not found: {model}")
    last_percent = -1

    def report(percent: int) -> None:
        nonlocal last_percent
        if on_progress is not None and percent > last_percent:
            on_progress(percent)
            last_percent = percent

    on_frame = None
    if on_progress is not None:
        duration = video_duration(source)
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError(f"Cannot determine video duration: {source}")
        expected_frames = duration * SAMPLE_RATE

        def report_frame(frames: int) -> None:
            report(min(ANALYSIS_PERCENT - 1, int(ANALYSIS_PERCENT * frames / expected_frames)))

        on_frame = report_frame

    report(0)
    ranges = suggest_ranges(sample_pose(source, model, on_frame=on_frame))
    if not ranges:
        report(100)
        return []

    report(ANALYSIS_PERCENT)
    output.mkdir(parents=True, exist_ok=True)
    batch = Path(mkdtemp(prefix="swings-", dir=output))
    clips = []
    try:
        for index, (start, end) in enumerate(ranges, start=1):
            path = batch / f"swing-{index:03d}.mp4"
            export_ranges(source, path, [(start, end)])
            clips.append(SwingClip(path, start, end))
            report(ANALYSIS_PERCENT + (100 - ANALYSIS_PERCENT) * index // len(ranges))
    except Exception:
        rmtree(batch, ignore_errors=True)
        raise
    return clips


def parse_range(value: str) -> tuple[float, float]:
    try:
        start, end = value.split("-", 1)
        return float(start), float(end)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected START-END in seconds") from error


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--range", action="append", type=parse_range, metavar="START-END",
                        help="Keep this range in seconds. Repeat for multiple ranges.")
    export = parser.add_mutually_exclusive_group()
    export.add_argument("--output", type=Path, help="Override output/trimmed-<filename>.mp4")
    export.add_argument("--preview", action="store_true", help="Print ranges without exporting")
    args = parser.parse_args()
    ranges = args.range if args.range else suggest_ranges(sample_pose(args.source, args.model))
    for start, end in ranges:
        print(f"{start:.3f}-{end:.3f}")
    if not ranges:
        print("No swing ranges found.")
    elif not args.preview:
        destination = args.output or Path("output") / f"trimmed-{args.source.stem}.mp4"
        export_ranges(args.source, destination, ranges)
        print(f"Wrote {destination}")


if __name__ == "__main__":
    main()
