"""
blender_renderer.py
-------------------
Photorealistic 3D scene renderer using Blender's Python API.

This module renders documents as textured planes in a 3D scene with realistic
lighting, materials, and camera angles. Designed for generating high-fidelity
training samples with natural shadows, reflections, and depth-of-field effects.

Requirements:
- Blender 3.6+ with Python API (bpy)
- Run pipeline with Blender's bundled Python or install bpy as a module

Usage modes:
1. Subprocess: Spawn Blender with --python script
2. Module: Import bpy directly (requires bpy pip package or Blender Python)
"""

from __future__ import annotations

import json
import logging
import random
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

LOGGER = logging.getLogger(__name__)


@dataclass
class BlenderSceneConfig:
    """Configuration for a Blender scene render."""

    resolution_x: int = 1920
    resolution_y: int = 1440
    samples: int = 128
    use_denoiser: bool = True
    camera_distance: float = 2.5
    camera_angle_x: float = 0.0
    camera_angle_y: float = 0.0
    camera_fov: float = 40.0
    depth_of_field: bool = False
    dof_aperture: float = 2.8
    dof_focus_distance: float = 2.5
    hdri_path: Optional[str] = None
    environment_strength: float = 1.0
    sun_strength: float = 3.0
    sun_angle: Tuple[float, float] = (45.0, 30.0)
    ambient_occlusion: bool = True
    document_roughness: float = 0.4
    document_specular: float = 0.2
    table_material: str = "wood"
    include_props: bool = True
    motion_blur: bool = False
    chromatic_aberration: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "resolution_x": self.resolution_x,
            "resolution_y": self.resolution_y,
            "samples": self.samples,
            "use_denoiser": self.use_denoiser,
            "camera_distance": self.camera_distance,
            "camera_angle_x": self.camera_angle_x,
            "camera_angle_y": self.camera_angle_y,
            "camera_fov": self.camera_fov,
            "depth_of_field": self.depth_of_field,
            "dof_aperture": self.dof_aperture,
            "dof_focus_distance": self.dof_focus_distance,
            "hdri_path": self.hdri_path,
            "environment_strength": self.environment_strength,
            "sun_strength": self.sun_strength,
            "sun_angle": list(self.sun_angle),
            "ambient_occlusion": self.ambient_occlusion,
            "document_roughness": self.document_roughness,
            "document_specular": self.document_specular,
            "table_material": self.table_material,
            "include_props": self.include_props,
            "motion_blur": self.motion_blur,
            "chromatic_aberration": self.chromatic_aberration,
        }


@dataclass
class BlenderRenderResult:
    """Result from a Blender render operation."""

    image: Image.Image
    scene_config: BlenderSceneConfig
    document_corners_3d: List[Tuple[float, float, float]]
    document_corners_2d: List[Tuple[float, float]]
    camera_matrix: List[List[float]]
    render_time_seconds: float
    props_placed: List[Dict[str, Any]] = field(default_factory=list)


# Blender script template executed in subprocess mode
BLENDER_SCRIPT_TEMPLATE = '''
"""Blender render script for synthetic document generation."""
import bpy
import json
import math
import os
import sys
import time

# Parse config from environment
config = json.loads(os.environ.get("BLENDER_CONFIG", "{}"))
doc_texture_path = os.environ.get("DOC_TEXTURE_PATH", "")
output_path = os.environ.get("OUTPUT_PATH", "")

start_time = time.time()

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Scene settings
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU' if bpy.context.preferences.addons.get('cycles') else 'CPU'
scene.cycles.samples = config.get("samples", 128)
scene.render.resolution_x = config.get("resolution_x", 1920)
scene.render.resolution_y = config.get("resolution_y", 1440)
scene.render.film_transparent = False

if config.get("use_denoiser", True):
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'

# World/environment lighting
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
links = world.node_tree.links
nodes.clear()

hdri_path = config.get("hdri_path")
if hdri_path and os.path.exists(hdri_path):
    env_tex = nodes.new('ShaderNodeTexEnvironment')
    env_tex.image = bpy.data.images.load(hdri_path)
    background = nodes.new('ShaderNodeBackground')
    background.inputs['Strength'].default_value = config.get("environment_strength", 1.0)
    output = nodes.new('ShaderNodeOutputWorld')
    links.new(env_tex.outputs['Color'], background.inputs['Color'])
    links.new(background.outputs['Background'], output.inputs['Surface'])
else:
    background = nodes.new('ShaderNodeBackground')
    background.inputs['Color'].default_value = (0.8, 0.8, 0.85, 1.0)
    background.inputs['Strength'].default_value = 0.5
    output = nodes.new('ShaderNodeOutputWorld')
    links.new(background.outputs['Background'], output.inputs['Surface'])

# Sun lamp
sun_angle = config.get("sun_angle", [45.0, 30.0])
bpy.ops.object.light_add(type='SUN', location=(0, 0, 5))
sun = bpy.context.active_object
sun.rotation_euler = (math.radians(sun_angle[0]), 0, math.radians(sun_angle[1]))
sun.data.energy = config.get("sun_strength", 3.0)
sun.data.angle = math.radians(1.0)

# Fill light
bpy.ops.object.light_add(type='AREA', location=(-2, 2, 3))
fill = bpy.context.active_object
fill.data.energy = 50
fill.data.size = 2.0
fill.rotation_euler = (math.radians(60), math.radians(-30), 0)

# Table/surface
table_mat_type = config.get("table_material", "wood")
bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, -0.01))
table = bpy.context.active_object
table.name = "Table"

table_mat = bpy.data.materials.new(name="TableMaterial")
table_mat.use_nodes = True
table_nodes = table_mat.node_tree.nodes
table_links = table_mat.node_tree.links
bsdf = table_nodes.get("Principled BSDF")

if table_mat_type == "wood":
    bsdf.inputs['Base Color'].default_value = (0.35, 0.22, 0.12, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.6
elif table_mat_type == "marble":
    bsdf.inputs['Base Color'].default_value = (0.9, 0.88, 0.85, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.15
    bsdf.inputs['Specular IOR Level'].default_value = 0.5
elif table_mat_type == "fabric":
    bsdf.inputs['Base Color'].default_value = (0.25, 0.3, 0.35, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.85
elif table_mat_type == "metal":
    bsdf.inputs['Base Color'].default_value = (0.7, 0.7, 0.72, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.9
    bsdf.inputs['Roughness'].default_value = 0.3
else:
    bsdf.inputs['Base Color'].default_value = (0.8, 0.78, 0.75, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.5

table.data.materials.append(table_mat)

# Document plane
doc_aspect = 1.414  # A4 aspect
doc_width = 1.0
doc_height = doc_width * doc_aspect

bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
doc = bpy.context.active_object
doc.name = "Document"
doc.scale = (doc_width, doc_height, 1)
doc.rotation_euler = (0, 0, math.radians(random.uniform(-5, 5) if config.get("include_props") else 0))

# Document material with texture
doc_mat = bpy.data.materials.new(name="DocumentMaterial")
doc_mat.use_nodes = True
doc_nodes = doc_mat.node_tree.nodes
doc_links = doc_mat.node_tree.links

for node in doc_nodes:
    doc_nodes.remove(node)

output_node = doc_nodes.new('ShaderNodeOutputMaterial')
principled = doc_nodes.new('ShaderNodeBsdfPrincipled')
tex_image = doc_nodes.new('ShaderNodeTexImage')

if doc_texture_path and os.path.exists(doc_texture_path):
    tex_image.image = bpy.data.images.load(doc_texture_path)
    tex_image.image.colorspace_settings.name = 'sRGB'

principled.inputs['Roughness'].default_value = config.get("document_roughness", 0.4)
principled.inputs['Specular IOR Level'].default_value = config.get("document_specular", 0.2)

doc_links.new(tex_image.outputs['Color'], principled.inputs['Base Color'])
doc_links.new(principled.outputs['BSDF'], output_node.inputs['Surface'])

doc.data.materials.append(doc_mat)

# Props (pens, clips, etc.)
props_data = []
if config.get("include_props", True) and random.random() < 0.7:
    num_props = random.randint(1, 4)
    for i in range(num_props):
        prop_type = random.choice(["pen", "clip", "stapler", "coffee_ring"])
        px = random.uniform(-1.5, 1.5)
        py = random.uniform(-1.5, 1.5)

        if abs(px) < 0.6 and abs(py) < 0.8:
            px += 0.8 * (1 if px > 0 else -1)

        if prop_type == "pen":
            bpy.ops.mesh.primitive_cylinder_add(radius=0.015, depth=0.5, location=(px, py, 0.02))
            prop = bpy.context.active_object
            prop.rotation_euler = (math.radians(90), 0, math.radians(random.uniform(0, 180)))
        elif prop_type == "clip":
            bpy.ops.mesh.primitive_cube_add(size=0.05, location=(px, py, 0.02))
            prop = bpy.context.active_object
            prop.scale = (1, 0.3, 0.1)
        elif prop_type == "stapler":
            bpy.ops.mesh.primitive_cube_add(size=0.1, location=(px, py, 0.03))
            prop = bpy.context.active_object
            prop.scale = (1.5, 0.5, 0.3)
        else:
            bpy.ops.mesh.primitive_torus_add(major_radius=0.08, minor_radius=0.002, location=(px, py, 0.001))
            prop = bpy.context.active_object

        prop_mat = bpy.data.materials.new(name=f"PropMat_{i}")
        prop_mat.use_nodes = True
        prop_bsdf = prop_mat.node_tree.nodes.get("Principled BSDF")
        if prop_type == "coffee_ring":
            prop_bsdf.inputs['Base Color'].default_value = (0.4, 0.25, 0.15, 1.0)
            prop_bsdf.inputs['Alpha'].default_value = 0.3
        else:
            prop_bsdf.inputs['Base Color'].default_value = (
                random.uniform(0.1, 0.9),
                random.uniform(0.1, 0.9),
                random.uniform(0.1, 0.9),
                1.0
            )
        prop.data.materials.append(prop_mat)
        props_data.append({"type": prop_type, "location": [px, py]})

# Camera setup
cam_dist = config.get("camera_distance", 2.5)
cam_angle_x = math.radians(config.get("camera_angle_x", 0))
cam_angle_y = math.radians(config.get("camera_angle_y", 0))

cam_x = cam_dist * math.sin(cam_angle_y) * math.cos(cam_angle_x)
cam_y = -cam_dist * math.cos(cam_angle_y) * math.cos(cam_angle_x)
cam_z = cam_dist * math.sin(cam_angle_x) + 1.8

bpy.ops.object.camera_add(location=(cam_x, cam_y, cam_z))
camera = bpy.context.active_object
camera.name = "Camera"

direction = mathutils.Vector((0, 0, 0)) - camera.location
rot_quat = direction.to_track_quat('-Z', 'Y')
camera.rotation_euler = rot_quat.to_euler()

camera.data.lens_unit = 'FOV'
camera.data.angle = math.radians(config.get("camera_fov", 40))

if config.get("depth_of_field", False):
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = config.get("dof_focus_distance", 2.5)
    camera.data.dof.aperture_fstop = config.get("dof_aperture", 2.8)

scene.camera = camera

# Get document corners in 2D
import mathutils
doc_corners_local = [
    mathutils.Vector((-0.5, -0.5, 0)),
    mathutils.Vector((0.5, -0.5, 0)),
    mathutils.Vector((0.5, 0.5, 0)),
    mathutils.Vector((-0.5, 0.5, 0)),
]

doc_corners_3d = []
doc_corners_2d = []
for corner in doc_corners_local:
    world_co = doc.matrix_world @ corner
    doc_corners_3d.append(list(world_co))

    co_2d = bpy_extras.object_utils.world_to_camera_view(scene, camera, world_co)
    pixel_x = co_2d.x * scene.render.resolution_x
    pixel_y = (1 - co_2d.y) * scene.render.resolution_y
    doc_corners_2d.append([pixel_x, pixel_y])

# Camera matrix
cam_matrix = [list(row) for row in camera.matrix_world]

# Render
scene.render.filepath = output_path
scene.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)

render_time = time.time() - start_time

# Save metadata
meta_path = output_path.replace('.png', '_meta.json')
with open(meta_path, 'w') as f:
    json.dump({
        "document_corners_3d": doc_corners_3d,
        "document_corners_2d": doc_corners_2d,
        "camera_matrix": cam_matrix,
        "render_time_seconds": render_time,
        "props_placed": props_data,
    }, f, indent=2)

print(f"Render complete in {render_time:.2f}s")
'''


class BlenderRenderer:
    """
    Renders documents in photorealistic 3D scenes using Blender.

    Supports two execution modes:
    1. Subprocess mode (default): Spawns Blender as external process
    2. Direct mode: Uses bpy module if available (faster, no process overhead)
    """

    def __init__(
        self,
        cfg: Dict[str, Any],
        seed: int = 0,
        blender_path: Optional[str] = None,
    ):
        self.cfg = cfg
        self.blender_cfg = cfg.get("blender", {})
        self.rng = random.Random(seed)
        self.seed = seed

        self.blender_path = blender_path or self.blender_cfg.get("executable", "blender")
        self.hdri_dir = Path(self.blender_cfg.get("hdri_dir", "")).expanduser()
        self.hdri_files = self._discover_hdris()

        self._bpy_available = self._check_bpy()

    def _check_bpy(self) -> bool:
        """Check if bpy module is available for direct rendering."""
        try:
            import bpy  # noqa: F401

            return True
        except ImportError:
            return False

    def _discover_hdris(self) -> List[Path]:
        """Find HDRI environment maps."""
        if not self.hdri_dir.exists():
            return []
        patterns = ("*.hdr", "*.exr", "*.hdri")
        files: List[Path] = []
        for pattern in patterns:
            files.extend(self.hdri_dir.glob(pattern))
        return sorted(files)

    def render(
        self,
        document_image: Image.Image,
        profile: Optional[Dict[str, Any]] = None,
    ) -> BlenderRenderResult:
        """
        Render a document image in a 3D scene.

        Args:
            document_image: The document to place in the scene
            profile: Diversity profile with tags affecting scene setup

        Returns:
            BlenderRenderResult with rendered image and metadata
        """
        scene_cfg = self._build_scene_config(profile or {})

        if self._bpy_available:
            return self._render_direct(document_image, scene_cfg)
        else:
            return self._render_subprocess(document_image, scene_cfg)

    def _build_scene_config(self, profile: Dict[str, Any]) -> BlenderSceneConfig:
        """Build scene configuration based on profile tags."""
        tags = set(profile.get("all_tags", []))
        cfg = self.blender_cfg

        resolution_x = int(cfg.get("resolution_x", 1920))
        resolution_y = int(cfg.get("resolution_y", 1440))
        samples = int(cfg.get("samples", 128))

        camera_distance = self.rng.uniform(2.2, 3.0)
        camera_angle_x = self.rng.uniform(-5, 15)
        camera_angle_y = self.rng.uniform(-20, 20)

        if "birds_eye_perspective" in tags:
            camera_angle_x = self.rng.uniform(60, 85)
            camera_distance = self.rng.uniform(1.8, 2.5)
        elif "extreme_angle_perspective" in tags:
            camera_angle_x = self.rng.uniform(25, 45)
            camera_angle_y = self.rng.uniform(30, 60)
        elif "natural_hand_angle_perspective" in tags:
            camera_angle_x = self.rng.uniform(10, 25)
            camera_distance = self.rng.uniform(2.0, 2.8)

        sun_angle = (
            self.rng.uniform(30, 70),
            self.rng.uniform(-60, 60),
        )
        sun_strength = self.rng.uniform(2.0, 4.5)

        if "harsh_direct_sunlight" in tags:
            sun_strength = self.rng.uniform(5.0, 8.0)
        elif "dim_indoor_lighting" in tags:
            sun_strength = self.rng.uniform(0.5, 1.5)
        elif "mixed_artificial_natural_lighting" in tags:
            sun_strength = self.rng.uniform(1.5, 3.0)

        table_material = "wood"
        if "plain_light_surface" in tags:
            table_material = self.rng.choice(["wood", "laminate"])
        elif "plain_dark_surface" in tags:
            table_material = "dark_wood"
        elif "patterned_surface" in tags:
            table_material = self.rng.choice(["marble", "granite"])
        elif "fabric_surface" in tags:
            table_material = "fabric"
        elif "transparent_surface" in tags:
            table_material = "glass"
        elif "metal_surface" in tags:
            table_material = "metal"

        depth_of_field = self.rng.random() < 0.3 or "shallow_depth_of_field" in tags

        hdri_path = None
        if self.hdri_files and self.rng.random() < 0.6:
            hdri_path = str(self.rng.choice(self.hdri_files))

        include_props = self.rng.random() < 0.7 or "cluttered_environment" in tags or "other_documents_in_frame" in tags

        return BlenderSceneConfig(
            resolution_x=resolution_x,
            resolution_y=resolution_y,
            samples=samples,
            use_denoiser=cfg.get("use_denoiser", True),
            camera_distance=camera_distance,
            camera_angle_x=camera_angle_x,
            camera_angle_y=camera_angle_y,
            camera_fov=self.rng.uniform(35, 50),
            depth_of_field=depth_of_field,
            dof_aperture=self.rng.uniform(1.8, 5.6),
            dof_focus_distance=camera_distance,
            hdri_path=hdri_path,
            environment_strength=self.rng.uniform(0.8, 1.5),
            sun_strength=sun_strength,
            sun_angle=sun_angle,
            ambient_occlusion=True,
            document_roughness=self.rng.uniform(0.3, 0.6),
            document_specular=self.rng.uniform(0.1, 0.3),
            table_material=table_material,
            include_props=include_props,
            motion_blur=self.rng.random() < 0.05,
            chromatic_aberration=self.rng.uniform(0, 0.02) if self.rng.random() < 0.1 else 0,
        )

    def _render_subprocess(
        self,
        document_image: Image.Image,
        scene_cfg: BlenderSceneConfig,
    ) -> BlenderRenderResult:
        """Render using Blender as subprocess."""
        import os

        with tempfile.TemporaryDirectory() as tmpdir:
            doc_path = Path(tmpdir) / "document.png"
            output_path = Path(tmpdir) / "render.png"
            script_path = Path(tmpdir) / "render_script.py"

            document_image.save(doc_path, format="PNG")
            script_path.write_text(BLENDER_SCRIPT_TEMPLATE, encoding="utf-8")

            env = os.environ.copy()
            env["BLENDER_CONFIG"] = json.dumps(scene_cfg.to_dict())
            env["DOC_TEXTURE_PATH"] = str(doc_path)
            env["OUTPUT_PATH"] = str(output_path)

            cmd = [
                self.blender_path,
                "--background",
                "--python",
                str(script_path),
            ]

            try:
                result = subprocess.run(
                    cmd,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=300,
                )

                if result.returncode != 0:
                    LOGGER.error("Blender render failed: %s", result.stderr)
                    raise RuntimeError(f"Blender render failed: {result.stderr}")

            except FileNotFoundError:
                raise RuntimeError(f"Blender executable not found at '{self.blender_path}'. Install Blender or set blender.executable in config.")
            except subprocess.TimeoutExpired:
                raise RuntimeError("Blender render timed out after 5 minutes")

            rendered = Image.open(output_path).convert("RGB")
            meta_path = output_path.with_suffix(".json")
            meta_path_alt = Path(str(output_path).replace(".png", "_meta.json"))

            metadata = {}
            for mp in [meta_path, meta_path_alt]:
                if mp.exists():
                    metadata = json.loads(mp.read_text(encoding="utf-8"))
                    break

            return BlenderRenderResult(
                image=rendered,
                scene_config=scene_cfg,
                document_corners_3d=metadata.get("document_corners_3d", []),
                document_corners_2d=metadata.get("document_corners_2d", []),
                camera_matrix=metadata.get("camera_matrix", []),
                render_time_seconds=metadata.get("render_time_seconds", 0),
                props_placed=metadata.get("props_placed", []),
            )

    def _render_direct(
        self,
        document_image: Image.Image,
        scene_cfg: BlenderSceneConfig,
    ) -> BlenderRenderResult:
        """
        Render using bpy module directly.

        Note: This requires the bpy module to be installed, which is not
        trivially available via pip. In most cases, subprocess mode is used.
        """
        try:
            import bpy
            import bpy_extras.object_utils
            import mathutils
        except ImportError:
            return self._render_subprocess(document_image, scene_cfg)

        import time

        start_time = time.time()

        bpy.ops.wm.read_factory_settings(use_empty=True)

        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.samples = scene_cfg.samples
        scene.render.resolution_x = scene_cfg.resolution_x
        scene.render.resolution_y = scene_cfg.resolution_y

        if scene_cfg.use_denoiser:
            scene.cycles.use_denoising = True

        world = bpy.data.worlds.new("World")
        scene.world = world
        world.use_nodes = True

        bpy.ops.object.light_add(type="SUN", location=(0, 0, 5))
        sun = bpy.context.active_object
        import math

        sun.rotation_euler = (
            math.radians(scene_cfg.sun_angle[0]),
            0,
            math.radians(scene_cfg.sun_angle[1]),
        )
        sun.data.energy = scene_cfg.sun_strength

        bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, -0.01))

        doc_aspect = document_image.height / max(document_image.width, 1)
        doc_width = 1.0
        doc_height = doc_width * doc_aspect

        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
        doc = bpy.context.active_object
        doc.scale = (doc_width, doc_height, 1)

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            doc_path = f.name
            document_image.save(doc_path, format="PNG")

        doc_mat = bpy.data.materials.new(name="DocumentMaterial")
        doc_mat.use_nodes = True
        nodes = doc_mat.node_tree.nodes
        links = doc_mat.node_tree.links

        for node in nodes:
            nodes.remove(node)

        output_node = nodes.new("ShaderNodeOutputMaterial")
        principled = nodes.new("ShaderNodeBsdfPrincipled")
        tex_image = nodes.new("ShaderNodeTexImage")
        tex_image.image = bpy.data.images.load(doc_path)

        principled.inputs["Roughness"].default_value = scene_cfg.document_roughness
        links.new(tex_image.outputs["Color"], principled.inputs["Base Color"])
        links.new(principled.outputs["BSDF"], output_node.inputs["Surface"])

        doc.data.materials.append(doc_mat)

        cam_dist = scene_cfg.camera_distance
        cam_x = cam_dist * math.sin(math.radians(scene_cfg.camera_angle_y))
        cam_y = -cam_dist * math.cos(math.radians(scene_cfg.camera_angle_y))
        cam_z = cam_dist * math.sin(math.radians(scene_cfg.camera_angle_x)) + 1.8

        bpy.ops.object.camera_add(location=(cam_x, cam_y, cam_z))
        camera = bpy.context.active_object

        direction = mathutils.Vector((0, 0, 0)) - camera.location
        rot_quat = direction.to_track_quat("-Z", "Y")
        camera.rotation_euler = rot_quat.to_euler()

        camera.data.lens_unit = "FOV"
        camera.data.angle = math.radians(scene_cfg.camera_fov)

        if scene_cfg.depth_of_field:
            camera.data.dof.use_dof = True
            camera.data.dof.focus_distance = scene_cfg.dof_focus_distance
            camera.data.dof.aperture_fstop = scene_cfg.dof_aperture

        scene.camera = camera

        doc_corners_local = [
            mathutils.Vector((-0.5, -0.5, 0)),
            mathutils.Vector((0.5, -0.5, 0)),
            mathutils.Vector((0.5, 0.5, 0)),
            mathutils.Vector((-0.5, 0.5, 0)),
        ]

        doc_corners_3d = []
        doc_corners_2d = []
        for corner in doc_corners_local:
            world_co = doc.matrix_world @ corner
            doc_corners_3d.append(tuple(world_co))

            co_2d = bpy_extras.object_utils.world_to_camera_view(scene, camera, world_co)
            pixel_x = co_2d.x * scene.render.resolution_x
            pixel_y = (1 - co_2d.y) * scene.render.resolution_y
            doc_corners_2d.append((pixel_x, pixel_y))

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            output_path = f.name

        scene.render.filepath = output_path
        scene.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)

        render_time = time.time() - start_time

        rendered = Image.open(output_path).convert("RGB")

        import os

        os.unlink(doc_path)
        os.unlink(output_path)

        cam_matrix = [list(row) for row in camera.matrix_world]

        return BlenderRenderResult(
            image=rendered,
            scene_config=scene_cfg,
            document_corners_3d=doc_corners_3d,
            document_corners_2d=doc_corners_2d,
            camera_matrix=cam_matrix,
            render_time_seconds=render_time,
            props_placed=[],
        )

    def render_batch(
        self,
        documents: List[Image.Image],
        profiles: Optional[List[Dict[str, Any]]] = None,
    ) -> List[BlenderRenderResult]:
        """
        Render multiple documents (convenience wrapper).

        For true batch optimization, consider implementing a single Blender
        session that renders multiple frames.
        """
        profiles = profiles or [None] * len(documents)
        results = []
        for doc, profile in zip(documents, profiles):
            results.append(self.render(doc, profile))
        return results


def create_photorealistic_scene(
    document: Image.Image,
    cfg: Dict[str, Any],
    seed: int = 0,
    profile: Optional[Dict[str, Any]] = None,
) -> Tuple[Image.Image, Dict[str, Any]]:
    """
    Convenience function for one-off photorealistic rendering.

    Returns:
        Tuple of (rendered_image, metadata_dict)
    """
    renderer = BlenderRenderer(cfg, seed=seed)
    result = renderer.render(document, profile)

    metadata = {
        "renderer": "blender",
        "scene_config": result.scene_config.to_dict(),
        "document_corners_2d": result.document_corners_2d,
        "document_corners_3d": result.document_corners_3d,
        "camera_matrix": result.camera_matrix,
        "render_time_seconds": result.render_time_seconds,
        "props_placed": result.props_placed,
    }

    return result.image, metadata
