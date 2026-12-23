"""Build a hologram in Blender (verified on 5.3.1) and render it. Run inside Blender:

    blender -b -t 4 --python-exit-code 1 --python blender_hologram.py -- --out holo.png
    blender -b scene.blend -t 4 --python-exit-code 1 --python blender_hologram.py -- --object Body --save holo.blend

Without --object it builds a demonstration set (projector, projected speaker shell, wireframe,
point cloud, beam). With --object it replaces that mesh's materials and keys the timeline; --save then
keeps the file's own render settings, and --out renders a test still with the settings given here.

The material is Emission added to Transparent, the node equivalent of the premultiplied blend used by
hologram-material.mjs. EEVEE needs the Blended render method for it: with Dithered, the Blender
default, an additive surface renders as nothing at all.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import holo_math  # noqa: E402

PRESETS = HERE.parent / "templates" / "hologram-presets.json"
# Controls keyed by the timeline. Each is a Value node with this name in every hologram material.
CONTROLS = {"intensity": 1.0, "scan_phase": 0.0, "band_phase": 0.0, "glitch": 0.0, "seed": 0.0,
            "reveal_z": 1000.0}


class Graph:
    """Small helper so the node graph reads like the shader it mirrors."""

    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, **props):
        node = self.tree.nodes.new(kind)
        for key, value in props.items():
            setattr(node, key, value)
        return node

    def put(self, socket, value):
        if hasattr(value, "is_output"):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        node = self.node("ShaderNodeMath", operation=operation)
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs[0]

    def vector(self, operation, a, b=None, scale=None):
        node = self.node("ShaderNodeVectorMath", operation=operation)
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        if scale is not None:
            self.put(node.inputs["Scale"], scale)
        return node.outputs["Value" if operation == "DOT_PRODUCT" else "Vector"]

    def control(self, name):
        node = self.node("ShaderNodeValue", name=name, label=name)
        node.outputs[0].default_value = CONTROLS[name]
        return node.outputs[0]


def _empty_material(bpy, name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True  # deprecated in 5.x, where it is always on
    material.node_tree.nodes.clear()
    material.surface_render_method = "BLENDED"  # EEVEE: Dithered drops additive light entirely
    material.use_backface_culling = False
    return material


def _finish(graph, color, strength, alpha):
    """Surface = Emission(color, strength) + Transparent(1 - alpha)."""
    emission = graph.node("ShaderNodeEmission")
    graph.put(emission.inputs["Color"], color)
    graph.put(emission.inputs["Strength"], strength)
    transparent = graph.node("ShaderNodeBsdfTransparent")
    passed = graph.math("SUBTRACT", 1.0, alpha)
    combine = graph.node("ShaderNodeCombineColor")
    for socket in combine.inputs[:3]:
        graph.put(socket, passed)
    graph.put(transparent.inputs["Color"], combine.outputs[0])
    add = graph.node("ShaderNodeAddShader")
    graph.put(add.inputs[0], emission.outputs[0])
    graph.put(add.inputs[1], transparent.outputs[0])
    output = graph.node("ShaderNodeOutputMaterial")
    graph.put(output.inputs["Surface"], add.outputs[0])


def surface_material(bpy, preset, name="Holo_Surface", scan_freq=30.0, band_freq=0.45,
                     front_only=True, opacity=1.0):
    """scan_freq is in lines per world unit, from plan_hologram.py. Scanlines run along world Z.

    Blender shaders have no screen derivatives, so line anti-aliasing comes from render samples.
    """
    material = _empty_material(bpy, name)
    g = Graph(material.node_tree)
    geometry = g.node("ShaderNodeNewGeometry")
    xyz = g.node("ShaderNodeSeparateXYZ")
    g.put(xyz.inputs[0], geometry.outputs["Position"])
    z = xyz.outputs["Z"]

    # rim = (1 - |N.I|) ^ power, the same term as the GLSL
    facing = g.math("ABSOLUTE", g.vector("DOT_PRODUCT", geometry.outputs["Normal"], geometry.outputs["Incoming"]))
    rim = g.math("POWER", g.math("SUBTRACT", 1.0, g.math("MINIMUM", facing, 1.0)), preset["rimPower"])

    cycles = g.math("SUBTRACT", g.math("MULTIPLY", z, scan_freq), g.control("scan_phase"))
    wave = g.math("ADD", 0.5, g.math("MULTIPLY", 0.5, g.math("SINE", g.math("MULTIPLY", cycles, math.tau))))
    scan = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", preset["scanDepth"], g.math("SUBTRACT", 1.0, wave)))

    p = g.math("FRACT", g.math("SUBTRACT", g.math("MULTIPLY", z, band_freq), g.control("band_phase")))
    edges = []
    for low, high in ((0.0, 0.06), (0.06, 0.3)):
        step = g.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        g.put(step.inputs["Value"], p)
        g.put(step.inputs["From Min"], low)
        g.put(step.inputs["From Max"], high)
        edges.append(step.outputs["Result"])
    band = g.math("MULTIPLY", g.math("MULTIPLY", edges[0], g.math("SUBTRACT", 1.0, edges[1])), preset["bandGain"])

    base = g.vector("SCALE", holo_math.srgb_hex_to_linear(preset["color"]),
                    scale=g.math("ADD", preset["base"], g.math("MULTIPLY", band, 0.4)))
    edge = g.vector("SCALE", holo_math.srgb_hex_to_linear(preset["rimColor"]),
                    scale=g.math("MULTIPLY", rim, preset["rim"]))
    color = g.vector("ADD", base, edge)

    # Visibility: built up to reveal_z, random slices dimmed during a glitch, optionally front faces only.
    seen = g.math("LESS_THAN", z, g.control("reveal_z"))
    noise = g.node("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    slice_id = g.node("ShaderNodeCombineXYZ")
    g.put(slice_id.inputs["X"], g.math("FLOOR", g.math("MULTIPLY", z, 14.0)))
    g.put(slice_id.inputs["Y"], g.control("seed"))
    g.put(noise.inputs["Vector"], slice_id.outputs[0])
    threshold = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", g.control("glitch"), 0.35))
    dropped = g.math("GREATER_THAN", noise.outputs["Value"], threshold)
    seen = g.math("MULTIPLY", seen, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", dropped, 0.85)))
    if front_only:
        seen = g.math("MULTIPLY", seen, g.math("SUBTRACT", 1.0, geometry.outputs["Backfacing"]))

    strength = g.math("MULTIPLY", g.math("MULTIPLY", scan, g.control("intensity")), g.math("MULTIPLY", seen, opacity))
    alpha = g.math("MULTIPLY", g.math("MULTIPLY", preset["occlusion"], g.math("ADD", 0.35, rim)),
                   g.math("MULTIPLY", seen, opacity))
    _finish(g, color, strength, g.math("MINIMUM", alpha, 1.0))
    return material


def glow_material(bpy, color, strength, name):
    """Flat additive light for wires and points, following intensity and reveal."""
    material = _empty_material(bpy, name)
    g = Graph(material.node_tree)
    geometry = g.node("ShaderNodeNewGeometry")
    xyz = g.node("ShaderNodeSeparateXYZ")
    g.put(xyz.inputs[0], geometry.outputs["Position"])
    seen = g.math("LESS_THAN", xyz.outputs["Z"], g.control("reveal_z"))
    total = g.math("MULTIPLY", g.math("MULTIPLY", strength, g.control("intensity")), seen)
    _finish(g, (*color, 1.0), total, 0.0)
    return material


def beam_material(bpy, color, height, gain, name="Holo_Beam"):
    material = _empty_material(bpy, name)
    g = Graph(material.node_tree)
    geometry = g.node("ShaderNodeNewGeometry")
    coords = g.node("ShaderNodeTexCoord")
    xyz = g.node("ShaderNodeSeparateXYZ")
    g.put(xyz.inputs[0], coords.outputs["Object"])
    facing = g.math("ABSOLUTE", g.vector("DOT_PRODUCT", geometry.outputs["Normal"], geometry.outputs["Incoming"]))
    up = g.math("ADD", g.math("DIVIDE", xyz.outputs["Z"], height), 0.5)
    fall = g.math("POWER", g.math("MAXIMUM", g.math("SUBTRACT", 1.0, up), 0.0), 1.6)
    strength = g.math("MULTIPLY", g.math("MULTIPLY", g.math("POWER", facing, 2.0), fall),
                      g.math("MULTIPLY", gain, g.control("intensity")))
    _finish(g, (*color, 1.0), strength, 0.0)
    return material


def point_cloud_modifier(bpy, obj, material, density, radius, seed, instanced=False):
    """Geometry Nodes: replace the mesh with seeded surface points.

    Cycles renders a point cloud as spheres. EEVEE in 5.3.1 drew the same cloud as jagged streaks
    here, so instanced=True puts a low icosphere on every point instead.
    """
    tree = bpy.data.node_groups.new("Holo_Points", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    g = Graph(tree)
    source = g.node("NodeGroupInput")
    scatter = g.node("GeometryNodeDistributePointsOnFaces")
    g.put(scatter.inputs["Mesh"], source.outputs[0])
    g.put(scatter.inputs["Density"], density)
    g.put(scatter.inputs["Seed"], seed)
    shade = g.node("GeometryNodeSetMaterial")
    shade.inputs["Material"].default_value = material
    if instanced:
        dot = g.node("GeometryNodeMeshIcoSphere")
        g.put(dot.inputs["Radius"], radius)
        g.put(dot.inputs["Subdivisions"], 1)
        g.put(shade.inputs["Geometry"], dot.outputs["Mesh"])
        place = g.node("GeometryNodeInstanceOnPoints")
        g.put(place.inputs["Points"], scatter.outputs["Points"])
        g.put(place.inputs["Instance"], shade.outputs["Geometry"])
        result = place.outputs["Instances"]
    else:
        size = g.node("GeometryNodeSetPointRadius")
        g.put(size.inputs["Points"], scatter.outputs["Points"])
        g.put(size.inputs["Radius"], radius)
        g.put(shade.inputs["Geometry"], size.outputs["Points"])
        result = shade.outputs["Geometry"]
    sink = g.node("NodeGroupOutput")
    g.put(sink.inputs[0], result)
    modifier = obj.modifiers.new("HoloPoints", "NODES")
    modifier.node_group = tree
    return modifier


def key_timeline(materials, records, fps, scan_lines_per_s=2.0, band_per_s=0.5, jitter_object=None,
                 jitter_per_px=(0.0, 0.0, 0.0), z_range=(-1.0, 1.0), frame_start=1):
    """Keyframe the control nodes of every material from a flicker.py timeline.

    Timeline record 0 lands on frame_start. Jitter goes on delta_location, so it adds to any animation
    the object already has.
    """
    for index, record in enumerate(records):
        frame = frame_start + index
        seconds = index / fps
        reveal = record["reveal"]
        values = {
            "intensity": record["intensity"],
            "scan_phase": seconds * scan_lines_per_s,
            "band_phase": seconds * band_per_s,
            "glitch": record["glitch"],
            "seed": record["seed"],
            "reveal_z": 1000.0 if reveal >= 1 else z_range[0] + (z_range[1] - z_range[0]) * reveal,
        }
        for material in materials:
            for name, value in values.items():
                node = material.node_tree.nodes.get(name)
                if node is None:
                    continue
                socket = node.outputs[0]
                socket.default_value = value
                socket.keyframe_insert("default_value", frame=frame)
        if jitter_object:
            # jitter_x is in pixels at 1080 lines
            jitter_object.delta_location = [record["jitter_x"] * step for step in jitter_per_px]
            jitter_object.keyframe_insert("delta_location", frame=frame)


def jitter_step(scene, target):
    """Movement along the camera's right axis, in the target's parent space, worth one pixel at 1080 lines."""
    camera = scene.camera
    if camera is None:
        return (0.0, 0.0, 0.0)
    corners = camera.data.view_frame(scene=scene)
    frame_height = max(c.y for c in corners) - min(c.y for c in corners)
    if camera.data.type != "ORTHO":
        depth = -(camera.matrix_world.inverted() @ target.matrix_world.translation).z
        frame_height *= max(depth, 0.01) / -corners[0].z
    right = camera.matrix_world.to_3x3().col[0].normalized() * (frame_height / 1080)
    if target.parent:
        right = target.parent.matrix_world.to_3x3().inverted() @ right
    return tuple(right)


def world_z_range(bpy, target):
    """World Z extent after modifiers, for the reveal."""
    evaluated = target.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    zs = [(evaluated.matrix_world @ v.co).z for v in mesh.vertices]
    evaluated.to_mesh_clear()
    if not zs:
        sys.exit(f"{target.name} has no vertices")
    return min(zs), max(zs)


def _link(bpy, name, data):
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _mesh(bpy, name, profile, segments=96, material=None, smooth=True):
    vertices, faces = holo_math.revolve(profile, segments)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if smooth:
        mesh.shade_smooth()
        mesh.set_sharp_from_angle(angle=math.radians(35))
    if material:
        mesh.materials.append(material)
    return _link(bpy, name, mesh)


def _solid(bpy, name, color, metallic, roughness):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*holo_math.srgb_hex_to_linear(color), 1.0)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return material


def build_demo(bpy, preset, engine="cycles"):
    """Set and projection matching examples/advanced, in Blender's Z-up axes."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    color = holo_math.srgb_hex_to_linear(preset["color"])
    rim = holo_math.srgb_hex_to_linear(preset["rimColor"])

    _mesh(bpy, "Floor", [(40.0, -1.62), (0.0, -1.62)], 64, _solid(bpy, "Floor", "#3a404a", 0.0, 0.45), False)
    _mesh(bpy, "Puck", [(0.0, -1.62), (0.58, -1.62), (0.5, -1.4), (0.0, -1.4)], 96,
          _solid(bpy, "Puck", "#3b424d", 0.6, 0.35))
    lens = _mesh(bpy, "Lens", [(0.24, -1.395), (0.0, -1.395)], 64, glow_material(bpy, rim, 3.0, "Holo_Lens"), False)
    rod = _mesh(bpy, "Rod", [(0.0, -1.5), (0.045, -1.5), (0.045, 1.5), (0.0, 1.5)], 32,
                _solid(bpy, "Rod", "#b9a58a", 0.7, 0.35))
    rod.location = (-0.42, -1.1, -0.6)
    rod.rotation_euler = (0.0, math.radians(12), 0.0)

    profile = [(0.001, -0.6), (0.34, -0.6), (0.42, -0.57), (0.46, -0.5), (0.46, -0.16), (0.43, -0.13),
               (0.46, -0.1), (0.46, 0.42), (0.43, 0.52), (0.34, 0.57), (0.3, 0.57), (0.28, 0.53), (0.001, 0.53)]
    holder = _link(bpy, "Projection", None)
    holder.location = (0.0, 0.0, -0.05)
    surface = surface_material(bpy, preset, scan_freq=22.0)
    shell = _mesh(bpy, "Shell", profile, 96, surface)
    parts = [shell]
    for n, z in enumerate((-0.45, -0.38, -0.31, -0.24, 0.585)):
        radius = 0.465 if z < 0 else 0.2
        ring = [(radius + 0.008 * math.cos(a), z + 0.008 * math.sin(a))
                for a in (math.tau * i / 8 for i in range(9))]
        parts.append(_mesh(bpy, f"Ring{n}", ring, 96, surface))

    cloud = _mesh(bpy, "Scan", profile, 96)
    point_cloud_modifier(bpy, cloud, glow_material(bpy, rim, 1.2, "Holo_Points"), density=240.0,
                         radius=0.004, seed=11, instanced=engine == "eevee")
    parts.append(cloud)

    import bmesh
    mesh = bpy.data.meshes.new("Wire")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.86)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(glow_material(bpy, color, 0.35, "Holo_Wire"))
    wire = _link(bpy, "Wire", mesh)
    wire.modifiers.new("Wire", "WIREFRAME").thickness = 0.008
    parts.append(wire)
    for part in parts:
        part.parent = holder
        part.visible_shadow = False

    beam = _mesh(bpy, "Beam", [(0.22, -0.45), (0.6, 0.45)], 96, beam_material(bpy, color, 0.9, 0.55), False)
    beam.location = (0.0, 0.0, -0.95)
    beam.visible_shadow = False
    lens.visible_shadow = False

    spill = bpy.data.lights.new("Spill", "POINT")
    spill.color, spill.energy, spill.shadow_soft_size = color, 25.0, 0.3
    _link(bpy, "Spill", spill).location = (0.0, -0.35, -0.55)
    key = bpy.data.lights.new("Key", "SUN")
    key.color, key.energy = (1.0, 0.82, 0.62), 1.2
    _link(bpy, "Key", key).rotation_euler = (math.radians(50), 0.0, math.radians(-40))

    camera = bpy.data.cameras.new("Camera")
    camera.sensor_fit = "VERTICAL"
    camera.angle = math.radians(32)
    cam = _link(bpy, "Camera", camera)
    cam.location = (0.0, -5.8, 0.55)
    cam.rotation_euler = (math.radians(90 - 7), 0.0, 0.0)
    scene.camera = cam

    world = bpy.data.worlds.new("Stage")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*holo_math.srgb_hex_to_linear("#05070b"), 1.0)
    return holder


def add_bloom(bpy, scene, strength, threshold=0.8):
    """Blender 5.x compositor: a node group assigned to the scene, with a Glare node set to Bloom."""
    tree = bpy.data.node_groups.new("Holo_Bloom", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    g = Graph(tree)
    layers = g.node("CompositorNodeRLayers")
    glare = g.node("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold" if "Threshold" in glare.inputs else "Highlights Threshold"].default_value = threshold
    glare.inputs["Strength"].default_value = strength
    glare.inputs["Size"].default_value = 0.4
    g.put(glare.inputs["Image"], layers.outputs["Image"])
    sink = g.node("NodeGroupOutput")
    g.put(sink.inputs[0], glare.outputs["Image"])
    scene.compositing_node_group = tree


def configure_render(bpy, args):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES" if args.engine == "cycles" else "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
    scene.render.resolution_percentage = 100
    if args.engine == "cycles":
        scene.cycles.device = "CPU"
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        # Every additive layer a camera ray crosses costs one transparent bounce; past the limit the
        # ray stops and the background goes black behind the hologram.
        scene.cycles.transparent_max_bounces = 64
    else:
        scene.eevee.taa_render_samples = args.samples
    scene.view_settings.view_transform = args.view_transform
    scene.render.image_settings.file_format = "PNG"


def parse_args(argv):
    p = argparse.ArgumentParser(prog="blender_hologram.py", description="Build and render a Blender hologram.")
    p.add_argument("--preset", default="product-cyan", help="name in the presets file")
    p.add_argument("--presets", type=Path, default=PRESETS)
    p.add_argument("--object", help="apply the material to this mesh instead of building the demo set")
    p.add_argument("--scan-freq", type=float, default=30.0, help="lines per world unit (with --object)")
    p.add_argument("--scan-speed", type=float, default=2.0, help="line drift, lines per second (with --timeline)")
    p.add_argument("--timeline", type=Path, help="JSON from flicker.py to keyframe")
    p.add_argument("--frame", type=int, default=1, help="frame to render")
    p.add_argument("--engine", choices=("cycles", "eevee"), default="cycles")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--width", type=int, default=960)
    p.add_argument("--height", type=int, default=540)
    p.add_argument("--view-transform", default="Standard", help="Standard keeps the preset hue; AgX whitens it")
    p.add_argument("--bloom", type=float, default=0.6, help="glare strength; 0 to disable")
    p.add_argument("--out", type=Path, help="render this PNG")
    p.add_argument("--save", type=Path, help="save the .blend here")
    args = p.parse_args(argv)
    if not args.out and not args.save:
        p.error("give --out, --save or both")
    return args


def main(argv=None):
    if argv is None:
        # Inside Blender only what follows "--" is ours; plain Python (for --help) passes everything.
        if "--" in sys.argv:
            argv = sys.argv[sys.argv.index("--") + 1:]
        else:
            argv = sys.argv[1:] if Path(sys.argv[0]).name == Path(__file__).name else []
    args = parse_args(argv)
    import bpy

    presets = json.loads(args.presets.read_text(encoding="utf-8"))["presets"]
    if args.preset not in presets:
        sys.exit(f"unknown preset {args.preset!r}; choose from {', '.join(presets)}")
    preset = presets[args.preset]
    scene = bpy.context.scene
    if args.object:
        target = bpy.data.objects.get(args.object)
        if target is None or target.type != "MESH":
            sys.exit(f"--object {args.object!r} is not a mesh in this file")
        target.data.materials.clear()
        target.data.materials.append(surface_material(bpy, preset, scan_freq=args.scan_freq))
        target.visible_shadow = False
        z_range = world_z_range(bpy, target)
    else:
        target = build_demo(bpy, preset, args.engine)
        z_range = (-0.66, 0.54)
        configure_render(bpy, args)
        if args.bloom > 0:
            add_bloom(bpy, scene, args.bloom)
    bpy.context.view_layer.update()  # new objects have identity world matrices until this runs

    if args.timeline:
        data = json.loads(args.timeline.read_text(encoding="utf-8"))
        scene.render.fps = max(1, round(data["fps"]))
        scene.render.fps_base = scene.render.fps / data["fps"]  # 23.976 is 24 / 1.001
        scene.frame_start, scene.frame_end = 1, len(data["frames"])
        holo = [m for m in bpy.data.materials if m.name.startswith("Holo_")]
        key_timeline(holo, data["frames"], data["fps"], scan_lines_per_s=args.scan_speed,
                     jitter_object=target, jitter_per_px=jitter_step(scene, target), z_range=z_range)
    scene.frame_set(args.frame)

    # Needed even when the file is only saved: additive layers beyond the bounce limit turn black.
    scene.cycles.transparent_max_bounces = max(scene.cycles.transparent_max_bounces, 64)
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()))
    if args.out:
        if not scene.camera:
            sys.exit("the file has no active camera to render from")
        if args.object:  # after saving, so test-render settings do not replace the file's own
            configure_render(bpy, args)
            if args.bloom > 0:
                add_bloom(bpy, scene, args.bloom)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(args.out.resolve())
        bpy.ops.render.render(write_still=True)
        print(f"HOLO rendered {args.out.name} with {args.engine}")


if __name__ == "__main__":
    main()
