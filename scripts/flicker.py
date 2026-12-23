#!/usr/bin/env python3
"""Seeded flicker and glitch timeline for holograms, with a flash-rate limit.

Writes one JSON record per frame. The Three.js stage and the Blender builder both read the file, so
the two renderers glitch on the same frames.

    python flicker.py --seed 7 --seconds 4 --fps 25 --boot 0.6 --out timeline.json

Fields per frame: intensity (1 is nominal), glitch (0 to 1), seed (slice pattern), chroma_px and
jitter_x / jitter_y (pixels at the reference height), reveal (0 to 1, bottom-up build).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

# A swing of 10 percent of full relative luminance is the WCAG 2.2 general-flash step. Applying it to
# the intensity control is a conservative proxy; check rendered pixels with flash_check.py.
FLASH_DELTA = 0.10
MAX_TRANSITIONS_PER_SECOND = 6      # three flashes, each a pair of opposing transitions

PROFILES = {
    # events per second, and the weights of dip / stutter / glitch
    "calm":     {"rate": 0.5, "weights": (0.7, 0.0, 0.3), "noise": 0.02, "dip": 0.20},
    "standard": {"rate": 1.0, "weights": (0.45, 0.15, 0.4), "noise": 0.03, "dip": 0.35},
    "damaged":  {"rate": 2.2, "weights": (0.2, 0.3, 0.5), "noise": 0.04, "dip": 0.55},
}


def transitions(values: list[float], delta: float = FLASH_DELTA) -> list[int]:
    """Frame indices where the signal has swung by at least delta against its previous direction."""
    out: list[int] = []
    if not values:
        return out
    low = high = values[0]
    direction = 0
    for i, v in enumerate(values[1:], 1):
        high, low = max(high, v), min(low, v)
        if direction >= 0 and high - v >= delta:
            out.append(i)
            direction, low, high = -1, v, v
        elif direction <= 0 and v - low >= delta:
            out.append(i)
            direction, low, high = 1, v, v
    return out


def worst_window(marks: list[int], fps: float) -> int:
    """Largest number of transitions inside any one-second window."""
    span = max(1, round(fps))
    best = start = 0
    for end, frame in enumerate(marks):
        while frame - marks[start] >= span:
            start += 1
        best = max(best, end - start + 1)
    return best


def _value_noise(rng: random.Random, frames: int, fps: float, hz: float) -> list[float]:
    step = max(1.0, fps / hz)
    knots = [rng.random() * 2 - 1 for _ in range(int(frames / step) + 3)]
    out = []
    for i in range(frames):
        k, t = divmod(i / step, 1.0)
        t = t * t * (3 - 2 * t)
        out.append(knots[int(k)] * (1 - t) + knots[int(k) + 1] * t)
    return out


def _event(rng: random.Random, kind: str, start: int, profile: dict, fps: float) -> dict:
    scale = fps / 25.0
    length = {"dip": 2, "stutter": 4, "glitch": 3 + int(rng.random() * 4)}[kind]
    # A stutter is dark, light, dark, light: under four frames it would collapse into a single dip.
    shortest = 4 if kind == "stutter" else 1
    return {"kind": kind, "start": start, "frames": max(shortest, round(length * scale)),
            "depth": profile["dip"] * (0.6 + 0.4 * rng.random()),
            "seed": int(rng.random() * 9973) + 1,
            "shift": (rng.random() * 2 - 1)}


def _render(frames: int, fps: float, noise: list[float], amp: float, events: list[dict],
            boot: int, shutdown: int, chroma: float, jitter: float) -> list[dict]:
    out = []
    for i in range(frames):
        out.append({"frame": i, "intensity": 1.0 + noise[i] * amp, "glitch": 0.0, "seed": 0,
                    "chroma_px": chroma, "jitter_x": 0.0, "jitter_y": 0.0, "reveal": 1.0})
    for e in events:
        for k in range(e["frames"]):
            i = e["start"] + k
            if i >= frames:
                break
            f = out[i]
            fade = 1.0 - k / e["frames"]
            if e["kind"] == "dip":
                f["intensity"] -= e["depth"]
            elif e["kind"] == "stutter":
                if (k * 4 // e["frames"]) % 2 == 0:
                    f["intensity"] -= e["depth"]
            else:
                f["glitch"] = round(fade, 4)
                f["seed"] = e["seed"] + k // 2
                f["chroma_px"] = chroma + 6.0 * fade
                f["jitter_x"] = e["shift"] * jitter * fade
    for i, f in enumerate(out):
        if boot and i < boot:
            t = (i + 1) / boot
            f["reveal"] = t * t * (3 - 2 * t)
        if shutdown and i >= frames - shutdown:
            t = (frames - 1 - i) / shutdown
            f["reveal"] = min(f["reveal"], t * t * (3 - 2 * t))
        for key in ("intensity", "chroma_px", "jitter_x", "jitter_y", "reveal"):
            f[key] = round(max(0.0, f[key]) if key in ("intensity", "reveal") else f[key], 4)
    return out


def generate(seed: int = 1, seconds: float = 4.0, fps: float = 25.0, profile: str = "standard",
             boot: float = 0.0, shutdown: float = 0.0, chroma_px: float = 2.0,
             jitter_px: float = 8.0, quiet: list[tuple[float, float]] | None = None) -> dict:
    """Build a timeline. quiet lists (start, end) seconds that must stay free of events."""
    if fps <= 0 or seconds <= 0:
        raise ValueError("seconds and fps must be positive")
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of {sorted(PROFILES)}")
    p = PROFILES[profile]
    frames = max(1, round(seconds * fps))
    rng = random.Random(seed)
    noise = _value_noise(rng, frames, fps, hz=8.0)
    boot_f, shut_f = round(boot * fps), round(shutdown * fps)
    quiet = quiet or []
    events: list[dict] = []
    gap = max(2, round(0.2 * fps))
    i = boot_f + int(rng.random() * fps / p["rate"])
    while i < frames - shut_f:
        pick = rng.random()
        dip_w, stutter_w, _ = p["weights"]
        kind = "dip" if pick < dip_w else "stutter" if pick < dip_w + stutter_w else "glitch"
        e = _event(rng, kind, i, p, fps)
        end = i + e["frames"]
        if not any(i < b * fps and end > a * fps for a, b in quiet):
            events.append(e)
        i = end + gap + int(rng.random() * 2 * fps / p["rate"])

    dropped = 0
    while True:
        out = _render(frames, fps, noise, p["noise"], events, boot_f, shut_f, chroma_px, jitter_px)
        # Boot and shutdown ramp the reveal, not the intensity, and are monotonic.
        marks = transitions([f["intensity"] for f in out])
        if worst_window(marks, fps) <= MAX_TRANSITIONS_PER_SECOND:
            break
        span = round(fps)
        busy = max(range(len(events)), key=lambda n: (
            sum(1 for m in marks if events[n]["start"] <= m < events[n]["start"] + span), n))
        events.pop(busy)
        dropped += 1

    return {
        "version": 1, "seed": seed, "fps": fps, "frames": out, "profile": profile,
        "events": [{"kind": e["kind"], "start": e["start"], "frames": e["frames"]} for e in events],
        "flash_check": {"worst_transitions_per_second": worst_window(marks, fps),
                        "limit": MAX_TRANSITIONS_PER_SECOND, "events_dropped": dropped},
    }


def _window(text: str) -> tuple[float, float]:
    a, sep, b = text.partition(":")
    if not sep or float(b) <= float(a):
        raise argparse.ArgumentTypeError("use start:end in seconds, end after start")
    return float(a), float(b)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Seeded hologram flicker and glitch timeline.")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--fps", type=float, default=25.0)
    ap.add_argument("--profile", choices=sorted(PROFILES), default="standard")
    ap.add_argument("--boot", type=float, default=0.0, help="bottom-up build at the start, seconds")
    ap.add_argument("--shutdown", type=float, default=0.0, help="collapse at the end, seconds")
    ap.add_argument("--chroma", type=float, default=2.0, help="resting channel offset, pixels")
    ap.add_argument("--jitter", type=float, default=8.0, help="largest sideways jump in a glitch, pixels")
    ap.add_argument("--quiet", type=_window, action="append", default=[], metavar="START:END",
                    help="keep a window clean, for example while copy is being read (repeatable)")
    ap.add_argument("--out", type=Path, help="output JSON file (default: stdout)")
    a = ap.parse_args(argv)
    try:
        data = generate(a.seed, a.seconds, a.fps, a.profile, a.boot, a.shutdown, a.chroma, a.jitter, a.quiet)
    except ValueError as problem:
        ap.error(str(problem))
    text = json.dumps(data, separators=(",", ":")) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
        check = data["flash_check"]
        print(f"wrote {a.out}: {len(data['frames'])} frames, {len(data['events'])} events, "
              f"worst second {check['worst_transitions_per_second']}/{check['limit']} transitions")
        for e in data["events"]:
            print(f"  {e['kind']} at frame {e['start']} for {e['frames']}")
        if not data["events"]:
            print("  no events outside the quiet windows: try another --seed or a busier --profile")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
