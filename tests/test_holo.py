"""Known-answer, format and command-line tests. Optional renderers are used only when available:

HOLO_NODE_MODULES   folder with three and playwright-core (default: examples/node_modules)
HOLO_BLENDER_RUNNER a Python wrapper that launches Blender in the background, else `blender` on PATH
"""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import blender_hologram  # noqa: E402
import flash_check  # noqa: E402
import flicker  # noqa: E402
import holo_math  # noqa: E402
import make_preview  # noqa: E402

NODE = shutil.which("node")
MODULES = Path(os.environ.get("HOLO_NODE_MODULES", ROOT / "examples" / "node_modules"))
FFMPEG = shutil.which("ffmpeg")
RUNNER = os.environ.get("HOLO_BLENDER_RUNNER")
BLENDER = [sys.executable, RUNNER] if RUNNER else ([shutil.which("blender"), "-b", "-t", "4"]
                                                   if shutil.which("blender") else None)


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, **kwargs)


# -- maths --------------------------------------------------------------------------------------

def test_rim_and_schlick_endpoints():
    assert holo_math.rim(1.0, 2.5) == 0.0
    assert holo_math.rim(0.0, 2.5) == 1.0
    assert holo_math.rim(-0.5, 2.0) == pytest.approx(0.25)
    assert holo_math.schlick(1.0) == pytest.approx(0.04)
    assert holo_math.schlick(0.0) == pytest.approx(1.0)


@pytest.mark.parametrize("width", [0.05, 1 / 6, 0.5, 0.9])
def test_sinc_gain_matches_numerical_pixel_average(width):
    x = np.linspace(-width / 2, width / 2, 20001)
    averaged = np.trapezoid(np.cos(2 * math.pi * x), x) / width
    assert holo_math.sinc_gain(width) == pytest.approx(averaged, abs=1e-6)


def test_pixels_per_unit_known_value():
    # 90 degrees vertical at distance 1 sees 2 units in the frame height
    assert holo_math.pixels_per_unit(1080, 1.0, 90.0) == pytest.approx(540.0)


def test_scroll_aliasing():
    assert holo_math.aliased_scroll(0.2) == pytest.approx(0.2)
    assert holo_math.aliased_scroll(0.8) == pytest.approx(-0.2)
    assert holo_math.aliased_scroll(1.0) == pytest.approx(0.0)


def test_plan_warns_only_when_limits_break():
    good = holo_math.plan_scanlines(1080, 4.64, 35, 25, pitch_px=8, lines_per_second=2)
    assert good["warnings"] == []
    assert good["uScanFreq"] == pytest.approx(good["pixels_per_unit"] / 8, abs=0.01)
    bad = holo_math.plan_scanlines(1080, 4.64, 35, 25, pitch_px=2, lines_per_second=20)
    assert len(bad["warnings"]) == 2


def test_hex_to_linear():
    assert holo_math.srgb_hex_to_linear("#000000") == (0.0, 0.0, 0.0)
    assert holo_math.srgb_hex_to_linear("#ffffff") == pytest.approx((1.0, 1.0, 1.0))
    assert holo_math.srgb_hex_to_linear("#808080")[0] == pytest.approx(0.21586, abs=1e-5)
    with pytest.raises(ValueError):
        holo_math.srgb_hex_to_linear("#fff")


def test_revolve_normals_point_outward():
    vertices, faces = holo_math.revolve([(1.0, 0.0), (1.0, 1.0)], 16)
    assert len(vertices) == 32 and len(faces) == 16
    a, b, c = (np.array(vertices[i]) for i in faces[0][:3])
    normal = np.cross(b - a, c - a)
    assert np.dot(normal[:2], ((a + c) / 2)[:2]) > 0


# -- timeline -----------------------------------------------------------------------------------

def test_same_seed_same_timeline_and_different_seed_differs():
    a = flicker.generate(seed=5, seconds=6, profile="damaged")
    assert a == flicker.generate(seed=5, seconds=6, profile="damaged")
    assert a != flicker.generate(seed=6, seconds=6, profile="damaged")


@pytest.mark.parametrize("seed", range(25))
def test_every_timeline_respects_the_flash_limit(seed):
    for fps in (24, 25, 60):
        data = flicker.generate(seed=seed, seconds=10, fps=fps, profile="damaged")
        marks = flicker.transitions([f["intensity"] for f in data["frames"]])
        assert flicker.worst_window(marks, fps) <= 6


def test_transition_counter_known_signal():
    square = [1.0, 0.5, 1.0, 0.5, 1.0]
    assert flicker.transitions(square) == [1, 2, 3, 4]
    assert flicker.transitions([1.0, 0.95, 1.0, 0.95]) == []
    assert flicker.worst_window([0, 1, 2, 30], 25) == 3


def test_stutter_is_two_flashes_and_dip_is_one():
    for fps in (12, 25, 60):
        for kind, expected in (("stutter", 4), ("dip", 2)):
            event = flicker._event(flicker.random.Random(1), kind, 10, flicker.PROFILES["damaged"], fps)
            frames = flicker._render(60, fps, [0.0] * 60, 0.0, [event], 0, 0, 2.0, 8.0)
            assert len(flicker.transitions([f["intensity"] for f in frames])) == expected


def test_quiet_window_stays_clean():
    data = flicker.generate(seed=3, seconds=8, profile="damaged", quiet=[(2.0, 5.0)])
    for frame in data["frames"][50:125]:
        assert frame["glitch"] == 0.0 and abs(frame["intensity"] - 1.0) <= 0.04 + 1e-9


def test_boot_and_shutdown_reveal():
    frames = flicker.generate(seed=1, seconds=4, boot=1.0, shutdown=0.5)["frames"]
    reveal = [f["reveal"] for f in frames]
    assert reveal[0] < 0.05 and reveal[30] == 1.0 and reveal[-1] == 0.0
    assert reveal[:25] == sorted(reveal[:25])


def test_committed_timeline_matches_its_documented_command():
    committed = json.loads((ROOT / "examples/advanced/timeline.json").read_text(encoding="utf-8"))
    fresh = flicker.generate(seed=7, seconds=5, fps=25, boot=0.4, shutdown=0.3, quiet=[(2.6, 4.2)])
    assert committed == json.loads(json.dumps(fresh))


def test_invalid_input():
    with pytest.raises(ValueError):
        flicker.generate(profile="loud")
    with pytest.raises(ValueError):
        flicker.generate(fps=0)


# -- flash screening ----------------------------------------------------------------------------

def strobe(frames, period, size=(36, 64), area=1.0, high=1.0):
    columns = int(size[1] * area)
    for i in range(frames):
        image = np.zeros(size, dtype=np.float32)
        if (i // period) % 2:
            image[:, :columns] = high
        yield image


def test_flash_check_fails_fast_strobe_and_passes_slow_one():
    assert flash_check.analyse(strobe(50, 2), 25)["pass"] is False
    assert flash_check.analyse(strobe(50, 13), 25)["pass"] is True


def test_flash_check_ignores_small_area_and_small_swings():
    assert flash_check.analyse(strobe(50, 2, area=0.05), 25)["pass"] is True
    assert flash_check.analyse(strobe(50, 2, high=0.08), 25)["pass"] is True


def test_flash_area_is_a_quarter_of_a_ten_degree_field():
    # 341x256 on a 1024x768 screen; 16:9 is fitted to the width, 9:16 to the height
    assert flash_check.field_size(768, 1024) == (256, 341)
    assert flash_check.field_size(144, 256) == (64, 85)
    assert flash_check.field_size(1920, 1080) == (640, 852)
    # a strip covering 10 percent of the frame is over a quarter of the field around it
    assert flash_check.analyse(strobe(50, 2, area=0.10), 25)["pass"] is False


def test_relative_luminance_endpoints():
    pixels = np.array([[[255, 255, 255], [0, 0, 0], [0, 0, 255]]], dtype=np.uint8)
    assert flash_check.relative_luminance(pixels)[0] == pytest.approx([1.0, 0.0, 0.0722], abs=1e-4)


@pytest.mark.skipif(FFMPEG is None, reason="ffmpeg not on PATH")
def test_flash_check_reads_video(tmp_path):
    clip = tmp_path / "strobe.mp4"
    done = run(FFMPEG, "-v", "error", "-f", "lavfi", "-i",
               "color=black:s=320x180:r=25:d=2,format=gray,geq=lum='255*mod(floor(N/2)\\,2)'",
               "-pix_fmt", "yuv420p", clip)
    assert done.returncode == 0, done.stderr
    assert flash_check.main([str(clip), "--fps", "25"]) == 1
    if shutil.which("ffprobe"):
        assert flash_check.video_rate(clip) == 25
        assert flash_check.main([str(clip)]) == 1


# -- previews, templates, command lines ---------------------------------------------------------

def test_preview_loop_and_sheet(tmp_path):
    from PIL import Image
    for n in range(4):
        Image.new("RGB", (64, 36), (n * 60, 0, 0)).save(tmp_path / f"frame_{n:04d}.png")
    make_preview.loop(tmp_path, tmp_path / "a.webp", 25, 32, 70, 1)
    with Image.open(tmp_path / "a.webp") as image:
        assert image.n_frames == 4 and image.width == 32
    files = sorted(tmp_path.glob("*.png"))
    make_preview.sheet(tmp_path / "s.png", files, ["a"], 128, 2, 80)
    with Image.open(tmp_path / "s.png") as image:
        assert image.size == (128, 128)


def test_presets_and_panel_schema():
    presets = json.loads((ROOT / "templates/hologram-presets.json").read_text(encoding="utf-8"))["presets"]
    for preset in presets.values():
        holo_math.srgb_hex_to_linear(preset["color"])
        holo_math.srgb_hex_to_linear(preset["rimColor"])
        assert 0 <= preset["occlusion"] <= 1 and 0 <= preset["scanDepth"] <= 1
        assert preset["base"] >= 0 and preset["rim"] > 0 and preset["rimPower"] > 0
    panel = json.loads((ROOT / "templates/hud-panel.json").read_text(encoding="utf-8"))
    assert 1 <= len(panel["rows"]) <= 6
    assert all(0 <= row["value"] <= 1 for row in panel["rows"])


@pytest.mark.parametrize("name", ["plan_hologram", "flicker", "flash_check", "make_preview", "blender_hologram"])
def test_python_help(name):
    done = run(sys.executable, ROOT / "scripts" / f"{name}.py", "--help")
    assert done.returncode == 0 and "usage" in done.stdout.lower()


def test_plan_cli_exit_codes():
    script = ROOT / "scripts/plan_hologram.py"
    assert run(sys.executable, script, "--distance", 4.64, "--pitch", 8).returncode == 0
    assert run(sys.executable, script, "--distance", 6, "--pitch", 3).returncode == 1
    assert run(sys.executable, script, "--distance", -1).returncode == 2


def test_blender_args_need_an_output():
    with pytest.raises(SystemExit):
        blender_hologram.parse_args([])


@pytest.mark.skipif(NODE is None, reason="node not on PATH")
def test_render_help_and_panel_validation(tmp_path):
    assert run(NODE, ROOT / "scripts/render_web.mjs", "--help").returncode == 0
    assert run(NODE, ROOT / "scripts/render_web.mjs", "--no-such-flag").returncode == 2
    test = tmp_path / "t.mjs"
    test.write_text(
        f"import {{ validatePanel }} from '{(ROOT / 'scripts/hud-panel.mjs').as_uri()}';\n"
        "import { readFileSync } from 'node:fs';\n"
        "const spec = JSON.parse(readFileSync(process.argv[2], 'utf8'));\n"
        "console.log(JSON.stringify([validatePanel(spec, 600), validatePanel(spec, 100)]));\n",
        encoding="utf-8")
    done = run(NODE, test, ROOT / "templates/hud-panel.json")
    assert done.returncode == 0, done.stderr
    good, small = json.loads(done.stdout)
    assert good == [] and "cap height" in small[0]


@pytest.mark.skipif(NODE is None or not (MODULES / "playwright-core").is_dir(),
                    reason="three and playwright-core not installed")
def test_web_render_is_deterministic(tmp_path):
    images = []
    for name in ("a", "b"):
        done = run(NODE, ROOT / "scripts/render_web.mjs", "--root", ROOT, "--modules", MODULES,
                   "--scene", ROOT / "examples/basic/scene.mjs", "--width", 320, "--height", 180,
                   "--time", 0.4, "--out", tmp_path / name, timeout=180)
        assert done.returncode == 0, done.stderr
        images.append((tmp_path / name / "frame_0010.png").read_bytes())
    assert images[0] == images[1]
    from PIL import Image
    pixels = np.asarray(Image.open(tmp_path / "a/frame_0010.png").convert("RGB"), dtype=float)
    centre = pixels[40:140, 110:210]
    assert centre[..., 2].max() > 150 and pixels[:10, :10].mean() < 20


@pytest.mark.skipif(NODE is None or not (MODULES / "playwright-core").is_dir(),
                    reason="three and playwright-core not installed")
def test_web_render_rejects_a_timeline_at_another_rate(tmp_path):
    done = run(NODE, ROOT / "scripts/render_web.mjs", "--root", ROOT, "--modules", MODULES, "--scene",
               ROOT / "examples/basic/scene.mjs", "--timeline", ROOT / "examples/advanced/timeline.json",
               "--fps", 30, "--out", tmp_path / "x")
    assert done.returncode == 2 and "25 fps" in done.stderr


@pytest.mark.skipif(BLENDER is None, reason="Blender not available")
def test_blender_apply_and_render(tmp_path):
    out = tmp_path / "holo.png"
    done = run(*BLENDER, "--python-exit-code", 1, "--python", ROOT / "scripts/blender_hologram.py", "--",
               "--width", 160, "--height", 90, "--samples", 8, "--out", out,
               "--timeline", ROOT / "examples/advanced/timeline.json", "--frame", 86, timeout=1800)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    from PIL import Image
    pixels = np.asarray(Image.open(out).convert("RGB"), dtype=float)
    assert pixels[..., 2].max() > 150
