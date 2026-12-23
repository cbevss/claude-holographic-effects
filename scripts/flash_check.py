#!/usr/bin/env python3
"""Screen rendered frames for general flashes (WCAG 2.2 success criterion 2.3.1).

Reads a folder of PNG/JPEG frames, an animated GIF/WebP, or a video (needs ffmpeg). Needs numpy and
Pillow. A pixel is flagged when its relative luminance makes more than six opposing swings of 0.10 or
more (darker state below 0.80) inside one second. The check fails when flagged pixels cover more than
--area (25 percent) of any 10 degree visual field, which W3C approximates as a 341x256 rectangle
anywhere on a 1024x768 screen. The frame is taken as shown full screen, fitted inside 1024x768.

This is a screening aid. It does not test saturated red flashes and does not replace the analyser a
broadcaster asks for.

    python flash_check.py frames_folder --fps 25
    python flash_check.py final.mp4            (uses the frame rate of the file)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

STILL_SUFFIXES = {".png", ".jpg", ".jpeg"}
WIDTH = 256
SCREEN = (1024, 768)        # W3C reference screen
FIELD = (341, 256)          # 10 degree visual field on it


def _imports():
    try:
        import numpy as np
        from PIL import Image, ImageSequence
    except ImportError:
        sys.exit("flash_check needs numpy and Pillow: python -m pip install numpy pillow")
    return np, Image, ImageSequence


def relative_luminance(rgb8):
    """WCAG relative luminance of an (h, w, 3) uint8 sRGB array."""
    np, _, _ = _imports()
    c = rgb8.astype(np.float32) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def field_size(height: int, width: int) -> tuple[int, int]:
    """(rows, columns) of the 10 degree field for a frame fitted inside the reference screen."""
    scale = min(SCREEN[0] / width, SCREEN[1] / height)
    return (min(height, max(1, round(FIELD[1] / scale))), min(width, max(1, round(FIELD[0] / scale))))


def worst_field_fraction(flagged) -> float:
    """Largest flagged share of any 10 degree field, over every position in the frame."""
    np, _, _ = _imports()
    rows, columns = field_size(*flagged.shape)
    s = np.pad(flagged.astype(np.int64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    counts = s[rows:, columns:] - s[:-rows, columns:] - s[rows:, :-columns] + s[:-rows, :-columns]
    return float(counts.max()) / (rows * columns)


def analyse(frames, fps: float, area: float = 0.25, delta: float = 0.10) -> dict:
    """frames: iterable of luminance arrays of identical shape. area: limit inside a 10 degree field."""
    np, _, _ = _imports()
    span = max(1, round(fps))
    window: list = []
    low = high = direction = total = None
    worst = 0.0
    worst_frame = 0
    count = 0
    for index, lum in enumerate(frames):
        count = index + 1
        if low is None:
            low, high = lum.copy(), lum.copy()
            direction = np.zeros(lum.shape, dtype=np.int8)
            total = np.zeros(lum.shape, dtype=np.int16)
            continue
        high, low = np.maximum(high, lum), np.minimum(low, lum)
        down = (direction >= 0) & (high - lum >= delta) & (lum < 0.80)
        up = (direction <= 0) & (lum - low >= delta) & (low < 0.80) & ~down
        mark = down | up
        direction = np.where(down, -1, np.where(up, 1, direction)).astype(np.int8)
        low, high = np.where(mark, lum, low), np.where(mark, lum, high)
        window.append(mark)
        total += mark
        if len(window) > span:
            total -= window.pop(0)
        fraction = worst_field_fraction(total > 6)
        if fraction > worst:
            worst, worst_frame = fraction, index
    return {"frames": count, "fps": fps, "worst_field_fraction": round(worst, 4),
            "worst_frame": worst_frame, "field_limit": area, "pass": worst <= area}


def read_frames(source: Path, fps: float):
    np, Image, ImageSequence = _imports()

    def lum(image):
        image = image.convert("RGB")
        height = max(1, round(image.height * WIDTH / image.width))
        return relative_luminance(np.asarray(image.resize((WIDTH, height), Image.BILINEAR)))

    if source.is_dir():
        files = sorted(p for p in source.iterdir() if p.suffix.lower() in STILL_SUFFIXES)
        if not files:
            raise ValueError(f"no PNG or JPEG frames in {source}")
        for path in files:
            with Image.open(path) as image:
                yield lum(image)
    elif source.suffix.lower() in (".gif", ".webp"):
        with Image.open(source) as image:
            for frame in ImageSequence.Iterator(image):
                yield lum(frame)
    else:
        ffmpeg = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
        if not ffmpeg:
            raise ValueError("reading video needs ffmpeg on PATH (or FFMPEG set to its path)")
        # PPM frames carry their own size, so any aspect ratio works without probing the file first.
        command = [ffmpeg, "-v", "error", "-i", str(source), "-vf", f"fps={fps},scale={WIDTH}:-1",
                   "-f", "image2pipe", "-c:v", "ppm", "-pix_fmt", "rgb24", "-"]
        with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
            while process.stdout.readline().strip() == b"P6":
                columns, rows = map(int, process.stdout.readline().split())
                process.stdout.readline()  # maximum value, 255
                chunk = process.stdout.read(columns * rows * 3)
                yield relative_luminance(np.frombuffer(chunk, np.uint8).reshape(rows, columns, 3))
        if process.returncode:
            raise ValueError(f"ffmpeg could not read {source}")


def video_rate(source: Path) -> float:
    """Frame rate of a video from ffprobe. Resampling to another rate could hide a fast strobe."""
    ffmpeg = os.environ.get("FFMPEG")
    beside = Path(ffmpeg).with_name("ffprobe" + Path(ffmpeg).suffix) if ffmpeg else None
    ffprobe = str(beside) if beside and beside.exists() else shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("ffprobe not found: pass --fps with the frame rate of the video")
    done = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=avg_frame_rate", "-of", "default=nw=1:nk=1", str(source)],
                          capture_output=True, text=True)
    try:
        top, _, bottom = done.stdout.split()[0].partition("/")
        return float(top) / float(bottom or 1)
    except (IndexError, ValueError, ZeroDivisionError):
        raise ValueError(f"could not read a frame rate from {source}: pass --fps") from None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Screen frames or video for general flashes.")
    ap.add_argument("source", type=Path, help="frame folder, GIF/WebP or video file")
    ap.add_argument("--fps", type=float, help="frame rate (default: the file's own for video, 25 for frames, GIF and WebP)")
    ap.add_argument("--area", type=float, default=0.25, help="largest allowed flashing share of any 10 degree field")
    a = ap.parse_args(argv)
    if not a.source.exists():
        ap.error(f"{a.source} does not exist")
    try:
        is_video = a.source.is_file() and a.source.suffix.lower() not in (".gif", ".webp")
        fps = a.fps or (video_rate(a.source) if is_video else 25.0)
        report = analyse(read_frames(a.source, fps), fps, a.area)
    except ValueError as problem:
        print(problem, file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
