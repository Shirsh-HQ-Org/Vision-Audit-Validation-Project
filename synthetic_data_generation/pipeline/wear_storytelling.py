"""
Document Wear Storytelling Module - Wear patterns with physical causation.

Provides wear patterns that tell a believable story:
- Fold lines (letter fold for envelope)
- Coffee rings (left on desk with mug)
- Clip marks (was attached to documents)
- Punch holes with reinforcement rings (filed in binder)
- Edge tears near staple (forcefully removed)
- Faded header (top was exposed to light)

Each effect has a physical cause that determines its placement.

Tools: OpenCV, Pillow, NumPy
"""

import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


class WearCause(Enum):
    """Physical causes of document wear."""

    ENVELOPE_FOLD = "envelope_fold"
    WALLET_FOLD = "wallet_fold"
    DESK_COFFEE = "desk_coffee"
    DESK_TEA = "desk_tea"
    CLIP_ATTACHMENT = "clip_attachment"
    BINDER_FILING = "binder_filing"
    STAPLE_REMOVAL = "staple_removal"
    SUN_EXPOSURE = "sun_exposure"
    HAND_OILS = "hand_oils"
    RUBBER_BAND = "rubber_band"
    WATER_SPLASH = "water_splash"
    AGE_YELLOWING = "age_yellowing"
    REPEATED_HANDLING = "repeated_handling"


class WearStory(Enum):
    """Complete wear narratives."""

    OFFICE_FILED = "office_filed"
    WALLET_CARRIED = "wallet_carried"
    DESK_STORED = "desk_stored"
    ARCHIVE_AGED = "archive_aged"
    FREQUENTLY_REFERENCED = "frequently_referenced"
    HASTILY_REMOVED = "hastily_removed"


@dataclass
class WearConfig:
    """Configuration for wear storytelling."""

    envelope_fold_probability: float = 0.10
    wallet_fold_probability: float = 0.05
    coffee_ring_probability: float = 0.06
    clip_mark_probability: float = 0.08
    punch_holes_probability: float = 0.07
    staple_tear_probability: float = 0.05
    sun_fade_probability: float = 0.08
    handling_wear_probability: float = 0.12

    seed: Optional[int] = None


class FoldSimulator:
    """Simulates fold marks from various causes."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

    def apply_letter_fold(self, image: Image.Image, num_folds: int = 2) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply letter tri-fold (for envelope).

        Standard letter fold: two horizontal creases at 1/3 and 2/3 height.
        """
        width, height = image.size
        result = image.copy()
        draw = ImageDraw.Draw(result)

        fold_positions = []

        for i in range(1, num_folds + 1):
            fold_y = int(height * i / (num_folds + 1))
            fold_y += random.randint(-5, 5)
            fold_positions.append(fold_y)

            for offset in range(-2, 3):
                y = fold_y + offset
                if 0 <= y < height:
                    intensity = 30 - abs(offset) * 8
                    shadow_color = (intensity, intensity, intensity)

                    for x in range(width):
                        wobble = random.randint(-1, 1)
                        if 0 <= y + wobble < height:
                            pixel = result.getpixel((x, y + wobble))
                            new_pixel = tuple(max(0, min(255, p - intensity)) for p in pixel[:3])
                            if len(pixel) == 4:
                                new_pixel = new_pixel + (pixel[3],)
                            result.putpixel((x, y + wobble), new_pixel)

        return result, {
            "wear": "letter_fold",
            "cause": WearCause.ENVELOPE_FOLD.value,
            "fold_positions": fold_positions,
            "story": "Document was folded to fit in standard envelope",
        }

    def apply_wallet_fold(self, image: Image.Image) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply wallet fold (carried in pocket).

        Two perpendicular folds to quarter the document.
        """
        width, height = image.size
        result = image.copy()

        h_fold = height // 2 + random.randint(-10, 10)
        v_fold = width // 2 + random.randint(-10, 10)

        result_array = np.array(result).astype(float)

        for offset in range(-3, 4):
            y = h_fold + offset
            if 0 <= y < height:
                intensity = (4 - abs(offset)) * 8
                result_array[y, :, :3] = np.clip(result_array[y, :, :3] - intensity, 0, 255)

        for offset in range(-3, 4):
            x = v_fold + offset
            if 0 <= x < width:
                intensity = (4 - abs(offset)) * 8
                result_array[:, x, :3] = np.clip(result_array[:, x, :3] - intensity, 0, 255)

        corner_wear = random.uniform(0.85, 0.95)
        margin = min(width, height) // 8

        corners = [
            (0, 0, margin, margin),
            (width - margin, 0, width, margin),
            (0, height - margin, margin, height),
            (width - margin, height - margin, width, height),
        ]

        for x1, y1, x2, y2 in corners:
            x1, x2 = max(0, x1), min(width, x2)
            y1, y2 = max(0, y1), min(height, y2)
            result_array[y1:y2, x1:x2, :3] = result_array[y1:y2, x1:x2, :3] * corner_wear + 255 * (1 - corner_wear)

        result = Image.fromarray(result_array.astype(np.uint8))

        return result, {
            "wear": "wallet_fold",
            "cause": WearCause.WALLET_FOLD.value,
            "h_fold": h_fold,
            "v_fold": v_fold,
            "story": "Document was folded and carried in wallet/pocket",
        }


class StainSimulator:
    """Simulates stains from realistic causes."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

    def apply_coffee_ring(
        self, image: Image.Image, position: Optional[Tuple[int, int]] = None, ring_radius: Optional[int] = None
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply coffee mug ring stain.

        Ring shape with darker edge, lighter center.
        Positioned where a mug would naturally be placed.
        """
        width, height = image.size
        result = image.convert("RGBA")

        if ring_radius is None:
            ring_radius = random.randint(30, 50)

        if position is None:
            margin = ring_radius + 20
            corners = [
                (margin, margin),
                (width - margin, margin),
                (margin, height - margin),
                (width - margin, height - margin),
            ]
            position = random.choice(corners)

        cx, cy = position

        stain = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        stain_draw = ImageDraw.Draw(stain)

        ring_width = random.randint(3, 8)
        coffee_color = (139, 90, 43, random.randint(60, 100))

        stain_draw.ellipse([(cx - ring_radius, cy - ring_radius), (cx + ring_radius, cy + ring_radius)], outline=coffee_color, width=ring_width)

        inner_radius = ring_radius - ring_width - 5
        if inner_radius > 10:
            inner_color = (150, 110, 70, random.randint(20, 40))
            stain_draw.ellipse([(cx - inner_radius, cy - inner_radius), (cx + inner_radius, cy + inner_radius)], fill=inner_color)

        stain = stain.filter(ImageFilter.GaussianBlur(radius=2))

        result = Image.alpha_composite(result, stain)

        return result.convert("RGB"), {
            "wear": "coffee_ring",
            "cause": WearCause.DESK_COFFEE.value,
            "position": position,
            "radius": ring_radius,
            "story": "Coffee mug was placed on document on desk",
        }

    def apply_hand_oil_marks(self, image: Image.Image, num_marks: int = 3) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply finger/hand oil marks.

        Light smudges where document is typically held.
        """
        width, height = image.size
        result = image.convert("RGBA")

        holding_zones = [
            (0, height // 3, width // 6, 2 * height // 3),
            (5 * width // 6, height // 3, width, 2 * height // 3),
            (width // 3, height - height // 6, 2 * width // 3, height),
        ]

        marks_applied = []
        for _ in range(num_marks):
            zone = random.choice(holding_zones)
            x = random.randint(zone[0], zone[2])
            y = random.randint(zone[1], zone[3])

            mark = Image.new("RGBA", (width, height), (255, 255, 255, 0))
            mark_draw = ImageDraw.Draw(mark)

            mark_width = random.randint(15, 25)
            mark_height = random.randint(25, 40)
            mark_color = (180, 160, 140, random.randint(15, 30))

            mark_draw.ellipse([(x - mark_width, y - mark_height), (x + mark_width, y + mark_height)], fill=mark_color)

            mark = mark.filter(ImageFilter.GaussianBlur(radius=5))
            result = Image.alpha_composite(result, mark)
            marks_applied.append((x, y))

        return result.convert("RGB"), {
            "wear": "hand_oils",
            "cause": WearCause.HAND_OILS.value,
            "marks": marks_applied,
            "story": "Document shows oils from repeated handling",
        }


class ClipMarkSimulator:
    """Simulates marks from clips and attachments."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)

    def apply_paper_clip_mark(self, image: Image.Image, position: str = "top") -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply paper clip indentation marks.

        Two small indentations where clip pressed the paper.
        """
        width, height = image.size
        result = image.copy()
        draw = ImageDraw.Draw(result)

        if position == "top":
            clip_x = random.randint(width // 4, 3 * width // 4)
            clip_y = 15
        elif position == "top_left":
            clip_x = 30
            clip_y = 30
        else:
            clip_x = width - 30
            clip_y = 30

        indent_color = (180, 180, 180)

        draw.ellipse([(clip_x - 8, clip_y - 3), (clip_x - 2, clip_y + 3)], fill=indent_color)
        draw.ellipse([(clip_x + 2, clip_y - 3), (clip_x + 8, clip_y + 3)], fill=indent_color)

        draw.line([(clip_x - 5, clip_y + 5), (clip_x + 5, clip_y + 5)], fill=(200, 200, 200), width=1)

        return result, {
            "wear": "clip_mark",
            "cause": WearCause.CLIP_ATTACHMENT.value,
            "position": position,
            "story": "Document was clipped to other papers",
        }

    def apply_binder_punch_holes(self, image: Image.Image, num_holes: int = 2, with_reinforcement: bool = True) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply hole punch marks for binder filing.

        Standard 2-hole or 3-hole punch pattern.
        """
        width, height = image.size
        result = image.copy()
        draw = ImageDraw.Draw(result)

        hole_x = 25
        hole_radius = 5
        hole_spacing = height // (num_holes + 1)

        holes = []
        for i in range(1, num_holes + 1):
            hole_y = i * hole_spacing

            draw.ellipse([(hole_x - hole_radius, hole_y - hole_radius), (hole_x + hole_radius, hole_y + hole_radius)], fill=(245, 245, 240))

            draw.ellipse(
                [(hole_x - hole_radius, hole_y - hole_radius), (hole_x + hole_radius, hole_y + hole_radius)], outline=(180, 180, 180), width=1
            )

            if with_reinforcement:
                reinforcement_radius = hole_radius + 5
                draw.ellipse(
                    [(hole_x - reinforcement_radius, hole_y - reinforcement_radius), (hole_x + reinforcement_radius, hole_y + reinforcement_radius)],
                    outline=(220, 220, 210),
                    width=3,
                )

            holes.append((hole_x, hole_y))

        return result, {
            "wear": "punch_holes",
            "cause": WearCause.BINDER_FILING.value,
            "num_holes": num_holes,
            "with_reinforcement": with_reinforcement,
            "holes": holes,
            "story": "Document was punched and filed in binder",
        }


class FadeSimulator:
    """Simulates fading from various causes."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

    def apply_sun_fade(self, image: Image.Image, exposed_edge: str = "top", fade_depth: int = 100) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply sun exposure fading.

        One edge is more faded (was exposed to light in storage).
        """
        width, height = image.size
        img_array = np.array(image).astype(float)

        if exposed_edge == "top":
            gradient = np.linspace(1.3, 1.0, min(fade_depth, height))
            gradient = np.pad(gradient, (0, max(0, height - fade_depth)), constant_values=1.0)
            gradient = gradient.reshape(-1, 1, 1)
        elif exposed_edge == "bottom":
            gradient = np.linspace(1.0, 1.3, height)
            gradient[-fade_depth:] = np.linspace(1.0, 1.3, min(fade_depth, height))
            gradient = gradient.reshape(-1, 1, 1)
        elif exposed_edge == "left":
            gradient = np.linspace(1.3, 1.0, min(fade_depth, width))
            gradient = np.pad(gradient, (0, max(0, width - fade_depth)), constant_values=1.0)
            gradient = gradient.reshape(1, -1, 1)
        else:
            gradient = np.ones(width)
            gradient[-fade_depth:] = np.linspace(1.0, 1.3, min(fade_depth, width))
            gradient = gradient.reshape(1, -1, 1)

        result_array = img_array * gradient + (gradient - 1) * 50
        result_array = np.clip(result_array, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "wear": "sun_fade",
            "cause": WearCause.SUN_EXPOSURE.value,
            "exposed_edge": exposed_edge,
            "fade_depth": fade_depth,
            "story": f"Document {exposed_edge} edge was exposed to sunlight in storage",
        }

    def apply_age_yellowing(self, image: Image.Image, intensity: float = 0.2, edge_focus: bool = True) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply age-related yellowing.

        Edges yellow more (more exposure to air).
        """
        width, height = image.size
        img_array = np.array(image).astype(float)

        yellow_tint = np.array([0, -5, -20]) * intensity

        if edge_focus:
            edge_mask = np.ones((height, width))
            margin = min(width, height) // 10

            for i in range(margin):
                factor = (margin - i) / margin * 0.5 + 0.5
                if i < height:
                    edge_mask[i, :] *= factor
                    edge_mask[height - 1 - i, :] *= factor
                if i < width:
                    edge_mask[:, i] *= factor
                    edge_mask[:, width - 1 - i] *= factor

            edge_mask = edge_mask.reshape(height, width, 1)
            yellow_tint_array = yellow_tint.reshape(1, 1, 3) * edge_mask
        else:
            yellow_tint_array = yellow_tint.reshape(1, 1, 3)

        result_array = img_array + yellow_tint_array
        result_array = np.clip(result_array, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "wear": "age_yellowing",
            "cause": WearCause.AGE_YELLOWING.value,
            "intensity": intensity,
            "edge_focus": edge_focus,
            "story": "Document has aged and yellowed over time",
        }


class TearSimulator:
    """Simulates tears and damage from removal."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)

    def apply_staple_removal_tear(self, image: Image.Image, corner: str = "top_left") -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply tear from staple removal.

        Small tear/damage where staple was pulled out.
        """
        width, height = image.size
        result = image.convert("RGBA")
        draw = ImageDraw.Draw(result)

        if corner == "top_left":
            tear_x, tear_y = 20, 20
        elif corner == "top_right":
            tear_x, tear_y = width - 20, 20
        else:
            tear_x, tear_y = 20, 20

        tear_points = []
        for i in range(6):
            angle = i * (2 * math.pi / 6) + random.uniform(-0.3, 0.3)
            radius = random.randint(5, 12)
            px = tear_x + radius * math.cos(angle)
            py = tear_y + radius * math.sin(angle)
            tear_points.append((px, py))

        draw.polygon(tear_points, fill=(250, 248, 245, 255), outline=(200, 195, 190, 255))

        hole_radius = 2
        draw.ellipse([(tear_x - hole_radius, tear_y - hole_radius), (tear_x + hole_radius, tear_y + hole_radius)], fill=(255, 255, 252, 255))

        return result.convert("RGB"), {
            "wear": "staple_tear",
            "cause": WearCause.STAPLE_REMOVAL.value,
            "corner": corner,
            "story": "Document was forcefully removed from stapled stack",
        }


class WearStoryGenerator:
    """
    Generates complete wear narratives.

    Applies multiple related wear effects that tell a coherent story.
    """

    def __init__(self, config: Optional[WearConfig] = None):
        self.config = config or WearConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

        self.fold_sim = FoldSimulator(self.config.seed)
        self.stain_sim = StainSimulator(self.config.seed)
        self.clip_sim = ClipMarkSimulator(self.config.seed)
        self.fade_sim = FadeSimulator(self.config.seed)
        self.tear_sim = TearSimulator(self.config.seed)

    def apply_office_filed_story(self, image: Image.Image) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Apply wear pattern for office-filed document."""
        result = image
        effects = []

        result, meta = self.clip_sim.apply_binder_punch_holes(result, num_holes=2, with_reinforcement=True)
        effects.append(meta)

        result, meta = self.fade_sim.apply_age_yellowing(result, intensity=0.15, edge_focus=True)
        effects.append(meta)

        if random.random() < 0.5:
            result, meta = self.clip_sim.apply_paper_clip_mark(result, position="top")
            effects.append(meta)

        return result, effects

    def apply_desk_stored_story(self, image: Image.Image) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Apply wear pattern for desk-stored document."""
        result = image
        effects = []

        if random.random() < 0.6:
            result, meta = self.stain_sim.apply_coffee_ring(result)
            effects.append(meta)

        result, meta = self.stain_sim.apply_hand_oil_marks(result, num_marks=2)
        effects.append(meta)

        result, meta = self.fade_sim.apply_sun_fade(result, exposed_edge="top", fade_depth=80)
        effects.append(meta)

        return result, effects

    def apply_wallet_carried_story(self, image: Image.Image) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Apply wear pattern for wallet-carried document."""
        result = image
        effects = []

        result, meta = self.fold_sim.apply_wallet_fold(result)
        effects.append(meta)

        result, meta = self.stain_sim.apply_hand_oil_marks(result, num_marks=4)
        effects.append(meta)

        img_array = np.array(result).astype(float)
        wear_factor = 0.92
        img_array = img_array * wear_factor + 255 * (1 - wear_factor)
        result = Image.fromarray(img_array.astype(np.uint8))
        effects.append(
            {
                "wear": "overall_wear",
                "cause": WearCause.REPEATED_HANDLING.value,
                "story": "Document shows wear from being carried and handled repeatedly",
            }
        )

        return result, effects

    def apply_random_story(self, image: Image.Image) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Apply random coherent wear story."""
        stories = [
            self.apply_office_filed_story,
            self.apply_desk_stored_story,
            self.apply_wallet_carried_story,
        ]

        story_func = random.choice(stories)
        return story_func(image)


class WearStoryFactory:
    """Factory for specific wear scenarios."""

    @staticmethod
    def create_archived_document(image: Image.Image, age_years: int = 5, seed: Optional[int] = None) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Create an old archived document."""
        config = WearConfig(seed=seed)
        generator = WearStoryGenerator(config)

        result = image
        effects = []

        result, meta = generator.clip_sim.apply_binder_punch_holes(result)
        effects.append(meta)

        intensity = min(0.4, age_years * 0.05)
        result, meta = generator.fade_sim.apply_age_yellowing(result, intensity=intensity)
        effects.append(meta)

        result, meta = generator.fade_sim.apply_sun_fade(result, exposed_edge="top", fade_depth=150)
        effects.append(meta)

        return result, effects

    @staticmethod
    def create_frequently_used_receipt(image: Image.Image, seed: Optional[int] = None) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Create a frequently handled receipt."""
        config = WearConfig(seed=seed)
        generator = WearStoryGenerator(config)

        result, effects = generator.apply_wallet_carried_story(image)

        result, meta = generator.fold_sim.apply_letter_fold(result, num_folds=1)
        effects.append(meta)

        return result, effects
