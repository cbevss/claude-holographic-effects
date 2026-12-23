#!/usr/bin/env python3
"""Turn rendered frames into an animated WebP, or stills into a labelled contact sheet (needs Pillow).

    python make_preview.py loop frames_folder out.webp --fps 25 --width 480
    python make_preview.py sheet out.jpg a.png b.png --labels "Web" "Blender"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _pil():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        sys.exit("make_preview needs Pillow: python -m pip install pillow")
    return Image, ImageDraw, ImageFont


def _fit(path: Path, width: int):
    Image, _, _ = _pil()
    with Image.open(path) as image:
        image = image.convert("RGB")
        if image.width > width:
            image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
        return image.copy()


def loop(folder: Path, out: Path, fps: float, width: int, quality: int, step: int) -> None:
    files = sorted(folder.glob("*.png"))[::step]
    if not files:
        sys.exit(f"no PNG frames in {folder}")
    frames = [_fit(p, width) for p in files]
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=round(1000 * step / fps),
                   loop=0, quality=quality, method=6)


def sheet(out: Path, files: list[Path], labels: list[str], width: int, columns: int, quality: int) -> None:
    Image, ImageDraw, ImageFont = _pil()
    cell = width // columns
    images = [_fit(p, cell) for p in files]
    bar = 28
    row_h = max(i.height for i in images) + bar
    rows = (len(images) + columns - 1) // columns
    canvas = Image.new("RGB", (cell * columns, row_h * rows), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(16)
    for n, image in enumerate(images):
        x, y = (n % columns) * cell, (n // columns) * row_h
        canvas.paste(image, (x, y))
        draw.text((x + 8, y + image.height + 5), labels[n] if n < len(labels) else files[n].stem,
                  fill=(225, 230, 235), font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out, quality=quality)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Animated WebP loops and labelled contact sheets.")
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("loop", help="frames folder to animated WebP")
    a.add_argument("folder", type=Path)
    a.add_argument("out", type=Path)
    a.add_argument("--fps", type=float, default=25.0)
    a.add_argument("--width", type=int, default=480)
    a.add_argument("--quality", type=int, default=70)
    a.add_argument("--step", type=int, default=1, help="keep every Nth frame")
    b = sub.add_parser("sheet", help="stills to a labelled grid")
    b.add_argument("out", type=Path)
    b.add_argument("files", type=Path, nargs="+")
    b.add_argument("--labels", nargs="*", default=[])
    b.add_argument("--width", type=int, default=960)
    b.add_argument("--columns", type=int, default=2)
    b.add_argument("--quality", type=int, default=86)
    args = ap.parse_args(argv)
    if args.command == "loop":
        loop(args.folder, args.out, args.fps, args.width, args.quality, max(1, args.step))
    else:
        sheet(args.out, args.files, args.labels, args.width, max(1, args.columns), args.quality)
    print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
