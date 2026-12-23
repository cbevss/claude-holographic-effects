"""Pure maths for hologram looks: rim falloff, scanline sampling, screen scale and point size.

No third-party imports. The GLSL in hologram-material.mjs and the node graph in blender_hologram.py
implement the same formulas, so a value planned here behaves the same in both.
"""
from __future__ import annotations

import math

# A scrolling grating reverses or freezes once it moves half a period per frame (temporal Nyquist).
# Staying at a quarter keeps the direction of travel unambiguous.
MAX_CYCLES_PER_FRAME = 0.25
MIN_PITCH_PX = 4.0          # below this, lines smear in 4:2:0 video and alias when resized
MIN_CHROMA_PX = 2.0         # 4:2:0 stores chroma at half resolution in each axis


def rim(cos_theta: float, power: float) -> float:
    """Artistic rim term (1 - |N.V|)^power: 0 facing the camera, 1 at grazing angles."""
    return (1.0 - min(1.0, abs(cos_theta))) ** power


def schlick(cos_theta: float, f0: float = 0.04) -> float:
    """Schlick's approximation of dielectric Fresnel reflectance."""
    return f0 + (1.0 - f0) * (1.0 - min(1.0, abs(cos_theta))) ** 5


def sinc_gain(cycles_per_pixel: float) -> float:
    """Contrast left in a sine grating after averaging over one pixel: sin(pi w) / (pi w).

    Clamped to 0 from one cycle per pixel upwards, where the grating carries no usable detail.
    """
    w = abs(cycles_per_pixel)
    if w < 1e-9:
        return 1.0
    if w >= 1.0:
        return 0.0
    return math.sin(math.pi * w) / (math.pi * w)


def pixels_per_unit(height_px: float, distance: float, vertical_fov_deg: float) -> float:
    """Screen pixels covered by one world unit at a distance, for a perspective camera."""
    if height_px <= 0 or distance <= 0 or not 0 < vertical_fov_deg < 180:
        raise ValueError("height and distance must be positive and fov between 0 and 180 degrees")
    return height_px / (2.0 * distance * math.tan(math.radians(vertical_fov_deg) / 2.0))


def point_size_px(world_size: float, height_px: float, distance: float, vertical_fov_deg: float) -> float:
    """gl_PointSize that makes a point cover world_size units at the given view distance."""
    return world_size * pixels_per_unit(height_px, distance, vertical_fov_deg)


def aliased_scroll(cycles_per_frame: float) -> float:
    """Apparent motion per frame, in cycles, of a grating sampled once per frame (-0.5 to 0.5)."""
    return (cycles_per_frame + 0.5) % 1.0 - 0.5


def plan_scanlines(height_px: int, distance: float, vertical_fov_deg: float, fps: float,
                   pitch_px: float = 6.0, lines_per_second: float = 2.0) -> dict:
    """Turn a wanted on-screen line pitch and drift rate into shader uniforms, with warnings."""
    if pitch_px <= 0 or fps <= 0:
        raise ValueError("pitch and fps must be positive")
    ppu = pixels_per_unit(height_px, distance, vertical_fov_deg)
    per_frame = lines_per_second / fps
    warnings = []
    if pitch_px < MIN_PITCH_PX:
        warnings.append(f"pitch {pitch_px:g} px is under {MIN_PITCH_PX:g} px: it will shimmer or smear after encoding")
    if abs(per_frame) > MAX_CYCLES_PER_FRAME:
        warnings.append(
            f"{lines_per_second:g} lines/s at {fps:g} fps moves {per_frame:.2f} cycles per frame "
            f"(appears as {aliased_scroll(per_frame):+.2f}); keep it at or below {MAX_CYCLES_PER_FRAME}")
    return {
        "pixels_per_unit": round(ppu, 3),
        "uScanFreq": round(ppu / pitch_px, 3),
        "uScanSpeed": round(lines_per_second, 3),
        "contrast_retained": round(sinc_gain(1.0 / pitch_px), 3),
        "scroll_px_per_frame": round(per_frame * pitch_px, 3),
        "max_lines_per_second": round(MAX_CYCLES_PER_FRAME * fps, 3),
        "min_chroma_offset_px": MIN_CHROMA_PX,
        "warnings": warnings,
    }


def srgb_hex_to_linear(text: str) -> tuple[float, float, float]:
    """'#1fb8ff' to linear RGB, the conversion three.js applies to Color and Blender needs by hand."""
    value = text.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"expected a six-digit hex colour, got {text!r}")
    out = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def revolve(profile: list[tuple[float, float]], segments: int) -> tuple[list, list]:
    """Revolve (radius, height) pairs round the Z axis into (vertices, quad faces), normals outward
    for a profile listed from bottom to top."""
    if segments < 3 or len(profile) < 2:
        raise ValueError("need at least 3 segments and 2 profile points")
    vertices = []
    for radius, z in profile:
        for s in range(segments):
            angle = 2 * math.pi * s / segments
            vertices.append((radius * math.cos(angle), radius * math.sin(angle), z))
    faces = []
    for ring in range(len(profile) - 1):
        a, b = ring * segments, (ring + 1) * segments
        for s in range(segments):
            n = (s + 1) % segments
            faces.append((a + s, a + n, b + n, b + s))
    return vertices, faces
