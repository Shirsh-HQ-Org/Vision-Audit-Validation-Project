"""
Print Technology Simulator Module - Simulates various printing technologies.

Provides realistic simulation of:
- Dot matrix printer artifacts (pin strikes, ribbon wear)
- Thermal receipt fading (edge fade, heat degradation)
- Carbon copy effects (2nd/3rd copy fading, offset)
- Inkjet banding (streaks, color misalignment)
- Laser toner issues (drum scratches, fuser marks, ghosts)
- Photocopy generations (progressive degradation)
- Franking machine impressions (postal meter stamps)

Tools: OpenCV, Pillow, NumPy, Albumentations
"""

import io
import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


class PrinterType(Enum):
    """Types of printers to simulate."""

    DOT_MATRIX = "dot_matrix"
    THERMAL = "thermal"
    INKJET = "inkjet"
    LASER = "laser"
    PHOTOCOPIER = "photocopier"
    TYPEWRITER = "typewriter"
    FRANKING = "franking"


class PrintQuality(Enum):
    """Print quality levels."""

    DRAFT = "draft"
    NORMAL = "normal"
    HIGH = "high"
    WORN = "worn"
    FAILING = "failing"


@dataclass
class PrintTechConfig:
    """Configuration for print technology simulation."""

    dot_matrix_enabled: bool = True
    thermal_enabled: bool = True
    carbon_copy_enabled: bool = True
    inkjet_enabled: bool = True
    laser_enabled: bool = True
    photocopy_enabled: bool = True
    franking_enabled: bool = True

    dot_matrix_probability: float = 0.05
    thermal_probability: float = 0.08
    carbon_copy_probability: float = 0.04
    inkjet_probability: float = 0.06
    laser_probability: float = 0.05
    photocopy_probability: float = 0.08
    franking_probability: float = 0.03

    seed: Optional[int] = None


@dataclass
class DotMatrixParams:
    """Dot matrix printer parameters."""

    pin_density: int = 9  # 9 or 24 pin
    ribbon_wear: float = 0.5  # 0.0 (new) to 1.0 (worn)
    strike_variance: float = 0.3  # Character strike intensity variance
    horizontal_drift: float = 2.0  # Max horizontal misalignment in pixels
    vertical_spacing_variance: float = 0.1  # Line spacing variance
    ink_density: float = 0.7  # Overall ink density
    paper_feed_issues: bool = False  # Simulate paper feed problems


@dataclass
class ThermalParams:
    """Thermal printer parameters."""

    fade_intensity: float = 0.4  # Overall fade amount
    edge_fade: float = 0.6  # Extra fade at edges
    heat_spots: int = 3  # Number of overheated spots
    age_years: float = 2.0  # Simulated age in years
    uv_exposure: float = 0.3  # UV damage level
    gradient_direction: str = "top"  # top, bottom, left, right


@dataclass
class CarbonCopyParams:
    """Carbon copy parameters."""

    copy_number: int = 2  # 1st, 2nd, or 3rd copy
    pressure_variance: float = 0.3  # Writing pressure variance
    offset_pixels: Tuple[int, int] = (2, 1)  # X, Y offset
    color_shift: Tuple[int, int, int] = (0, 0, 30)  # RGB shift (blue tint)
    blur_amount: float = 0.5  # Character blur
    partial_transfer: float = 0.1  # Missing character portions


@dataclass
class InkjetParams:
    """Inkjet printer parameters."""

    banding_probability: float = 0.3  # Horizontal banding
    band_spacing: int = 20  # Pixels between bands
    band_intensity: float = 0.2  # Band visibility
    head_clog_probability: float = 0.2  # Clogged nozzle lines
    color_misalignment: Tuple[int, int] = (1, 0)  # Cyan/Magenta offset
    ink_spread: float = 0.3  # Ink bleeding on paper
    low_ink_simulation: bool = False  # Simulate low ink


@dataclass
class LaserParams:
    """Laser printer parameters."""

    drum_scratches: int = 2  # Number of vertical scratches
    fuser_marks: bool = False  # Horizontal fuser roller marks
    ghost_image_probability: float = 0.1  # Ghost from previous page
    ghost_offset: int = 50  # Ghost image vertical offset
    toner_density: float = 0.9  # Overall toner density
    edge_enhancement: float = 0.2  # Edge sharpening artifacts


@dataclass
class PhotocopyParams:
    """Photocopy parameters."""

    generation: int = 2  # 1st copy, 2nd copy of copy, etc.
    contrast_boost: float = 0.15  # Per-generation contrast increase
    noise_increase: float = 0.1  # Per-generation noise
    edge_darkening: float = 0.2  # Dark edges from lid light leak
    skew_degrees: float = 0.5  # Slight skew per generation
    moire_probability: float = 0.3  # Moiré pattern probability
    speckle_density: float = 0.002  # Random speckles


class PrintTechSimulator:
    """
    Simulates various printing technologies for document realism.

    Each method transforms a clean document image to look like it was
    produced by a specific printing technology with realistic artifacts.
    """

    def __init__(self, config: Optional[PrintTechConfig] = None):
        self.config = config or PrintTechConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

    def apply_random_effect(self, image: Image.Image, exclude_types: Optional[List[PrinterType]] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply a random print technology effect based on config probabilities."""
        exclude_types = exclude_types or []

        effects = []
        if self.config.dot_matrix_enabled and PrinterType.DOT_MATRIX not in exclude_types:
            effects.append((PrinterType.DOT_MATRIX, self.config.dot_matrix_probability))
        if self.config.thermal_enabled and PrinterType.THERMAL not in exclude_types:
            effects.append((PrinterType.THERMAL, self.config.thermal_probability))
        if self.config.carbon_copy_enabled and PrinterType.PHOTOCOPIER not in exclude_types:
            effects.append((PrinterType.PHOTOCOPIER, self.config.carbon_copy_probability))
        if self.config.inkjet_enabled and PrinterType.INKJET not in exclude_types:
            effects.append((PrinterType.INKJET, self.config.inkjet_probability))
        if self.config.laser_enabled and PrinterType.LASER not in exclude_types:
            effects.append((PrinterType.LASER, self.config.laser_probability))
        if self.config.photocopy_enabled and PrinterType.PHOTOCOPIER not in exclude_types:
            effects.append((PrinterType.PHOTOCOPIER, self.config.photocopy_probability))

        total_prob = sum(p for _, p in effects)
        if total_prob == 0 or random.random() > total_prob:
            return image, {"effect": None}

        r = random.random() * total_prob
        cumulative = 0
        selected_type = effects[0][0]
        for effect_type, prob in effects:
            cumulative += prob
            if r <= cumulative:
                selected_type = effect_type
                break

        if selected_type == PrinterType.DOT_MATRIX:
            return self.apply_dot_matrix(image)
        elif selected_type == PrinterType.THERMAL:
            return self.apply_thermal_fade(image)
        elif selected_type == PrinterType.INKJET:
            return self.apply_inkjet_artifacts(image)
        elif selected_type == PrinterType.LASER:
            return self.apply_laser_artifacts(image)
        elif selected_type == PrinterType.PHOTOCOPIER:
            return self.apply_photocopy_effect(image)

        return image, {"effect": None}

    def apply_dot_matrix(self, image: Image.Image, params: Optional[DotMatrixParams] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply dot matrix printer effect.

        Simulates 9-pin or 24-pin impact printer with:
        - Pin strike patterns
        - Ribbon wear (fading)
        - Character alignment issues
        - Paper feed variance
        """
        params = params or DotMatrixParams()
        img_array = np.array(image.convert("RGB"))
        height, width = img_array.shape[:2]

        gray = np.mean(img_array, axis=2)

        if params.pin_density == 9:
            dot_size = 3
            dot_spacing = 2
        else:
            dot_size = 2
            dot_spacing = 1

        result = np.ones_like(img_array) * 255

        for y in range(0, height, dot_size + dot_spacing):
            row_offset = int(random.gauss(0, params.horizontal_drift))

            for x in range(0, width, dot_size + dot_spacing):
                sample_x = min(max(0, x + row_offset), width - 1)
                sample_y = min(y, height - 1)

                if gray[sample_y, sample_x] < 200:
                    strike_intensity = random.gauss(params.ink_density * (1 - params.ribbon_wear * 0.5), params.strike_variance * 0.3)
                    strike_intensity = max(0.1, min(1.0, strike_intensity))

                    for dy in range(dot_size):
                        for dx in range(dot_size):
                            py = min(y + dy, height - 1)
                            px = min(max(0, x + dx + row_offset), width - 1)

                            original = img_array[sample_y, sample_x].astype(float)
                            result[py, px] = (255 - (255 - original) * strike_intensity).astype(np.uint8)

        if params.ribbon_wear > 0.5:
            fade_mask = np.random.random((height, width)) * params.ribbon_wear * 0.3
            for c in range(3):
                result[:, :, c] = np.clip(result[:, :, c] + fade_mask * 50, 0, 255).astype(np.uint8)

        result_image = Image.fromarray(result)

        return result_image, {
            "effect": "dot_matrix",
            "pin_density": params.pin_density,
            "ribbon_wear": params.ribbon_wear,
        }

    def apply_thermal_fade(self, image: Image.Image, params: Optional[ThermalParams] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply thermal receipt paper fading effect.

        Simulates thermal paper degradation:
        - Overall fading from age/heat
        - Edge fading (more exposure)
        - UV damage patterns
        - Heat spots
        """
        params = params or ThermalParams()
        img_array = np.array(image.convert("RGB")).astype(float)
        height, width = img_array.shape[:2]

        base_fade = params.fade_intensity * params.age_years * 0.15

        if params.gradient_direction == "top":
            gradient = np.linspace(1.0, 1.0 - params.edge_fade * 0.5, height)
            gradient = gradient.reshape(-1, 1, 1)
        elif params.gradient_direction == "bottom":
            gradient = np.linspace(1.0 - params.edge_fade * 0.5, 1.0, height)
            gradient = gradient.reshape(-1, 1, 1)
        else:
            gradient = np.ones((height, 1, 1))

        edge_fade_x = np.ones(width)
        edge_margin = int(width * 0.1)
        edge_fade_x[:edge_margin] = np.linspace(0.7, 1.0, edge_margin)
        edge_fade_x[-edge_margin:] = np.linspace(1.0, 0.7, edge_margin)
        edge_fade_x = edge_fade_x.reshape(1, -1, 1)

        fade_factor = gradient * edge_fade_x * (1 - base_fade)

        faded = 255 - (255 - img_array) * fade_factor

        for _ in range(params.heat_spots):
            cx = random.randint(0, width - 1)
            cy = random.randint(0, height - 1)
            radius = random.randint(20, 80)
            intensity = random.uniform(0.3, 0.6)

            y_coords, x_coords = np.ogrid[:height, :width]
            distance = np.sqrt((x_coords - cx) ** 2 + (y_coords - cy) ** 2)
            spot_mask = np.clip(1 - distance / radius, 0, 1) * intensity
            spot_mask = spot_mask.reshape(height, width, 1)

            faded = faded + spot_mask * 80

        if params.uv_exposure > 0:
            uv_yellowing = np.array([0, -5, -15]) * params.uv_exposure
            faded = faded + uv_yellowing

        faded = np.clip(faded, 0, 255).astype(np.uint8)
        result_image = Image.fromarray(faded)

        return result_image, {
            "effect": "thermal_fade",
            "fade_intensity": params.fade_intensity,
            "age_years": params.age_years,
            "heat_spots": params.heat_spots,
        }

    def apply_carbon_copy(self, image: Image.Image, params: Optional[CarbonCopyParams] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply carbon copy effect.

        Simulates carbon paper copies (2nd or 3rd copy):
        - Progressive fading
        - Blue/purple tint
        - Slight offset misalignment
        - Character blur
        - Partial transfer failures
        """
        params = params or CarbonCopyParams()
        img_array = np.array(image.convert("RGB")).astype(float)
        height, width = img_array.shape[:2]

        fade_factor = 1.0 - (params.copy_number - 1) * 0.25
        faded = 255 - (255 - img_array) * fade_factor

        faded[:, :, 0] = np.clip(faded[:, :, 0] + params.color_shift[0], 0, 255)
        faded[:, :, 1] = np.clip(faded[:, :, 1] + params.color_shift[1], 0, 255)
        faded[:, :, 2] = np.clip(faded[:, :, 2] + params.color_shift[2], 0, 255)

        if params.offset_pixels[0] != 0 or params.offset_pixels[1] != 0:
            offset_array = np.ones_like(faded) * 255
            ox, oy = params.offset_pixels

            src_x_start = max(0, -ox)
            src_x_end = min(width, width - ox)
            src_y_start = max(0, -oy)
            src_y_end = min(height, height - oy)

            dst_x_start = max(0, ox)
            dst_x_end = min(width, width + ox)
            dst_y_start = max(0, oy)
            dst_y_end = min(height, height + oy)

            offset_array[dst_y_start:dst_y_end, dst_x_start:dst_x_end] = faded[src_y_start:src_y_end, src_x_start:src_x_end]

            faded = offset_array

        if params.partial_transfer > 0:
            transfer_mask = np.random.random((height, width)) > params.partial_transfer
            transfer_mask = transfer_mask.reshape(height, width, 1)
            faded = np.where(transfer_mask, faded, 255)

        result_image = Image.fromarray(faded.astype(np.uint8))

        if params.blur_amount > 0:
            blur_radius = params.blur_amount * params.copy_number * 0.5
            result_image = result_image.filter(ImageFilter.GaussianBlur(radius=blur_radius))

        return result_image, {
            "effect": "carbon_copy",
            "copy_number": params.copy_number,
            "offset": params.offset_pixels,
        }

    def apply_inkjet_artifacts(self, image: Image.Image, params: Optional[InkjetParams] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply inkjet printer artifacts.

        Simulates inkjet printing issues:
        - Horizontal banding from print head
        - Clogged nozzle lines
        - Color channel misalignment
        - Ink spread/bleeding
        """
        params = params or InkjetParams()
        img_array = np.array(image.convert("RGB")).astype(float)
        height, width = img_array.shape[:2]

        if random.random() < params.banding_probability:
            for y in range(0, height, params.band_spacing):
                if random.random() < 0.7:
                    band_height = random.randint(1, 3)
                    intensity_var = random.uniform(-params.band_intensity, params.band_intensity) * 255

                    y_end = min(y + band_height, height)
                    img_array[y:y_end, :, :] = np.clip(img_array[y:y_end, :, :] + intensity_var, 0, 255)

        if random.random() < params.head_clog_probability:
            num_clogs = random.randint(1, 5)
            for _ in range(num_clogs):
                clog_x = random.randint(0, width - 1)
                clog_width = random.randint(1, 3)
                clog_intensity = random.uniform(0.3, 0.7)

                x_end = min(clog_x + clog_width, width)
                img_array[:, clog_x:x_end, :] = img_array[:, clog_x:x_end, :] * (1 - clog_intensity) + 255 * clog_intensity

        if params.color_misalignment[0] != 0 or params.color_misalignment[1] != 0:
            cyan = img_array[:, :, 0].copy()
            shifted_cyan = np.roll(cyan, params.color_misalignment[0], axis=1)
            shifted_cyan = np.roll(shifted_cyan, params.color_misalignment[1], axis=0)
            img_array[:, :, 0] = shifted_cyan

        if params.ink_spread > 0:
            result_image = Image.fromarray(img_array.astype(np.uint8))
            spread_radius = params.ink_spread * 1.5
            result_image = result_image.filter(ImageFilter.GaussianBlur(radius=spread_radius))

            enhancer = ImageEnhance.Contrast(result_image)
            result_image = enhancer.enhance(1.1)

            img_array = np.array(result_image)

        result_image = Image.fromarray(img_array.astype(np.uint8))

        return result_image, {
            "effect": "inkjet_artifacts",
            "banding": params.banding_probability,
            "head_clog": params.head_clog_probability,
        }

    def apply_laser_artifacts(self, image: Image.Image, params: Optional[LaserParams] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply laser printer artifacts.

        Simulates laser/LED printer issues:
        - Drum scratches (vertical lines)
        - Fuser roller marks (horizontal)
        - Ghost images from previous pages
        - Toner density variations
        """
        params = params or LaserParams()
        img_array = np.array(image.convert("RGB")).astype(float)
        height, width = img_array.shape[:2]

        for _ in range(params.drum_scratches):
            scratch_x = random.randint(0, width - 1)
            scratch_width = random.randint(1, 2)
            scratch_intensity = random.uniform(0.1, 0.3)

            x_end = min(scratch_x + scratch_width, width)

            scratch_pattern = np.sin(np.linspace(0, height * 0.1, height)) * 0.5 + 0.5
            scratch_pattern = scratch_pattern.reshape(-1, 1, 1)

            img_array[:, scratch_x:x_end, :] = np.clip(img_array[:, scratch_x:x_end, :] - scratch_intensity * scratch_pattern * 50, 0, 255)

        if params.fuser_marks:
            fuser_interval = random.randint(80, 120)
            for y in range(fuser_interval, height, fuser_interval):
                mark_height = random.randint(1, 3)
                mark_intensity = random.uniform(0.05, 0.15)

                y_end = min(y + mark_height, height)
                img_array[y:y_end, :, :] = np.clip(img_array[y:y_end, :, :] + mark_intensity * 30, 0, 255)

        if random.random() < params.ghost_image_probability:
            ghost = img_array.copy()
            ghost = np.roll(ghost, params.ghost_offset, axis=0)

            ghost_intensity = 0.08
            img_array = img_array * (1 - ghost_intensity) + ghost * ghost_intensity

        if params.toner_density < 1.0:
            img_array = 255 - (255 - img_array) * params.toner_density

        if params.edge_enhancement > 0:
            result_image = Image.fromarray(img_array.astype(np.uint8))
            result_image = result_image.filter(ImageFilter.EDGE_ENHANCE)
            enhanced = np.array(result_image).astype(float)

            img_array = img_array * (1 - params.edge_enhancement) + enhanced * params.edge_enhancement

        result_image = Image.fromarray(np.clip(img_array, 0, 255).astype(np.uint8))

        return result_image, {
            "effect": "laser_artifacts",
            "drum_scratches": params.drum_scratches,
            "fuser_marks": params.fuser_marks,
            "ghost_image": params.ghost_image_probability,
        }

    def apply_photocopy_effect(self, image: Image.Image, params: Optional[PhotocopyParams] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply photocopy generation effect.

        Simulates progressive photocopy degradation:
        - Contrast increase
        - Noise accumulation
        - Edge darkening
        - Slight skew
        - Moiré patterns
        - Random speckles
        """
        params = params or PhotocopyParams()
        result_image = image.convert("RGB")

        for gen in range(params.generation):
            img_array = np.array(result_image).astype(float)
            height, width = img_array.shape[:2]

            contrast_factor = 1.0 + params.contrast_boost
            img_array = (img_array - 128) * contrast_factor + 128

            noise = np.random.normal(0, params.noise_increase * 15 * (gen + 1), img_array.shape)
            img_array = img_array + noise

            edge_margin = int(min(width, height) * 0.05)
            edge_mask = np.ones((height, width))

            for i in range(edge_margin):
                fade = (i / edge_margin) ** 2
                edge_mask[i, :] *= fade
                edge_mask[height - 1 - i, :] *= fade
                edge_mask[:, i] *= fade
                edge_mask[:, width - 1 - i] *= fade

            edge_darkening = (1 - edge_mask) * params.edge_darkening * 50
            for c in range(3):
                img_array[:, :, c] = img_array[:, :, c] - edge_darkening

            if random.random() < params.moire_probability:
                x_coords = np.arange(width).reshape(1, -1)
                y_coords = np.arange(height).reshape(-1, 1)

                freq = random.uniform(0.05, 0.15)
                angle = random.uniform(0, 2 * math.pi)

                moire = np.sin(freq * (x_coords * np.cos(angle) + y_coords * np.sin(angle)))
                moire = moire * 10

                for c in range(3):
                    img_array[:, :, c] = img_array[:, :, c] + moire

            if params.speckle_density > 0:
                num_speckles = int(width * height * params.speckle_density)
                for _ in range(num_speckles):
                    sx = random.randint(0, width - 1)
                    sy = random.randint(0, height - 1)
                    speckle_val = random.choice([0, 255])
                    img_array[sy, sx, :] = speckle_val

            img_array = np.clip(img_array, 0, 255).astype(np.uint8)
            result_image = Image.fromarray(img_array)

        return result_image, {
            "effect": "photocopy",
            "generation": params.generation,
            "contrast_boost": params.contrast_boost,
        }

    def apply_franking_mark(
        self,
        image: Image.Image,
        position: Optional[Tuple[int, int]] = None,
        date_text: str = "15 MAR 2024",
        amount_text: str = "Rs. 5.00",
        office_code: str = "MUM-001",
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply franking machine impression.

        Simulates postal meter/franking machine marks:
        - Red ink impression
        - Date and amount
        - Office code
        - Slightly imperfect printing
        """
        result = image.convert("RGBA")
        width, height = result.size

        frank_width = 180
        frank_height = 80

        if position is None:
            position = (width - frank_width - random.randint(20, 80), random.randint(20, 80))

        frank_overlay = Image.new("RGBA", (frank_width, frank_height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(frank_overlay)

        border_color = (200, 0, 0, 200)
        draw.rectangle([(2, 2), (frank_width - 3, frank_height - 3)], outline=border_color, width=2)

        try:
            font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14)
            font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)
        except:
            font_large = ImageFont.load_default()
            font_small = font_large

        text_color = (180, 0, 0, 220)

        draw.text((10, 8), "INDIA POST", fill=text_color, font=font_small)
        draw.text((10, 25), date_text, fill=text_color, font=font_large)
        draw.text((10, 45), amount_text, fill=text_color, font=font_large)
        draw.text((10, 62), office_code, fill=text_color, font=font_small)

        for _ in range(5):
            line_x = random.randint(frank_width - 60, frank_width - 10)
            draw.line([(line_x, 10), (line_x, frank_height - 10)], fill=(180, 0, 0, 150), width=1)

        rotation = random.uniform(-3, 3)
        frank_overlay = frank_overlay.rotate(rotation, resample=Image.BICUBIC, expand=False, center=(frank_width // 2, frank_height // 2))

        if random.random() < 0.4:
            frank_array = np.array(frank_overlay).astype(float)
            fade = random.uniform(0.7, 0.9)
            frank_array[:, :, 3] = frank_array[:, :, 3] * fade
            frank_overlay = Image.fromarray(frank_array.astype(np.uint8))

        result.paste(frank_overlay, position, frank_overlay)

        final = result.convert("RGB")

        return final, {
            "effect": "franking_mark",
            "position": position,
            "date": date_text,
            "amount": amount_text,
        }

    def apply_typewriter_effect(
        self, image: Image.Image, strike_variance: float = 0.4, ribbon_wear: float = 0.3, key_misalignment: float = 2.0
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply typewriter printing effect.

        Simulates manual typewriter output:
        - Variable key strike pressure
        - Ribbon wear patterns
        - Character misalignment
        - Monospace spacing artifacts
        """
        img_array = np.array(image.convert("RGB")).astype(float)
        height, width = img_array.shape[:2]

        char_width = 10
        char_height = 15

        for y in range(0, height, char_height):
            for x in range(0, width, char_width):
                x_offset = int(random.gauss(0, key_misalignment * 0.5))
                y_offset = int(random.gauss(0, key_misalignment * 0.3))

                strike_intensity = random.gauss(1.0, strike_variance * 0.3)
                strike_intensity = max(0.3, min(1.2, strike_intensity))

                wear_factor = 1.0 - ribbon_wear * random.random() * 0.3

                x_end = min(x + char_width, width)
                y_end = min(y + char_height, height)

                region = img_array[y:y_end, x:x_end, :]
                modified = 255 - (255 - region) * strike_intensity * wear_factor

                img_array[y:y_end, x:x_end, :] = np.clip(modified, 0, 255)

        noise = np.random.normal(0, 3, img_array.shape)
        img_array = np.clip(img_array + noise, 0, 255)

        result_image = Image.fromarray(img_array.astype(np.uint8))

        return result_image, {
            "effect": "typewriter",
            "strike_variance": strike_variance,
            "ribbon_wear": ribbon_wear,
        }


class PrintTechGenerator:
    """Factory for generating print technology effects."""

    @staticmethod
    def create_vintage_document(image: Image.Image, era: str = "1990s", seed: Optional[int] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create a vintage document with era-appropriate printing."""
        simulator = PrintTechSimulator(PrintTechConfig(seed=seed))

        if era == "1990s":
            return simulator.apply_dot_matrix(
                image,
                DotMatrixParams(
                    pin_density=9,
                    ribbon_wear=0.6,
                    strike_variance=0.4,
                ),
            )
        elif era == "2000s":
            return simulator.apply_inkjet_artifacts(
                image,
                InkjetParams(
                    banding_probability=0.4,
                    head_clog_probability=0.2,
                ),
            )
        else:
            return simulator.apply_laser_artifacts(
                image,
                LaserParams(
                    drum_scratches=1,
                    toner_density=0.95,
                ),
            )

    @staticmethod
    def create_receipt(image: Image.Image, age_months: int = 6, seed: Optional[int] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create a thermal receipt with appropriate aging."""
        simulator = PrintTechSimulator(PrintTechConfig(seed=seed))

        return simulator.apply_thermal_fade(
            image,
            ThermalParams(
                fade_intensity=min(0.8, age_months * 0.05),
                age_years=age_months / 12,
                heat_spots=random.randint(1, 4),
                uv_exposure=min(0.5, age_months * 0.03),
            ),
        )

    @staticmethod
    def create_office_copy(image: Image.Image, copy_generation: int = 2, seed: Optional[int] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create an office photocopy with generation artifacts."""
        simulator = PrintTechSimulator(PrintTechConfig(seed=seed))

        return simulator.apply_photocopy_effect(
            image,
            PhotocopyParams(
                generation=copy_generation,
                contrast_boost=0.12,
                noise_increase=0.08,
                edge_darkening=0.15,
            ),
        )
