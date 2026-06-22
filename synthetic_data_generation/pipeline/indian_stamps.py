"""
Indian Business Stamps & Seals Module - Realistic Indian document stamps.

Provides:
- Company oval stamps (blue/purple ink, worn edges)
- Round official seals (government, notary)
- Revenue stamps (₹1, ₹5, ₹10 denominations)
- Court fee stamps (affidavits, legal documents)
- Notary embossing (raised circular seal)
- Bank endorsement stamps (PAID, CLEARED)
- Franking impressions (stamp duty)

Tools: svgwrite, CairoSVG, Pillow, NumPy
"""

import hashlib
import io
import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


class StampType(Enum):
    """Types of Indian business stamps."""

    COMPANY_OVAL = "company_oval"
    COMPANY_ROUND = "company_round"
    COMPANY_RECTANGULAR = "company_rectangular"
    GOVERNMENT_ROUND = "government_round"
    NOTARY_SEAL = "notary_seal"
    REVENUE_STAMP = "revenue_stamp"
    COURT_FEE = "court_fee"
    BANK_PAID = "bank_paid"
    BANK_CLEARED = "bank_cleared"
    RECEIVED = "received"
    APPROVED = "approved"
    REJECTED = "rejected"
    COPY = "copy"
    ORIGINAL = "original"
    DUPLICATE = "duplicate"
    CANCELLED = "cancelled"
    FRANKING = "franking"


class InkColor(Enum):
    """Stamp ink colors."""

    BLUE = "blue"
    PURPLE = "purple"
    RED = "red"
    GREEN = "green"
    BLACK = "black"


@dataclass
class StampConfig:
    """Configuration for stamp generation."""

    company_stamp_probability: float = 0.15
    government_stamp_probability: float = 0.05
    revenue_stamp_probability: float = 0.03
    bank_stamp_probability: float = 0.08
    status_stamp_probability: float = 0.10

    wear_probability: float = 0.4
    rotation_range: Tuple[float, float] = (-15, 15)
    partial_impression_probability: float = 0.2

    cache_size: int = 50
    seed: Optional[int] = None


@dataclass
class IndianStampConfig(StampConfig):
    """Extended configuration for Indian stamp generation."""

    oval_stamp_probability: float = 0.15
    round_stamp_probability: float = 0.05
    rectangular_probability: float = 0.12
    revenue_stamp_probability: float = 0.03
    notary_emboss_probability: float = 0.03
    bank_stamp_probability: float = 0.08

    ink_color_distribution: Dict[str, float] = field(default_factory=lambda: {
        "blue": 0.40,
        "red": 0.25,
        "purple": 0.15,
        "black": 0.15,
        "green": 0.05,
    })


@dataclass
class StampStyle:
    """Style parameters for a stamp."""

    ink_color: Tuple[int, int, int, int]
    border_width: int = 2
    font_size: int = 12
    wear_level: float = 0.0
    ink_density: float = 1.0
    partial_mask: Optional[np.ndarray] = None


class InkColorPalette:
    """Ink color definitions with variations."""

    COLORS: Dict[InkColor, List[Tuple[int, int, int, int]]] = {
        InkColor.BLUE: [
            (0, 0, 180, 255),
            (0, 30, 200, 255),
            (20, 50, 180, 255),
            (0, 0, 150, 240),
        ],
        InkColor.PURPLE: [
            (100, 0, 150, 255),
            (120, 20, 170, 255),
            (80, 0, 130, 240),
            (110, 30, 160, 255),
        ],
        InkColor.RED: [
            (180, 0, 0, 255),
            (200, 20, 20, 255),
            (160, 0, 0, 240),
            (190, 30, 30, 255),
        ],
        InkColor.GREEN: [
            (0, 120, 0, 255),
            (20, 140, 20, 255),
            (0, 100, 0, 240),
        ],
        InkColor.BLACK: [
            (20, 20, 20, 255),
            (30, 30, 30, 250),
            (10, 10, 10, 255),
        ],
    }

    @classmethod
    def get_color(cls, ink: InkColor) -> Tuple[int, int, int, int]:
        """Get a random color variation for an ink type."""
        colors = cls.COLORS.get(ink, cls.COLORS[InkColor.BLUE])
        return random.choice(colors)


class IndianStampGenerator:
    """
    Generates realistic Indian business stamps and seals.

    Features:
    - Multiple stamp types (company, government, legal, bank)
    - Realistic ink effects (wear, fade, partial impressions)
    - SVG-based generation for quality
    - Caching for performance
    """

    def __init__(self, config: Optional[Union[StampConfig, "IndianStampConfig"]] = None):
        if isinstance(config, IndianStampConfig):
            config = StampConfig(
                company_stamp_probability=config.oval_stamp_probability,
                government_stamp_probability=config.round_stamp_probability,
                revenue_stamp_probability=config.revenue_stamp_probability,
                bank_stamp_probability=config.bank_stamp_probability,
                status_stamp_probability=config.rectangular_probability,
                wear_probability=config.wear_probability,
                rotation_range=config.rotation_range,
                partial_impression_probability=config.partial_impression_probability,
                cache_size=config.cache_size,
                seed=config.seed,
            )
        self.config = config or StampConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

        self._stamp_cache: Dict[str, Image.Image] = {}
        self._load_fonts()

    def _load_fonts(self):
        """Load fonts for stamp text."""
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        ]

        self.fonts = {}
        for size in [8, 10, 12, 14, 16, 18, 20, 24]:
            for font_path in font_paths:
                try:
                    self.fonts[size] = ImageFont.truetype(font_path, size)
                    break
                except:
                    continue

            if size not in self.fonts:
                self.fonts[size] = ImageFont.load_default()

    def _get_cache_key(self, stamp_type: StampType, text: str, **kwargs) -> str:
        """Generate cache key for stamp."""
        key_data = f"{stamp_type.value}:{text}:{str(kwargs)}"
        return hashlib.md5(key_data.encode()).hexdigest()[:16]

    def _apply_ink_effects(self, stamp_image: Image.Image, style: StampStyle) -> Image.Image:
        """Apply realistic ink effects to stamp."""
        img_array = np.array(stamp_image).astype(float)

        if style.ink_density < 1.0:
            alpha = img_array[:, :, 3]
            alpha = alpha * style.ink_density
            img_array[:, :, 3] = alpha

        if style.wear_level > 0:
            height, width = img_array.shape[:2]

            wear_noise = np.random.random((height, width))
            wear_mask = wear_noise > (1 - style.wear_level * 0.5)

            img_array[:, :, 3] = np.where(wear_mask, img_array[:, :, 3] * 0.3, img_array[:, :, 3])

            edge_wear = np.random.random((height, width)) * style.wear_level * 0.3
            img_array[:, :, 3] = img_array[:, :, 3] * (1 - edge_wear)

        if style.partial_mask is not None:
            img_array[:, :, 3] = img_array[:, :, 3] * style.partial_mask

        img_array = np.clip(img_array, 0, 255).astype(np.uint8)

        return Image.fromarray(img_array)

    def create_company_oval_stamp(
        self,
        company_name: str,
        address_line: str = "",
        registration_no: str = "",
        ink_color: InkColor = InkColor.BLUE,
        size: Tuple[int, int] = (200, 120),
        style: Optional[StampStyle] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create company oval stamp.

        Standard Indian business oval stamp with:
        - Company name on top curve
        - Address/registration at bottom
        - Central decoration or text
        """
        width, height = size
        stamp = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(stamp)

        if style is None:
            style = StampStyle(
                ink_color=InkColorPalette.get_color(ink_color),
                wear_level=random.uniform(0, 0.4) if random.random() < self.config.wear_probability else 0,
            )

        cx, cy = width // 2, height // 2
        rx, ry = width // 2 - 5, height // 2 - 5

        for i in range(style.border_width):
            draw.ellipse([(cx - rx + i, cy - ry + i), (cx + rx - i, cy + ry - i)], outline=style.ink_color, width=1)

        inner_rx, inner_ry = rx - 8, ry - 8
        draw.ellipse([(cx - inner_rx, cy - inner_ry), (cx + inner_rx, cy + inner_ry)], outline=style.ink_color, width=1)

        font = self.fonts.get(12, self.fonts[10])
        small_font = self.fonts.get(9, self.fonts[8])

        name_upper = company_name.upper()[:30]

        angle_start = 200
        angle_end = 340
        angle_range = angle_end - angle_start
        char_angle_step = angle_range / max(1, len(name_upper))

        for i, char in enumerate(name_upper):
            angle = math.radians(angle_start + i * char_angle_step)
            text_r = (rx + inner_rx) / 2
            x = cx + text_r * math.cos(angle)
            y = cy - text_r * math.sin(angle)

            char_img = Image.new("RGBA", (20, 20), (255, 255, 255, 0))
            char_draw = ImageDraw.Draw(char_img)
            char_draw.text((5, 2), char, fill=style.ink_color, font=small_font)

            rotation = -(angle_start + i * char_angle_step - 270)
            char_img = char_img.rotate(rotation, resample=Image.BICUBIC, expand=False)

            stamp.paste(char_img, (int(x) - 10, int(y) - 10), char_img)

        if address_line:
            addr_upper = address_line.upper()[:25]
            angle_start = 160
            angle_end = 20
            angle_range = 360 - angle_start + angle_end
            char_angle_step = angle_range / max(1, len(addr_upper))

            for i, char in enumerate(addr_upper):
                angle = math.radians(angle_start - i * char_angle_step)
                text_r = (rx + inner_rx) / 2
                x = cx + text_r * math.cos(angle)
                y = cy - text_r * math.sin(angle)

                char_img = Image.new("RGBA", (20, 20), (255, 255, 255, 0))
                char_draw = ImageDraw.Draw(char_img)
                char_draw.text((5, 2), char, fill=style.ink_color, font=small_font)

                rotation = angle_start - i * char_angle_step - 90
                char_img = char_img.rotate(rotation, resample=Image.BICUBIC, expand=False)

                stamp.paste(char_img, (int(x) - 10, int(y) - 10), char_img)

        star_points = []
        num_points = 5
        outer_r = 15
        inner_r = 7

        for i in range(num_points * 2):
            angle = math.radians(90 + i * 36)
            r = outer_r if i % 2 == 0 else inner_r
            star_points.append((cx + r * math.cos(angle), cy - r * math.sin(angle)))

        draw.polygon(star_points, outline=style.ink_color)

        stamp = self._apply_ink_effects(stamp, style)

        return stamp, {
            "stamp_type": "company_oval",
            "company_name": company_name,
            "ink_color": ink_color.value,
            "wear_level": style.wear_level,
        }

    def create_round_stamp(
        self,
        outer_text: str,
        inner_text: str = "",
        center_text: str = "",
        ink_color: InkColor = InkColor.BLUE,
        size: int = 150,
        style: Optional[StampStyle] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create round stamp (government/official style).
        """
        stamp = Image.new("RGBA", (size, size), (255, 255, 255, 0))
        draw = ImageDraw.Draw(stamp)

        if style is None:
            style = StampStyle(
                ink_color=InkColorPalette.get_color(ink_color),
                wear_level=random.uniform(0, 0.3) if random.random() < self.config.wear_probability else 0,
            )

        cx, cy = size // 2, size // 2
        radius = size // 2 - 5

        for i in range(3):
            r = radius - i * 3
            draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], outline=style.ink_color, width=2 if i == 0 else 1)

        small_font = self.fonts.get(8, self.fonts[8])
        text_upper = outer_text.upper()

        text_radius = radius - 12
        angle_per_char = 360 / max(1, len(text_upper) + 4)

        for i, char in enumerate(text_upper):
            angle = math.radians(90 + i * angle_per_char)
            x = cx + text_radius * math.cos(angle)
            y = cy - text_radius * math.sin(angle)

            char_img = Image.new("RGBA", (16, 16), (255, 255, 255, 0))
            char_draw = ImageDraw.Draw(char_img)
            char_draw.text((4, 2), char, fill=style.ink_color, font=small_font)

            rotation = -(90 + i * angle_per_char - 90)
            char_img = char_img.rotate(rotation, resample=Image.BICUBIC, expand=False)

            stamp.paste(char_img, (int(x) - 8, int(y) - 8), char_img)

        if center_text:
            center_font = self.fonts.get(14, self.fonts[12])
            bbox = draw.textbbox((0, 0), center_text, font=center_font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            draw.text((cx - text_width // 2, cy - text_height // 2), center_text, fill=style.ink_color, font=center_font)

        stamp = self._apply_ink_effects(stamp, style)

        return stamp, {
            "stamp_type": "round",
            "outer_text": outer_text,
            "center_text": center_text,
            "ink_color": ink_color.value,
        }

    def create_rectangular_stamp(
        self, text_lines: List[str], ink_color: InkColor = InkColor.RED, size: Optional[Tuple[int, int]] = None, style: Optional[StampStyle] = None
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create rectangular stamp (RECEIVED, APPROVED, etc.).
        """
        font = self.fonts.get(14, self.fonts[12])

        if size is None:
            max_width = max(len(line) for line in text_lines) * 10 + 30
            height = len(text_lines) * 20 + 20
            size = (max_width, height)

        width, height = size
        stamp = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(stamp)

        if style is None:
            style = StampStyle(
                ink_color=InkColorPalette.get_color(ink_color),
                wear_level=random.uniform(0, 0.3) if random.random() < self.config.wear_probability else 0,
            )

        draw.rectangle([(2, 2), (width - 3, height - 3)], outline=style.ink_color, width=2)
        draw.rectangle([(5, 5), (width - 6, height - 6)], outline=style.ink_color, width=1)

        y_offset = 10
        for line in text_lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            text_width = bbox[2] - bbox[0]
            x = (width - text_width) // 2
            draw.text((x, y_offset), line, fill=style.ink_color, font=font)
            y_offset += 20

        stamp = self._apply_ink_effects(stamp, style)

        return stamp, {
            "stamp_type": "rectangular",
            "text": text_lines,
            "ink_color": ink_color.value,
        }

    def create_revenue_stamp(
        self, denomination: str = "₹5", serial_number: Optional[str] = None, size: Tuple[int, int] = (80, 100)
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create Indian revenue stamp.

        Simulates pasted revenue stamps with:
        - Denomination display
        - Serial number
        - Official markings
        - Paper texture
        """
        width, height = size
        stamp = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(stamp)

        bg_color = (240, 235, 220, 255)
        draw.rectangle([(0, 0), (width, height)], fill=bg_color)

        border_color = (100, 80, 60, 255)
        draw.rectangle([(2, 2), (width - 3, height - 3)], outline=border_color, width=2)

        pattern_color = (220, 210, 190, 255)
        for i in range(0, width, 5):
            for j in range(0, height, 5):
                if (i + j) % 10 == 0:
                    draw.point((i, j), fill=pattern_color)

        font_large = self.fonts.get(20, self.fonts[16])
        font_small = self.fonts.get(8, self.fonts[8])

        text_color = (80, 60, 40, 255)
        draw.text((10, 10), "INDIA", fill=text_color, font=font_small)
        draw.text((10, 25), "REVENUE", fill=text_color, font=font_small)

        bbox = draw.textbbox((0, 0), denomination, font=font_large)
        denom_width = bbox[2] - bbox[0]
        draw.text(((width - denom_width) // 2, height // 2 - 10), denomination, fill=(150, 50, 50, 255), font=font_large)

        if serial_number is None:
            serial_number = f"RS{random.randint(100000, 999999)}"

        draw.text((5, height - 18), serial_number, fill=text_color, font=font_small)

        noise = np.random.normal(0, 5, (height, width, 4))
        stamp_array = np.array(stamp).astype(float)
        stamp_array = np.clip(stamp_array + noise, 0, 255).astype(np.uint8)
        stamp = Image.fromarray(stamp_array)

        return stamp, {
            "stamp_type": "revenue",
            "denomination": denomination,
            "serial_number": serial_number,
        }

    def create_notary_emboss(self, text: str = "NOTARY PUBLIC", location: str = "MUMBAI", size: int = 120) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create notary embossing effect.

        Simulates raised seal impression with:
        - Embossed circular pattern
        - Shadow effect for 3D appearance
        - Subtle paper deformation
        """
        stamp = Image.new("RGBA", (size, size), (255, 255, 255, 0))
        draw = ImageDraw.Draw(stamp)

        cx, cy = size // 2, size // 2
        radius = size // 2 - 5

        for i in range(3):
            r = radius - i * 4
            shadow_offset = 2
            draw.ellipse(
                [(cx - r + shadow_offset, cy - r + shadow_offset), (cx + r + shadow_offset, cy + r + shadow_offset)],
                outline=(180, 180, 180, 100),
                width=2,
            )

            draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], outline=(220, 220, 220, 180), width=2)

        emboss_color = (200, 200, 200, 150)
        small_font = self.fonts.get(8, self.fonts[8])
        text_upper = text.upper()

        text_radius = radius - 15
        angle_per_char = 180 / max(1, len(text_upper))

        for i, char in enumerate(text_upper):
            angle = math.radians(180 + i * angle_per_char)
            x = cx + text_radius * math.cos(angle)
            y = cy - text_radius * math.sin(angle)

            draw.text((int(x) - 4, int(y) - 4), char, fill=emboss_color, font=small_font)

        center_font = self.fonts.get(10, self.fonts[8])
        bbox = draw.textbbox((0, 0), location, font=center_font)
        text_width = bbox[2] - bbox[0]
        draw.text((cx - text_width // 2, cy - 5), location, fill=emboss_color, font=center_font)

        star_points = []
        for i in range(10):
            angle = math.radians(90 + i * 36)
            r = 12 if i % 2 == 0 else 6
            star_points.append((cx + r * math.cos(angle), cy - 15 - r * math.sin(angle)))
        draw.polygon(star_points, outline=emboss_color)

        return stamp, {
            "stamp_type": "notary_emboss",
            "text": text,
            "location": location,
        }

    def create_bank_stamp(
        self,
        stamp_type: str = "PAID",
        bank_name: str = "STATE BANK OF INDIA",
        branch: str = "MAIN BRANCH",
        date: Optional[str] = None,
        ink_color: InkColor = InkColor.RED,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create bank endorsement stamp.
        """
        lines = [stamp_type]
        if date:
            lines.append(date)
        lines.append(branch)

        stamp, metadata = self.create_rectangular_stamp(lines, ink_color=ink_color, size=(150, 70))

        metadata["stamp_type"] = f"bank_{stamp_type.lower()}"
        metadata["bank_name"] = bank_name
        metadata["branch"] = branch

        return stamp, metadata

    def create_status_stamp(self, status: str, ink_color: Optional[InkColor] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create status stamp (APPROVED, REJECTED, COPY, etc.).
        """
        status_colors = {
            "APPROVED": InkColor.GREEN,
            "REJECTED": InkColor.RED,
            "COPY": InkColor.BLUE,
            "ORIGINAL": InkColor.BLUE,
            "DUPLICATE": InkColor.PURPLE,
            "CANCELLED": InkColor.RED,
            "RECEIVED": InkColor.BLUE,
            "VERIFIED": InkColor.GREEN,
            "PENDING": InkColor.PURPLE,
        }

        if ink_color is None:
            ink_color = status_colors.get(status.upper(), InkColor.BLUE)

        return self.create_rectangular_stamp([status.upper()], ink_color=ink_color, size=(len(status) * 12 + 30, 40))

    def apply_stamp_to_document(
        self,
        document: Image.Image,
        stamp: Image.Image,
        position: Optional[Tuple[int, int]] = None,
        rotation: Optional[float] = None,
        opacity: float = 1.0,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply a stamp to a document image.
        """
        doc_width, doc_height = document.size
        stamp_width, stamp_height = stamp.size

        if rotation is None:
            rotation = random.uniform(*self.config.rotation_range)

        rotated_stamp = stamp.rotate(rotation, resample=Image.BICUBIC, expand=True)

        if position is None:
            margin = 50
            position = (
                random.randint(margin, doc_width - rotated_stamp.width - margin),
                random.randint(margin, doc_height - rotated_stamp.height - margin),
            )

        if opacity < 1.0:
            stamp_array = np.array(rotated_stamp).astype(float)
            stamp_array[:, :, 3] = stamp_array[:, :, 3] * opacity
            rotated_stamp = Image.fromarray(stamp_array.astype(np.uint8))

        result = document.convert("RGBA")
        result.paste(rotated_stamp, position, rotated_stamp)

        return result.convert("RGB"), {
            "position": position,
            "rotation": rotation,
            "opacity": opacity,
        }

    def apply_random_stamps(
        self, document: Image.Image, company_name: str = "ABC ENTERPRISES", max_stamps: int = 3
    ) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """
        Apply random stamps based on config probabilities.
        """
        result = document
        applied_stamps = []

        if random.random() < self.config.company_stamp_probability:
            stamp, meta = self.create_company_oval_stamp(company_name)
            result, pos_meta = self.apply_stamp_to_document(result, stamp)
            meta.update(pos_meta)
            applied_stamps.append(meta)

        if random.random() < self.config.status_stamp_probability:
            status = random.choice(["RECEIVED", "APPROVED", "COPY", "ORIGINAL"])
            stamp, meta = self.create_status_stamp(status)
            result, pos_meta = self.apply_stamp_to_document(result, stamp)
            meta.update(pos_meta)
            applied_stamps.append(meta)

        if random.random() < self.config.bank_stamp_probability:
            stamp, meta = self.create_bank_stamp(
                stamp_type=random.choice(["PAID", "CLEARED", "CREDITED"]), date=f"{random.randint(1, 28)}/{random.randint(1, 12)}/24"
            )
            result, pos_meta = self.apply_stamp_to_document(result, stamp)
            meta.update(pos_meta)
            applied_stamps.append(meta)

        if random.random() < self.config.revenue_stamp_probability:
            stamp, meta = self.create_revenue_stamp(denomination=random.choice(["₹1", "₹5", "₹10", "₹20"]))
            result, pos_meta = self.apply_stamp_to_document(result, stamp)
            meta.update(pos_meta)
            applied_stamps.append(meta)

        return result, applied_stamps

    def plan_stamps(self) -> Dict[str, Any]:
        """Return the stamp planning parameters used by the orchestrator."""
        return {
            "company_stamp_probability": self.config.company_stamp_probability,
            "government_stamp_probability": self.config.government_stamp_probability,
            "status_stamp_probability": self.config.status_stamp_probability,
            "bank_stamp_probability": self.config.bank_stamp_probability,
            "revenue_stamp_probability": self.config.revenue_stamp_probability,
            "wear_probability": self.config.wear_probability,
            "rotation_range": self.config.rotation_range,
            "partial_impression_probability": self.config.partial_impression_probability,
        }

    def apply_stamps(self, document: Image.Image, stamp_plan: Optional[Dict[str, Any]] = None) -> Image.Image:
        """Apply stamps to a document image using the current stamp configuration."""
        image, _ = self.apply_random_stamps(document)
        return image


class IndianStampFactory:
    """Factory for common stamp configurations."""

    @staticmethod
    def create_invoice_stamps(company_name: str, seed: Optional[int] = None) -> Tuple[List[Image.Image], List[Dict[str, Any]]]:
        """Create typical invoice stamp set."""
        generator = IndianStampGenerator(StampConfig(seed=seed))

        stamps = []
        metadata = []

        company_stamp, meta = generator.create_company_oval_stamp(company_name, address_line="MUMBAI", ink_color=InkColor.BLUE)
        stamps.append(company_stamp)
        metadata.append(meta)

        received_stamp, meta = generator.create_rectangular_stamp(["RECEIVED", f"{random.randint(1, 28)}/03/2024"], ink_color=InkColor.BLUE)
        stamps.append(received_stamp)
        metadata.append(meta)

        return stamps, metadata

    @staticmethod
    def create_legal_document_stamps(notary_location: str = "MUMBAI", seed: Optional[int] = None) -> Tuple[List[Image.Image], List[Dict[str, Any]]]:
        """Create typical legal document stamp set."""
        generator = IndianStampGenerator(StampConfig(seed=seed))

        stamps = []
        metadata = []

        notary_stamp, meta = generator.create_notary_emboss(text="NOTARY PUBLIC", location=notary_location)
        stamps.append(notary_stamp)
        metadata.append(meta)

        revenue_stamp, meta = generator.create_revenue_stamp(denomination="₹100")
        stamps.append(revenue_stamp)
        metadata.append(meta)

        verified_stamp, meta = generator.create_rectangular_stamp(["VERIFIED", "ORIGINAL"], ink_color=InkColor.GREEN)
        stamps.append(verified_stamp)
        metadata.append(meta)

        return stamps, metadata
