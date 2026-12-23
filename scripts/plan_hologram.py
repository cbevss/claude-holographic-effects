#!/usr/bin/env python3
"""Plan scanline frequency and drift for a shot before touching the shader.

    python plan_hologram.py --height 1080 --distance 6 --fov 35 --fps 25 --pitch 6 --speed 2

Prints JSON. Exit code 1 when the plan breaks a sampling limit (the warnings say which).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holo_math  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Scanline and drift planner for a hologram shot.")
    p.add_argument("--height", type=int, default=1080, help="delivery frame height in pixels (the smallest you ship)")
    p.add_argument("--distance", type=float, required=True, help="camera to hologram, world units")
    p.add_argument("--fov", type=float, default=35.0, help="vertical field of view, degrees")
    p.add_argument("--fps", type=float, default=25.0)
    p.add_argument("--pitch", type=float, default=6.0, help="wanted on-screen line pitch, pixels")
    p.add_argument("--speed", type=float, default=2.0, help="line drift, lines per second")
    a = p.parse_args(argv)
    try:
        plan = holo_math.plan_scanlines(a.height, a.distance, a.fov, a.fps, a.pitch, a.speed)
    except ValueError as problem:
        p.error(str(problem))
    print(json.dumps(plan, indent=2))
    return 1 if plan["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
