"""
artifact_simulator.py
---------------------
Physical artifact simulation for realistic document degradation.

Simulates:
- Staple marks and rust stains
- Paper clip impressions and shadows
- Hole punch marks
- Ink bleeding based on paper weight
- Coffee/tea ring stains
- Fold and crease marks
- Tape residue and marks

Uses OpenCV and Albumentations for image processing.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

try:
    import cv2

    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


# ── Artifact Specifications ───────────────────────────────────────────────────


@dataclass
class StapleSpec:
    """Specification for staple marks."""

    position: str = "top_left"  # top_left, top_right, top_center
    angle: float = -45.0  # Rotation angle
    rust_level: float = 0.0  # 0.0 = new, 1.0 = heavily rusted
    pressure: float = 0.7  # How deep the staple pressed
    style: str = "standard"  # standard, heavy_duty, mini


@dataclass
class PaperClipSpec:
    """Specification for paper clip marks."""

    position: str = "top_left"
    style: str = "standard"  # standard, binder, bulldog
    impression_depth: float = 0.5  # 0.0 = surface, 1.0 = deep
    shadow: bool = True
    angle: float = 0.0


@dataclass
class HolePunchSpec:
    """Specification for hole punch marks."""

    style: str = "two_hole"  # two_hole, three_hole, single
    position: str = "left"  # left, top
    margin: int = 30
    reinforcement: bool = False  # Reinforcement rings


@dataclass
class InkBleedSpec:
    """Specification for ink bleeding effect."""

    paper_weight: str = "standard"  # thin, standard, thick, glossy
    ink_type: str = "ballpoint"  # ballpoint, fountain, inkjet, laser
    bleed_amount: float = 0.5  # 0.0 = no bleed, 1.0 = heavy bleed


@dataclass
class StainSpec:
    """Specification for liquid stains."""

    stain_type: str = "coffee"  # coffee, tea, water, oil
    intensity: float = 0.5
    position: Tuple[float, float] = (0.5, 0.5)  # Relative position
    size: float = 0.15  # Relative to image size
    ring_only: bool = False  # Just the ring, not filled


@dataclass
class FoldSpec:
    """Specification for fold/crease marks."""

    fold_type: str = "horizontal"  # horizontal, vertical, diagonal, corner
    position: float = 0.5  # Relative position on axis
    sharpness: float = 0.7  # How sharp the fold is
    shadowed: bool = True


@dataclass
class TapeSpec:
    """Specification for tape marks."""

    tape_type: str = "clear"  # clear, masking, duct, correction
    position: str = "top"  # top, corner, tear_repair
    width: int = 20
    length: int = 80
    yellowed: bool = False  # Old tape yellowing


@dataclass
class ArtifactConfig:
    """Configuration for artifact simulation."""

    staple_probability: float = 0.08
    paper_clip_probability: float = 0.06
    hole_punch_probability: float = 0.05
    ink_bleeding_probability: float = 0.04
    liquid_stain_probability: float = 0.08
    fold_probability: float = 0.10
    tape_probability: float = 0.04
    seed: int = 0


class ArtifactSimulator:
    """
    Simulates physical artifacts on document images.
    """

    def __init__(self, cfg: Any, seed: int = 0):
        if isinstance(cfg, dict):
            self.cfg = cfg.get("artifacts", cfg)
        elif hasattr(cfg, "__dict__"):
            self.cfg = cfg.__dict__
        else:
            self.cfg = {}
        self.rng = random.Random(seed)
        np.random.seed(seed)

    # ── Staple Marks ──────────────────────────────────────────────────────────

    def apply_staple(self, img: Image.Image, spec: StapleSpec) -> Image.Image:
        """Apply staple mark to image."""
        img = img.copy()
        draw = ImageDraw.Draw(img)
        w, h = img.size

        # Get position
        positions = {
            "top_left": (35, 35),
            "top_right": (w - 35, 35),
            "top_center": (w // 2, 35),
        }
        cx, cy = positions.get(spec.position, (35, 35))

        # Staple dimensions by style
        dimensions = {
            "standard": (12, 8),
            "heavy_duty": (18, 10),
            "mini": (8, 5),
        }
        staple_w, staple_h = dimensions.get(spec.style, (12, 8))

        # Draw staple impression
        base_color = (160, 160, 160)  # Gray metal

        # Add rust if specified
        if spec.rust_level > 0:
            rust_r = int(160 + spec.rust_level * 60)
            rust_g = int(160 - spec.rust_level * 80)
            rust_b = int(160 - spec.rust_level * 100)
            base_color = (rust_r, rust_g, rust_b)

        # Pressure affects opacity
        alpha = int(200 * spec.pressure)

        # Create staple shape (rotated rectangle with legs)
        staple_img = Image.new("RGBA", (staple_w * 3, staple_h * 3), (0, 0, 0, 0))
        staple_draw = ImageDraw.Draw(staple_img)

        # Top bar
        staple_draw.rectangle(
            [staple_w // 2, staple_h // 2, staple_w * 2.5, staple_h],
            fill=(*base_color, alpha),
        )
        # Left leg
        staple_draw.rectangle(
            [staple_w // 2, staple_h, staple_w // 2 + 2, staple_h * 2],
            fill=(*base_color, alpha),
        )
        # Right leg
        staple_draw.rectangle(
            [staple_w * 2.5 - 2, staple_h, staple_w * 2.5, staple_h * 2],
            fill=(*base_color, alpha),
        )

        # Rotate
        staple_img = staple_img.rotate(spec.angle, expand=True, resample=Image.BICUBIC)

        # Calculate paste position
        paste_x = cx - staple_img.width // 2
        paste_y = cy - staple_img.height // 2

        # Add paper depression effect
        if spec.pressure > 0.3:
            depression = Image.new("RGBA", (staple_w * 2, staple_h * 3), (0, 0, 0, 0))
            dep_draw = ImageDraw.Draw(depression)
            dep_draw.ellipse(
                [0, 0, staple_w * 2, staple_h * 3],
                fill=(200, 200, 200, int(50 * spec.pressure)),
            )
            depression = depression.rotate(spec.angle, expand=True)
            img.paste(
                depression,
                (paste_x - 5, paste_y - 5),
                depression,
            )

        # Paste staple
        img.paste(staple_img, (paste_x, paste_y), staple_img)

        # Add rust stain around staple
        if spec.rust_level > 0.3:
            rust_stain = self._create_rust_stain(
                int(staple_w * 3),
                spec.rust_level,
            )
            rust_stain = rust_stain.rotate(spec.angle, expand=True)
            img.paste(
                rust_stain,
                (paste_x - staple_w, paste_y - staple_h),
                rust_stain,
            )

        return img

    def _create_rust_stain(self, size: int, intensity: float) -> Image.Image:
        """Create a rust stain texture."""
        img = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Create irregular rust spots
        num_spots = int(5 + intensity * 10)
        for _ in range(num_spots):
            x = self.rng.randint(size // 4, size * 7 // 4)
            y = self.rng.randint(size // 4, size * 7 // 4)
            r = self.rng.randint(2, int(5 + intensity * 5))

            # Rust colors (orange-brown range)
            rust_r = self.rng.randint(150, 200)
            rust_g = self.rng.randint(60, 100)
            rust_b = self.rng.randint(20, 50)
            alpha = int(100 * intensity * self.rng.uniform(0.5, 1.0))

            draw.ellipse(
                [x - r, y - r, x + r, y + r],
                fill=(rust_r, rust_g, rust_b, alpha),
            )

        return img.filter(ImageFilter.GaussianBlur(radius=1))

    # ── Paper Clip Marks ──────────────────────────────────────────────────────

    def apply_paper_clip(self, img: Image.Image, spec: PaperClipSpec) -> Image.Image:
        """Apply paper clip impression and shadow."""
        img = img.copy()
        w, h = img.size

        positions = {
            "top_left": (40, 60),
            "top_right": (w - 40, 60),
            "bottom_left": (40, h - 60),
        }
        cx, cy = positions.get(spec.position, (40, 60))

        if spec.style == "standard":
            clip_img = self._create_paper_clip(50, 20, spec.impression_depth)
        elif spec.style == "binder":
            clip_img = self._create_binder_clip(60, 30, spec.impression_depth)
        else:  # bulldog
            clip_img = self._create_bulldog_clip(50, 35, spec.impression_depth)

        # Rotate
        clip_img = clip_img.rotate(spec.angle, expand=True, resample=Image.BICUBIC)

        # Add shadow if specified
        if spec.shadow:
            shadow = self._create_shadow(clip_img, offset=(3, 3), blur=4)
            img.paste(
                shadow,
                (cx - clip_img.width // 2 + 3, cy - clip_img.height // 2 + 3),
                shadow,
            )

        # Paste clip
        img.paste(
            clip_img,
            (cx - clip_img.width // 2, cy - clip_img.height // 2),
            clip_img,
        )

        return img

    def _create_paper_clip(self, length: int, width: int, depth: float) -> Image.Image:
        """Create standard paper clip shape."""
        img = Image.new("RGBA", (length + 20, width * 3 + 20), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        alpha = int(180 * depth)
        color = (180, 180, 185, alpha)

        # Wire thickness
        wire = 2

        # Outer loop
        draw.arc([10, 10, length + 10, width * 2 + 10], 90, 270, fill=color, width=wire)
        draw.line([(length // 2 + 10, 10), (length + 10, 10)], fill=color, width=wire)
        draw.line([(length // 2 + 10, width * 2 + 10), (length + 10, width * 2 + 10)], fill=color, width=wire)

        # Inner loop
        draw.arc([15, 15, length - 5, width * 2 + 5], 90, 270, fill=color, width=wire)

        return img

    def _create_binder_clip(self, width: int, height: int, depth: float) -> Image.Image:
        """Create binder clip shape."""
        img = Image.new("RGBA", (width + 20, height + 40), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        alpha = int(200 * depth)
        body_color = (40, 40, 40, alpha)  # Black metal
        wire_color = (180, 180, 180, alpha)  # Silver wire

        # Body
        draw.rectangle([10, 20, width + 10, height + 20], fill=body_color)

        # Handles (wire)
        draw.arc([5, 5, 25, 25], 180, 360, fill=wire_color, width=2)
        draw.arc([width - 5, 5, width + 15, 25], 180, 360, fill=wire_color, width=2)

        return img

    def _create_bulldog_clip(self, width: int, height: int, depth: float) -> Image.Image:
        """Create bulldog clip shape."""
        img = Image.new("RGBA", (width + 20, height + 20), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        alpha = int(200 * depth)
        color = (60, 60, 60, alpha)

        # Triangular body
        points = [
            (width // 2 + 10, 10),
            (10, height + 10),
            (width + 10, height + 10),
        ]
        draw.polygon(points, fill=color)

        return img

    def _create_shadow(
        self,
        source: Image.Image,
        offset: Tuple[int, int] = (5, 5),
        blur: int = 5,
        opacity: float = 0.3,
    ) -> Image.Image:
        """Create a shadow from an image."""
        # Get alpha channel
        if source.mode == "RGBA":
            alpha = source.split()[3]
        else:
            alpha = source.convert("L")

        # Create shadow
        shadow = Image.new("RGBA", source.size, (0, 0, 0, 0))
        shadow_color = (0, 0, 0, int(255 * opacity))
        shadow.paste(shadow_color, mask=alpha)

        # Blur
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=blur))

        return shadow

    # ── Hole Punch Marks ──────────────────────────────────────────────────────

    def apply_hole_punch(self, img: Image.Image, spec: HolePunchSpec) -> Image.Image:
        """Apply hole punch marks."""
        img = img.copy()
        draw = ImageDraw.Draw(img)
        w, h = img.size

        hole_radius = 12
        hole_spacing = 100

        if spec.style == "two_hole":
            if spec.position == "left":
                holes = [(spec.margin, h // 3), (spec.margin, 2 * h // 3)]
            else:  # top
                holes = [(w // 3, spec.margin), (2 * w // 3, spec.margin)]
        elif spec.style == "three_hole":
            if spec.position == "left":
                holes = [
                    (spec.margin, h // 4),
                    (spec.margin, h // 2),
                    (spec.margin, 3 * h // 4),
                ]
            else:
                holes = [
                    (w // 4, spec.margin),
                    (w // 2, spec.margin),
                    (3 * w // 4, spec.margin),
                ]
        else:  # single
            if spec.position == "left":
                holes = [(spec.margin, h // 2)]
            else:
                holes = [(w // 2, spec.margin)]

        for cx, cy in holes:
            # Draw hole (dark circle with edge effect)
            draw.ellipse(
                [cx - hole_radius, cy - hole_radius, cx + hole_radius, cy + hole_radius],
                fill=(20, 20, 20),  # Dark hole
                outline=(100, 100, 100),
                width=2,
            )

            # Inner shadow
            draw.ellipse(
                [
                    cx - hole_radius + 2,
                    cy - hole_radius + 2,
                    cx + hole_radius - 2,
                    cy + hole_radius - 2,
                ],
                fill=(40, 40, 40),
            )

            # Reinforcement ring
            if spec.reinforcement:
                draw.ellipse(
                    [
                        cx - hole_radius - 5,
                        cy - hole_radius - 5,
                        cx + hole_radius + 5,
                        cy + hole_radius + 5,
                    ],
                    outline=(200, 200, 200),
                    width=3,
                )

        return img

    # ── Ink Bleeding ──────────────────────────────────────────────────────────

    def apply_ink_bleed(self, img: Image.Image, spec: InkBleedSpec) -> Image.Image:
        """Apply ink bleeding effect based on paper and ink type."""
        if not CV2_AVAILABLE:
            return img

        arr = np.array(img)

        # Paper weight affects bleed
        bleed_kernels = {
            "thin": (5, 3),  # Large spread
            "standard": (3, 2),
            "thick": (2, 1),
            "glossy": (1, 0),  # No bleed
        }
        kernel_size, iterations = bleed_kernels.get(spec.paper_weight, (3, 2))

        # Ink type affects bleed pattern
        ink_effects = {
            "fountain": {"spread": 1.3, "feather": True},
            "ballpoint": {"spread": 0.8, "feather": False},
            "inkjet": {"spread": 1.0, "feather": True},
            "laser": {"spread": 0.5, "feather": False},
        }
        ink_effect = ink_effects.get(spec.ink_type, {"spread": 1.0, "feather": False})

        # Apply dilation for ink spread
        if kernel_size > 0 and iterations > 0:
            # Find dark pixels (text/ink)
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
            _, mask = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)

            # Dilate to simulate spread
            actual_kernel = int(kernel_size * spec.bleed_amount * ink_effect["spread"])
            if actual_kernel > 0:
                kernel = np.ones((actual_kernel, actual_kernel), np.uint8)
                dilated = cv2.dilate(mask, kernel, iterations=int(iterations * spec.bleed_amount))

                # Apply feathering
                if ink_effect["feather"]:
                    dilated = cv2.GaussianBlur(dilated, (5, 5), 1)

                # Blend with original
                dilated_3ch = cv2.cvtColor(dilated, cv2.COLOR_GRAY2RGB)
                alpha = spec.bleed_amount * 0.3
                arr = cv2.addWeighted(arr, 1.0, 255 - dilated_3ch, alpha, 0)

        return Image.fromarray(arr)

    # ── Liquid Stains ─────────────────────────────────────────────────────────

    def apply_stain(self, img: Image.Image, spec: StainSpec) -> Image.Image:
        """Apply liquid stain (coffee, tea, water, oil)."""
        img = img.copy()
        w, h = img.size

        cx = int(spec.position[0] * w)
        cy = int(spec.position[1] * h)
        radius = int(min(w, h) * spec.size)

        stain_colors = {
            "coffee": (139, 90, 43),  # Brown
            "tea": (180, 130, 70),  # Light brown
            "water": (220, 225, 230),  # Very light blue-gray
            "oil": (200, 190, 140),  # Yellow-ish
        }
        color = stain_colors.get(spec.stain_type, (139, 90, 43))

        stain_img = Image.new("RGBA", (radius * 2 + 20, radius * 2 + 20), (0, 0, 0, 0))
        stain_draw = ImageDraw.Draw(stain_img)

        if spec.ring_only:
            # Just the ring (cup mark)
            ring_width = max(3, int(radius * 0.15))
            for i in range(ring_width):
                alpha = int(spec.intensity * 150 * (1 - i / ring_width))
                stain_draw.ellipse(
                    [10 + i, 10 + i, radius * 2 + 10 - i, radius * 2 + 10 - i],
                    outline=(*color, alpha),
                    width=2,
                )
        else:
            # Filled stain with gradient
            for i in range(radius, 0, -2):
                progress = i / radius
                alpha = int(spec.intensity * 80 * progress)
                stain_draw.ellipse(
                    [
                        10 + radius - i,
                        10 + radius - i,
                        10 + radius + i,
                        10 + radius + i,
                    ],
                    fill=(*color, alpha),
                )

        # Add irregular edges
        stain_img = stain_img.filter(ImageFilter.GaussianBlur(radius=2))

        # Paste onto image
        paste_x = cx - radius - 10
        paste_y = cy - radius - 10
        img.paste(stain_img, (paste_x, paste_y), stain_img)

        return img

    # ── Fold and Crease Marks ─────────────────────────────────────────────────

    def apply_fold(self, img: Image.Image, spec: FoldSpec) -> Image.Image:
        """Apply fold/crease mark."""
        img = img.copy()
        draw = ImageDraw.Draw(img)
        w, h = img.size

        if spec.fold_type == "horizontal":
            y = int(h * spec.position)
            line_points = [(0, y), (w, y)]
        elif spec.fold_type == "vertical":
            x = int(w * spec.position)
            line_points = [(x, 0), (x, h)]
        elif spec.fold_type == "diagonal":
            if spec.position < 0.5:
                line_points = [(0, 0), (w, h)]
            else:
                line_points = [(w, 0), (0, h)]
        else:  # corner
            corner_size = int(min(w, h) * 0.15)
            # This would need triangle fold effect
            return img

        # Draw fold line
        width = int(2 + spec.sharpness * 3)
        fold_color = (180, 180, 180)  # Light gray

        # Main fold line
        draw.line(line_points, fill=fold_color, width=width)

        # Shadow on one side
        if spec.shadowed:
            shadow_offset = 2
            if spec.fold_type == "horizontal":
                shadow_points = [(0, line_points[0][1] + shadow_offset), (w, line_points[1][1] + shadow_offset)]
            elif spec.fold_type == "vertical":
                shadow_points = [(line_points[0][0] + shadow_offset, 0), (line_points[1][0] + shadow_offset, h)]
            else:
                shadow_points = line_points  # Skip for diagonal

            shadow_color = (150, 150, 150)
            draw.line(shadow_points, fill=shadow_color, width=1)

        return img

    # ── Tape Marks ────────────────────────────────────────────────────────────

    def apply_tape(self, img: Image.Image, spec: TapeSpec) -> Image.Image:
        """Apply tape mark."""
        img = img.copy()
        w, h = img.size

        # Create tape overlay
        tape_img = Image.new("RGBA", (spec.length, spec.width), (0, 0, 0, 0))
        tape_draw = ImageDraw.Draw(tape_img)

        if spec.tape_type == "clear":
            tape_color = (255, 255, 255, 40)
            edge_color = (200, 200, 200, 80)
        elif spec.tape_type == "masking":
            tape_color = (230, 220, 190, 150)
            edge_color = (200, 190, 160, 180)
        elif spec.tape_type == "duct":
            tape_color = (100, 100, 100, 200)
            edge_color = (80, 80, 80, 220)
        else:  # correction
            tape_color = (255, 255, 255, 230)
            edge_color = (240, 240, 240, 255)

        # Yellowing for old tape
        if spec.yellowed:
            r, g, b, a = tape_color
            tape_color = (min(255, r + 30), g, max(0, b - 20), a)

        # Draw tape body
        tape_draw.rectangle([0, 0, spec.length, spec.width], fill=tape_color)

        # Draw edges
        tape_draw.line([(0, 0), (spec.length, 0)], fill=edge_color, width=1)
        tape_draw.line([(0, spec.width - 1), (spec.length, spec.width - 1)], fill=edge_color, width=1)

        # Position tape
        positions = {
            "top": (w // 2 - spec.length // 2, 10),
            "corner": (10, 10),
            "tear_repair": (w // 2 - spec.length // 2, h // 2),
        }
        px, py = positions.get(spec.position, (10, 10))

        # Add slight rotation for realism
        angle = self.rng.uniform(-5, 5)
        tape_img = tape_img.rotate(angle, expand=True, resample=Image.BICUBIC)

        img.paste(tape_img, (px, py), tape_img)

        return img

    # ── Combined Application ──────────────────────────────────────────────────

    def apply_random_artifacts(
        self,
        img: Image.Image,
        artifact_probs: Dict[str, float],
    ) -> Tuple[Image.Image, List[str]]:
        """
        Apply random artifacts based on probabilities.

        Returns:
            Tuple of (augmented image, list of applied artifact names)
        """
        applied = []

        if self.rng.random() < artifact_probs.get("staple", 0.15):
            spec = StapleSpec(
                position=self.rng.choice(["top_left", "top_right"]),
                rust_level=self.rng.uniform(0, 0.7),
                pressure=self.rng.uniform(0.5, 1.0),
            )
            img = self.apply_staple(img, spec)
            applied.append("staple")

        if self.rng.random() < artifact_probs.get("paper_clip", 0.12):
            spec = PaperClipSpec(
                position=self.rng.choice(["top_left", "top_right"]),
                style=self.rng.choice(["standard", "binder"]),
                shadow=True,
            )
            img = self.apply_paper_clip(img, spec)
            applied.append("paper_clip")

        if self.rng.random() < artifact_probs.get("hole_punch", 0.08):
            spec = HolePunchSpec(
                style=self.rng.choice(["two_hole", "three_hole"]),
                reinforcement=self.rng.random() < 0.3,
            )
            img = self.apply_hole_punch(img, spec)
            applied.append("hole_punch")

        if self.rng.random() < artifact_probs.get("stain", 0.10):
            spec = StainSpec(
                stain_type=self.rng.choice(["coffee", "tea", "water"]),
                intensity=self.rng.uniform(0.3, 0.7),
                position=(self.rng.uniform(0.2, 0.8), self.rng.uniform(0.2, 0.8)),
                ring_only=self.rng.random() < 0.4,
            )
            img = self.apply_stain(img, spec)
            applied.append(f"stain_{spec.stain_type}")

        if self.rng.random() < artifact_probs.get("fold", 0.15):
            spec = FoldSpec(
                fold_type=self.rng.choice(["horizontal", "vertical"]),
                position=self.rng.uniform(0.3, 0.7),
                sharpness=self.rng.uniform(0.4, 0.9),
            )
            img = self.apply_fold(img, spec)
            applied.append("fold")

        if self.rng.random() < artifact_probs.get("tape", 0.06):
            spec = TapeSpec(
                tape_type=self.rng.choice(["clear", "masking"]),
                position=self.rng.choice(["top", "corner"]),
                yellowed=self.rng.random() < 0.4,
            )
            img = self.apply_tape(img, spec)
            applied.append("tape")

        if self.rng.random() < artifact_probs.get("ink_bleed", 0.10):
            spec = InkBleedSpec(
                paper_weight=self.rng.choice(["thin", "standard", "thick"]),
                ink_type=self.rng.choice(["fountain", "inkjet", "ballpoint"]),
                bleed_amount=self.rng.uniform(0.3, 0.8),
            )
            img = self.apply_ink_bleed(img, spec)
            applied.append("ink_bleed")

        return img, applied
