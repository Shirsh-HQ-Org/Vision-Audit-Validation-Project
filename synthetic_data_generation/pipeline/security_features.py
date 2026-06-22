"""
Security Features Module - Document security elements.

Provides:
- Microprinting (tiny text, dots when copied)
- Guilloche patterns (complex line backgrounds)
- Void pantograph ("COPY" appears when photocopied)
- Serial number patterns (embossed, holographic)
- Watermark variations (angle-dependent visibility)
- Perforated edges (check stubs, counterfoils)

Tools: svgwrite, CairoSVG, OpenCV, NumPy
"""

import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


class SecurityFeatureType(Enum):
    """Types of security features."""

    MICROPRINTING = "microprinting"
    GUILLOCHE = "guilloche"
    VOID_PANTOGRAPH = "void_pantograph"
    WATERMARK = "watermark"
    SERIAL_EMBOSS = "serial_emboss"
    PERFORATION = "perforation"
    HOLOGRAPHIC = "holographic"
    UV_INVISIBLE = "uv_invisible"


@dataclass
class SecurityConfig:
    """Configuration for security features."""

    microprinting_probability: float = 0.05
    guilloche_probability: float = 0.08
    void_pantograph_probability: float = 0.03
    watermark_probability: float = 0.15
    perforation_probability: float = 0.06

    microprint_font_size: int = 3
    guilloche_complexity: int = 5
    watermark_opacity: float = 0.08

    seed: Optional[int] = None


class MicroprintGenerator:
    """
    Generates microprinting patterns.

    Microprinting is tiny text that appears as a line or pattern
    at normal viewing distance but becomes readable under magnification.
    When photocopied, it typically becomes dots or a solid line.
    """

    MICROPRINT_TEXTS = [
        "ORIGINAL DOCUMENT",
        "TAX INVOICE",
        "GOVERNMENT OF INDIA",
        "NOT VALID IF ALTERED",
        "AUTHENTIC",
        "SECURE DOCUMENT",
        "VALID ONLY WITH SIGNATURE",
    ]

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or SecurityConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def generate_microprint_line(self, width: int, text: Optional[str] = None, font_size: int = 3) -> Image.Image:
        """Generate a line of microprinting."""
        height = font_size + 2
        img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        if text is None:
            text = random.choice(self.MICROPRINT_TEXTS)

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
        except:
            font = ImageFont.load_default()

        text_repeated = (text + " ") * (width // (len(text) * font_size // 2) + 1)

        draw.text((0, 0), text_repeated, fill=(100, 100, 100, 200), font=font)

        return img

    def generate_microprint_border(self, width: int, height: int, border_width: int = 10, text: Optional[str] = None) -> Image.Image:
        """Generate microprinting as a border around document."""
        img = Image.new("RGBA", (width, height), (255, 255, 255, 0))

        line = self.generate_microprint_line(width, text, self.config.microprint_font_size)

        for y in range(0, border_width, line.height):
            img.paste(line, (0, y), line)
            img.paste(line, (0, height - border_width + y), line)

        side_line = self.generate_microprint_line(height, text, self.config.microprint_font_size)
        side_line = side_line.rotate(90, expand=True)

        for x in range(0, border_width, side_line.width):
            img.paste(side_line, (x, 0), side_line)
            img.paste(side_line, (width - border_width + x, 0), side_line)

        return img


class GuillocheGenerator:
    """
    Generates guilloche patterns.

    Guilloche are intricate, repetitive patterns made of interlacing
    curved lines used as security features in banknotes and documents.
    """

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or SecurityConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

    def generate_spirograph_pattern(
        self,
        width: int,
        height: int,
        r1: float = 100,
        r2: float = 40,
        d: float = 80,
        num_rotations: int = 50,
        color: Tuple[int, int, int, int] = (150, 180, 200, 80),
    ) -> Image.Image:
        """Generate a spirograph-style guilloche pattern."""
        img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        cx, cy = width // 2, height // 2

        points = []
        for t in np.linspace(0, num_rotations * 2 * np.pi, num_rotations * 100):
            x = (r1 - r2) * np.cos(t) + d * np.cos((r1 - r2) * t / r2)
            y = (r1 - r2) * np.sin(t) - d * np.sin((r1 - r2) * t / r2)
            points.append((cx + x, cy + y))

        if len(points) > 1:
            draw.line(points, fill=color, width=1)

        return img

    def generate_wave_pattern(
        self,
        width: int,
        height: int,
        num_waves: int = 10,
        amplitude: float = 20,
        frequency: float = 0.05,
        color: Tuple[int, int, int, int] = (180, 200, 220, 60),
    ) -> Image.Image:
        """Generate interlocking wave patterns."""
        img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        for wave_idx in range(num_waves):
            y_offset = wave_idx * (height / num_waves)
            phase = wave_idx * 0.5

            points = []
            for x in range(width):
                y = y_offset + amplitude * np.sin(frequency * x + phase)
                points.append((x, y))

            if len(points) > 1:
                draw.line(points, fill=color, width=1)

        return img

    def generate_rosette_pattern(self, size: int, num_petals: int = 8, color: Tuple[int, int, int, int] = (200, 180, 150, 50)) -> Image.Image:
        """Generate a rosette (flower-like) guilloche pattern."""
        img = Image.new("RGBA", (size, size), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        cx, cy = size // 2, size // 2
        radius = size // 2 - 10

        for petal in range(num_petals):
            angle_offset = (2 * np.pi * petal) / num_petals

            points = []
            for t in np.linspace(0, 2 * np.pi, 100):
                r = radius * np.cos(num_petals * t / 2)
                x = cx + r * np.cos(t + angle_offset)
                y = cy + r * np.sin(t + angle_offset)
                points.append((x, y))

            if len(points) > 1:
                draw.line(points, fill=color, width=1)

        return img

    def apply_guilloche_background(
        self, document: Image.Image, pattern_type: str = "wave", opacity: float = 0.1
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply guilloche pattern as document background."""
        width, height = document.size

        if pattern_type == "spirograph":
            pattern = self.generate_spirograph_pattern(
                width, height, r1=min(width, height) // 3, r2=min(width, height) // 8, d=min(width, height) // 5
            )
        elif pattern_type == "rosette":
            rosette_size = min(width, height) // 2
            pattern = self.generate_rosette_pattern(rosette_size)

            full_pattern = Image.new("RGBA", (width, height), (255, 255, 255, 0))
            for x in range(0, width, rosette_size):
                for y in range(0, height, rosette_size):
                    full_pattern.paste(pattern, (x, y), pattern)
            pattern = full_pattern
        else:
            pattern = self.generate_wave_pattern(width, height)

        pattern_array = np.array(pattern).astype(float)
        pattern_array[:, :, 3] = pattern_array[:, :, 3] * opacity
        pattern = Image.fromarray(pattern_array.astype(np.uint8))

        result = document.convert("RGBA")
        result = Image.alpha_composite(result, pattern)

        return result.convert("RGB"), {
            "feature": "guilloche",
            "pattern_type": pattern_type,
            "opacity": opacity,
        }


class VoidPantographGenerator:
    """
    Generates void pantograph patterns.

    These are hidden patterns (like "COPY" or "VOID") that become
    visible when the document is photocopied due to the screening
    pattern used.
    """

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or SecurityConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def generate_void_pattern(
        self,
        width: int,
        height: int,
        text: str = "COPY",
        base_color: Tuple[int, int, int] = (240, 240, 240),
        pattern_color: Tuple[int, int, int] = (235, 235, 235),
    ) -> Image.Image:
        """
        Generate void pantograph pattern.

        The pattern uses different line frequencies that look identical
        on screen but photocopy differently, revealing the hidden text.
        """
        img = Image.new("RGB", (width, height), base_color)
        draw = ImageDraw.Draw(img)

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", height // 3)
        except:
            font = ImageFont.load_default()

        text_mask = Image.new("L", (width, height), 0)
        text_draw = ImageDraw.Draw(text_mask)

        for x_off in range(0, width, width // 2):
            for y_off in range(0, height, height // 2):
                bbox = text_draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                text_x = x_off + (width // 2 - text_width) // 2
                text_y = y_off + (height // 2 - text_height) // 2
                text_draw.text((text_x, text_y), text, fill=255, font=font)

        text_mask_array = np.array(text_mask)

        for y in range(0, height, 4):
            for x in range(0, width, 2):
                if text_mask_array[min(y, height - 1), min(x, width - 1)] > 128:
                    draw.point((x, y), fill=pattern_color)

        for y in range(0, height, 2):
            for x in range(0, width, 4):
                if text_mask_array[min(y, height - 1), min(x, width - 1)] <= 128:
                    draw.point((x, y), fill=pattern_color)

        return img

    def apply_void_pantograph(self, document: Image.Image, text: str = "COPY", opacity: float = 0.15) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply void pantograph to document."""
        width, height = document.size

        void_pattern = self.generate_void_pattern(width, height, text)

        void_array = np.array(void_pattern).astype(float)
        doc_array = np.array(document.convert("RGB")).astype(float)

        result_array = doc_array * (1 - opacity) + void_array * opacity
        result_array = np.clip(result_array, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "feature": "void_pantograph",
            "text": text,
            "opacity": opacity,
        }


class WatermarkGenerator:
    """
    Generates document watermarks.

    Features:
    - Diagonal text watermarks
    - Logo watermarks
    - Angle-dependent visibility
    """

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or SecurityConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def generate_text_watermark(
        self, width: int, height: int, text: str, font_size: int = 60, angle: float = -30, opacity: float = 0.08
    ) -> Image.Image:
        """Generate diagonal text watermark."""
        diagonal = int(math.sqrt(width**2 + height**2))

        watermark = Image.new("RGBA", (diagonal, diagonal), (255, 255, 255, 0))
        draw = ImageDraw.Draw(watermark)

        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
        except:
            font = ImageFont.load_default()

        alpha = int(255 * opacity)
        text_color = (128, 128, 128, alpha)

        spacing = font_size * 3

        for y in range(-diagonal, diagonal * 2, spacing):
            for x in range(-diagonal, diagonal * 2, spacing):
                draw.text((x, y), text, fill=text_color, font=font)

        watermark = watermark.rotate(angle, resample=Image.BICUBIC, expand=False)

        left = (diagonal - width) // 2
        top = (diagonal - height) // 2
        watermark = watermark.crop((left, top, left + width, top + height))

        return watermark

    def apply_watermark(self, document: Image.Image, text: str = "COPY", opacity: Optional[float] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply watermark to document."""
        width, height = document.size
        opacity = opacity or self.config.watermark_opacity

        watermark = self.generate_text_watermark(width, height, text, font_size=max(30, min(width, height) // 10), opacity=opacity)

        result = document.convert("RGBA")
        result = Image.alpha_composite(result, watermark)

        return result.convert("RGB"), {
            "feature": "watermark",
            "text": text,
            "opacity": opacity,
        }


class PerforationGenerator:
    """
    Generates perforation patterns.

    Used for check stubs, receipt counterfoils, and similar
    tear-off sections.
    """

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or SecurityConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def generate_perforation_line(self, length: int, hole_diameter: int = 3, hole_spacing: int = 8, orientation: str = "horizontal") -> Image.Image:
        """Generate a line of perforations."""
        if orientation == "horizontal":
            img = Image.new("RGBA", (length, hole_diameter + 4), (255, 255, 255, 0))
        else:
            img = Image.new("RGBA", (hole_diameter + 4, length), (255, 255, 255, 0))

        draw = ImageDraw.Draw(img)

        for pos in range(0, length, hole_spacing):
            if orientation == "horizontal":
                center = (pos + hole_diameter // 2, hole_diameter // 2 + 2)
            else:
                center = (hole_diameter // 2 + 2, pos + hole_diameter // 2)

            bbox = (center[0] - hole_diameter // 2, center[1] - hole_diameter // 2, center[0] + hole_diameter // 2, center[1] + hole_diameter // 2)
            draw.ellipse(bbox, fill=(200, 200, 200, 255), outline=(150, 150, 150, 255))

        return img

    def apply_perforation(self, document: Image.Image, position: int, orientation: str = "horizontal") -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply perforation line to document."""
        width, height = document.size

        if orientation == "horizontal":
            perf = self.generate_perforation_line(width, orientation="horizontal")
            result = document.convert("RGBA")
            result.paste(perf, (0, position), perf)
        else:
            perf = self.generate_perforation_line(height, orientation="vertical")
            result = document.convert("RGBA")
            result.paste(perf, (position, 0), perf)

        return result.convert("RGB"), {
            "feature": "perforation",
            "position": position,
            "orientation": orientation,
        }


class SecurityFeatureApplicator:
    """
    Main class for applying security features to documents.
    """

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or SecurityConfig()

        self.microprint = MicroprintGenerator(config)
        self.guilloche = GuillocheGenerator(config)
        self.void_pantograph = VoidPantographGenerator(config)
        self.watermark = WatermarkGenerator(config)
        self.perforation = PerforationGenerator(config)

    def apply_random_features(self, document: Image.Image, document_type: str = "invoice") -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Apply random security features based on document type."""
        result = document
        features_applied = []

        if random.random() < self.config.watermark_probability:
            texts = ["COPY", "DUPLICATE", "DRAFT", "SAMPLE", "ORIGINAL"]
            result, meta = self.watermark.apply_watermark(result, text=random.choice(texts))
            features_applied.append(meta)

        if random.random() < self.config.guilloche_probability:
            patterns = ["wave", "spirograph", "rosette"]
            result, meta = self.guilloche.apply_guilloche_background(result, pattern_type=random.choice(patterns), opacity=random.uniform(0.03, 0.08))
            features_applied.append(meta)

        if document_type in ["check", "receipt", "voucher"]:
            if random.random() < self.config.perforation_probability:
                height = result.size[1]
                result, meta = self.perforation.apply_perforation(result, position=int(height * 0.7), orientation="horizontal")
                features_applied.append(meta)

        return result, features_applied


class SecurityFeatureFactory:
    """Factory for common security feature applications."""

    @staticmethod
    def create_secure_check(document: Image.Image, seed: Optional[int] = None) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Create check with typical security features."""
        config = SecurityConfig(
            watermark_probability=1.0,
            guilloche_probability=1.0,
            perforation_probability=1.0,
            seed=seed,
        )

        applicator = SecurityFeatureApplicator(config)

        result, features = applicator.guilloche.apply_guilloche_background(document, pattern_type="wave", opacity=0.05)

        result, watermark_meta = applicator.watermark.apply_watermark(result, text="VOID", opacity=0.06)
        features.append(watermark_meta)

        height = result.size[1]
        result, perf_meta = applicator.perforation.apply_perforation(result, position=int(height * 0.75))
        features.append(perf_meta)

        return result, features
