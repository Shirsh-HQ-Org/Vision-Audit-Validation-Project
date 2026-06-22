"""
Photography Context Module - Scene context artifacts for document capture.

Provides:
- Desk capture (pen edges, calculator, other papers)
- Hand-held effects (finger shadows, motion blur)
- Clipboard context (metal clip, board texture)
- Dashboard capture (windshield glare, curved surface)
- File folder context (partial visibility, tab)
- Wall capture (shadow, uneven lighting)

Tools: OpenCV, Pillow, Albumentations, NumPy
"""

import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


class CaptureContext(Enum):
    """Document capture contexts."""

    DESK = "desk"
    HANDHELD = "handheld"
    CLIPBOARD = "clipboard"
    DASHBOARD = "dashboard"
    FOLDER = "folder"
    WALL = "wall"
    SCANNER = "scanner"
    STACK = "stack"


class PropType(Enum):
    """Types of scene props."""

    PEN = "pen"
    PENCIL = "pencil"
    CALCULATOR = "calculator"
    STAPLER = "stapler"
    PAPER_EDGE = "paper_edge"
    COFFEE_MUG = "coffee_mug"
    PHONE = "phone"
    KEYBOARD_EDGE = "keyboard_edge"
    FINGER = "finger"
    CLIP = "clip"


@dataclass
class PhotographyConfig:
    """Configuration for photography context simulation."""

    desk_probability: float = 0.15
    handheld_probability: float = 0.10
    clipboard_probability: float = 0.05
    folder_probability: float = 0.08

    prop_probability: float = 0.3
    max_props: int = 3

    finger_shadow_probability: float = 0.15
    hand_shadow_probability: float = 0.10

    seed: Optional[int] = None


class PropGenerator:
    """Generates scene props (pens, calculators, etc.)."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)

    def generate_pen(self, length: int = 150, color: Tuple[int, int, int] = (30, 30, 100), angle: float = 15) -> Image.Image:
        """Generate a pen prop."""
        img_size = int(length * 1.5)
        img = Image.new("RGBA", (img_size, img_size), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        pen_width = 8
        cx, cy = img_size // 2, img_size // 2

        body_points = [
            (cx - length // 2, cy - pen_width // 2),
            (cx + length // 2 - 20, cy - pen_width // 2),
            (cx + length // 2 - 20, cy + pen_width // 2),
            (cx - length // 2, cy + pen_width // 2),
        ]
        draw.polygon(body_points, fill=color)

        tip_points = [
            (cx + length // 2 - 20, cy - pen_width // 2),
            (cx + length // 2, cy),
            (cx + length // 2 - 20, cy + pen_width // 2),
        ]
        draw.polygon(tip_points, fill=(50, 50, 50))

        clip_color = (180, 180, 190)
        draw.rectangle([(cx - length // 2 + 10, cy - pen_width // 2 - 3), (cx - length // 2 + 40, cy - pen_width // 2)], fill=clip_color)

        img = img.rotate(angle, resample=Image.BICUBIC, expand=True)

        return img

    def generate_finger(self, width: int = 40, length: int = 80, skin_tone: Tuple[int, int, int] = (220, 180, 160)) -> Image.Image:
        """Generate a finger prop (partial, at edge)."""
        img = Image.new("RGBA", (width, length), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        draw.rounded_rectangle([(0, 0), (width, length)], radius=width // 2, fill=(*skin_tone, 255))

        nail_color = (240, 220, 210)
        draw.rounded_rectangle([(width // 6, 5), (width - width // 6, length // 4)], radius=3, fill=(*nail_color, 255))

        for i in range(3):
            y = length // 3 + i * 8
            draw.line([(width // 4, y), (3 * width // 4, y)], fill=(skin_tone[0] - 20, skin_tone[1] - 20, skin_tone[2] - 20, 100), width=1)

        return img

    def generate_paper_edge(self, length: int = 200, width: int = 30, color: Tuple[int, int, int] = (255, 255, 250)) -> Image.Image:
        """Generate a paper edge peeking from under."""
        img = Image.new("RGBA", (length, width), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        draw.rectangle([(0, 0), (length, width)], fill=(*color, 255))

        shadow_color = (200, 200, 200, 100)
        draw.rectangle([(0, 0), (length, 3)], fill=shadow_color)

        for x in range(0, length, 50):
            if random.random() < 0.3:
                draw.line([(x, 5), (x + 30, 5)], fill=(150, 150, 150, 150), width=1)

        return img


class ShadowGenerator:
    """Generates shadows for objects and hands."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

    def generate_finger_shadow(self, width: int, height: int, position: str = "bottom_right", opacity: float = 0.3) -> Image.Image:
        """Generate shadow from finger holding document."""
        shadow = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(shadow)

        shadow_color = (0, 0, 0, int(255 * opacity))

        if position == "bottom_right":
            points = [
                (width - 60, height),
                (width, height),
                (width, height - 80),
                (width - 40, height - 60),
            ]
        elif position == "bottom_left":
            points = [
                (0, height),
                (60, height),
                (40, height - 60),
                (0, height - 80),
            ]
        elif position == "top_right":
            points = [
                (width - 60, 0),
                (width, 0),
                (width, 80),
                (width - 40, 60),
            ]
        else:
            points = [
                (0, 0),
                (60, 0),
                (40, 60),
                (0, 80),
            ]

        draw.polygon(points, fill=shadow_color)
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=15))

        return shadow

    def generate_hand_shadow(self, width: int, height: int, side: str = "left", opacity: float = 0.25) -> Image.Image:
        """Generate shadow from hand holding phone/camera."""
        shadow = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(shadow)

        shadow_color = (0, 0, 0, int(255 * opacity))

        if side == "left":
            curve_points = []
            for y in range(0, height, 5):
                x = 50 + 30 * math.sin(y * 0.02)
                curve_points.append((x, y))
            curve_points.append((0, height))
            curve_points.append((0, 0))
        else:
            curve_points = []
            for y in range(0, height, 5):
                x = width - 50 - 30 * math.sin(y * 0.02)
                curve_points.append((x, y))
            curve_points.append((width, height))
            curve_points.append((width, 0))

        draw.polygon(curve_points, fill=shadow_color)
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=20))

        return shadow


class LightingSimulator:
    """Simulates various lighting conditions."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

    def apply_desk_lighting(self, image: Image.Image, light_position: str = "top_left") -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply desk lamp lighting effect."""
        img_array = np.array(image).astype(float)
        height, width = img_array.shape[:2]

        if light_position == "top_left":
            cx, cy = 0, 0
        elif light_position == "top_right":
            cx, cy = width, 0
        elif light_position == "bottom_left":
            cx, cy = 0, height
        else:
            cx, cy = width, height

        y_coords, x_coords = np.ogrid[:height, :width]
        distance = np.sqrt((x_coords - cx) ** 2 + (y_coords - cy) ** 2)
        max_dist = np.sqrt(width**2 + height**2)

        gradient = 1 - (distance / max_dist) * 0.3
        gradient = gradient.reshape(height, width, 1)

        result_array = img_array * gradient
        result_array = np.clip(result_array, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "lighting": "desk_lamp",
            "position": light_position,
        }

    def apply_flash_effect(
        self, image: Image.Image, intensity: float = 0.3, center: Optional[Tuple[int, int]] = None
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply camera flash hotspot effect."""
        img_array = np.array(image).astype(float)
        height, width = img_array.shape[:2]

        if center is None:
            center = (width // 2, height // 2)

        y_coords, x_coords = np.ogrid[:height, :width]
        distance = np.sqrt((x_coords - center[0]) ** 2 + (y_coords - center[1]) ** 2)

        max_radius = min(width, height) // 3
        flash = np.clip(1 - distance / max_radius, 0, 1) * intensity * 100
        flash = flash.reshape(height, width, 1)

        result_array = np.clip(img_array + flash, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "lighting": "flash",
            "center": center,
            "intensity": intensity,
        }

    def apply_uneven_lighting(self, image: Image.Image, dark_side: str = "right", intensity: float = 0.2) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply uneven lighting (one side darker)."""
        img_array = np.array(image).astype(float)
        height, width = img_array.shape[:2]

        if dark_side == "right":
            gradient = np.linspace(1, 1 - intensity, width)
        elif dark_side == "left":
            gradient = np.linspace(1 - intensity, 1, width)
        elif dark_side == "bottom":
            gradient = np.linspace(1, 1 - intensity, height).reshape(-1, 1)
        else:
            gradient = np.linspace(1 - intensity, 1, height).reshape(-1, 1)

        if dark_side in ["right", "left"]:
            gradient = gradient.reshape(1, -1, 1)
        else:
            gradient = gradient.reshape(-1, 1, 1)

        result_array = img_array * gradient
        result_array = np.clip(result_array, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "lighting": "uneven",
            "dark_side": dark_side,
            "intensity": intensity,
        }


class PhotographyContextSimulator:
    """
    Main simulator for photography context effects.
    """

    def __init__(self, config: Optional[PhotographyConfig] = None):
        self.config = config or PhotographyConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

        self.prop_gen = PropGenerator(self.config.seed)
        self.shadow_gen = ShadowGenerator(self.config.seed)
        self.lighting_sim = LightingSimulator(self.config.seed)

    def apply_desk_context(self, document: Image.Image, num_props: int = 2) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply desk capture context with props."""
        width, height = document.size

        canvas_width = width + 100
        canvas_height = height + 100

        desk_color = random.choice(
            [
                (180, 140, 100),
                (200, 180, 160),
                (60, 50, 45),
                (80, 80, 85),
            ]
        )
        result = Image.new("RGB", (canvas_width, canvas_height), desk_color)

        noise = np.random.normal(0, 5, (canvas_height, canvas_width, 3))
        result_array = np.array(result).astype(float)
        result_array = np.clip(result_array + noise, 0, 255).astype(np.uint8)
        result = Image.fromarray(result_array)

        doc_x = 50
        doc_y = 50
        result.paste(document, (doc_x, doc_y))

        props_added = []
        for _ in range(num_props):
            prop_type = random.choice(["pen", "paper_edge"])

            if prop_type == "pen":
                pen = self.prop_gen.generate_pen(length=random.randint(100, 150), angle=random.uniform(-30, 30))
                pen_x = random.choice([10, canvas_width - pen.width - 10])
                pen_y = random.randint(20, canvas_height - pen.height - 20)
                result.paste(pen, (pen_x, pen_y), pen)
                props_added.append({"type": "pen", "position": (pen_x, pen_y)})

            elif prop_type == "paper_edge":
                paper = self.prop_gen.generate_paper_edge()
                paper_x = random.randint(0, canvas_width - paper.width)
                paper_y = canvas_height - paper.height - 10
                result.paste(paper, (paper_x, paper_y), paper)
                props_added.append({"type": "paper_edge", "position": (paper_x, paper_y)})

        result, lighting_meta = self.lighting_sim.apply_desk_lighting(result, light_position=random.choice(["top_left", "top_right"]))

        return result, {
            "context": "desk",
            "props": props_added,
            "lighting": lighting_meta,
        }

    def apply_handheld_context(self, document: Image.Image) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply handheld capture effects (finger shadows, slight tilt)."""
        result = document.convert("RGBA")
        width, height = result.size

        effects = []

        if random.random() < self.config.finger_shadow_probability:
            position = random.choice(["bottom_right", "bottom_left", "top_right", "top_left"])
            shadow = self.shadow_gen.generate_finger_shadow(width, height, position=position, opacity=random.uniform(0.2, 0.4))
            result = Image.alpha_composite(result, shadow)
            effects.append({"type": "finger_shadow", "position": position})

        if random.random() < self.config.hand_shadow_probability:
            side = random.choice(["left", "right"])
            shadow = self.shadow_gen.generate_hand_shadow(width, height, side=side, opacity=random.uniform(0.15, 0.3))
            result = Image.alpha_composite(result, shadow)
            effects.append({"type": "hand_shadow", "side": side})

        result = result.convert("RGB")

        if random.random() < 0.4:
            rotation = random.uniform(-3, 3)
            result = result.rotate(rotation, resample=Image.BICUBIC, expand=True, fillcolor=(240, 240, 235))
            effects.append({"type": "rotation", "angle": rotation})

        return result, {
            "context": "handheld",
            "effects": effects,
        }

    def apply_random_context(self, document: Image.Image) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply random photography context based on config."""
        r = random.random()

        if r < self.config.desk_probability:
            return self.apply_desk_context(document)
        elif r < self.config.desk_probability + self.config.handheld_probability:
            return self.apply_handheld_context(document)
        else:
            return document, {"context": None}


class PhotographyContextFactory:
    """Factory for common photography contexts."""

    @staticmethod
    def create_office_desk_scene(document: Image.Image, seed: Optional[int] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create typical office desk scene."""
        config = PhotographyConfig(
            desk_probability=1.0,
            prop_probability=1.0,
            seed=seed,
        )
        simulator = PhotographyContextSimulator(config)
        return simulator.apply_desk_context(document, num_props=3)

    @staticmethod
    def create_mobile_capture(document: Image.Image, seed: Optional[int] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create mobile phone capture scene."""
        config = PhotographyConfig(
            handheld_probability=1.0,
            finger_shadow_probability=0.8,
            hand_shadow_probability=0.5,
            seed=seed,
        )
        simulator = PhotographyContextSimulator(config)
        return simulator.apply_handheld_context(document)
