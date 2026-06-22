"""
template_library.py
-------------------
SVG-based template library for generating realistic document components:
- Logos (text-based, geometric, icon-based)
- Watermarks (diagonal, tiled, centered)
- Letterheads (corporate, minimal, traditional)
- Stamps and seals (round, rectangular, ink effects)

Uses CairoSVG for SVG-to-PNG conversion and PIL for compositing.
"""

from __future__ import annotations

import hashlib
import io
import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter

try:
    import cairosvg

    CAIROSVG_AVAILABLE = True
except ImportError:
    CAIROSVG_AVAILABLE = False


# ── Color Palettes for Logos ──────────────────────────────────────────────────

LOGO_PALETTES = [
    {"primary": "#1a365d", "secondary": "#2b6cb0", "accent": "#63b3ed"},  # Corporate blue
    {"primary": "#2d3748", "secondary": "#4a5568", "accent": "#a0aec0"},  # Professional gray
    {"primary": "#742a2a", "secondary": "#c53030", "accent": "#fc8181"},  # Traditional red
    {"primary": "#22543d", "secondary": "#38a169", "accent": "#68d391"},  # Business green
    {"primary": "#553c9a", "secondary": "#805ad5", "accent": "#b794f4"},  # Modern purple
    {"primary": "#744210", "secondary": "#c05621", "accent": "#ed8936"},  # Warm orange
    {"primary": "#285e61", "secondary": "#319795", "accent": "#4fd1c5"},  # Teal
    {"primary": "#1a202c", "secondary": "#2d3748", "accent": "#718096"},  # Dark minimal
]

INDIAN_BUSINESS_PALETTES = [
    {"primary": "#8B4513", "secondary": "#D2691E", "accent": "#FFD700"},  # Traditional
    {"primary": "#800000", "secondary": "#B22222", "accent": "#FF6347"},  # Maroon
    {"primary": "#006400", "secondary": "#228B22", "accent": "#90EE90"},  # Green
    {"primary": "#4B0082", "secondary": "#8B008B", "accent": "#DA70D6"},  # Purple
]


@dataclass
class LogoSpec:
    """Specification for generating a logo."""

    style: str = "text"  # text, geometric, icon, monogram
    company_name: str = "Company"
    initials: str = "CO"
    palette_idx: int = 0
    width: int = 200
    height: int = 80
    font_family: str = "Arial"
    include_tagline: bool = False
    tagline: str = ""


@dataclass
class WatermarkSpec:
    """Specification for generating a watermark."""

    style: str = "diagonal"  # diagonal, tiled, centered, draft
    text: str = "COPY"
    opacity: float = 0.15
    color: str = "#808080"
    font_size: int = 48
    rotation: float = -30.0
    tile_spacing: int = 200


@dataclass
class StampSpec:
    """Specification for generating a stamp/seal."""

    style: str = "round"  # round, rectangular, oval
    text: str = "APPROVED"
    subtext: str = ""
    date: str = ""
    color: str = "#0000AA"
    size: int = 120
    ink_effect: bool = True
    rotation: float = 0.0


@dataclass
class LetterheadSpec:
    """Specification for generating a letterhead."""

    style: str = "corporate"  # corporate, minimal, traditional, modern
    company_name: str = "Company Name"
    address_lines: List[str] = field(default_factory=list)
    phone: str = ""
    email: str = ""
    website: str = ""
    gstin: str = ""
    logo_position: str = "left"  # left, center, right
    palette_idx: int = 0
    width: int = 1240
    height: int = 200


@dataclass
class TemplateLibraryConfig:
    """Configuration for the template library."""

    logo_cache_size: int = 100
    stamp_cache_size: int = 50
    seed: int = 0


class TemplateLibrary:
    """
    Generates SVG-based document components with configurable styles.
    """

    def __init__(self, cfg: Any, seed: int = 0):
        if isinstance(cfg, dict):
            self.cfg = cfg.get("template_library", cfg)
        elif hasattr(cfg, "__dict__"):
            self.cfg = cfg.__dict__
        else:
            self.cfg = {}
        self.rng = random.Random(seed)
        self.logo_cache: Dict[str, Image.Image] = {}
        self.stamp_cache: Dict[str, Image.Image] = {}

    # ── Logo Generation ───────────────────────────────────────────────────────

    def generate_logo(self, spec: LogoSpec) -> Image.Image:
        """Generate a company logo based on specification."""
        cache_key = self._hash_spec(spec)
        if cache_key in self.logo_cache:
            return self.logo_cache[cache_key].copy()

        palette = LOGO_PALETTES[spec.palette_idx % len(LOGO_PALETTES)]

        if spec.style == "text":
            img = self._generate_text_logo(spec, palette)
        elif spec.style == "geometric":
            img = self._generate_geometric_logo(spec, palette)
        elif spec.style == "monogram":
            img = self._generate_monogram_logo(spec, palette)
        elif spec.style == "icon":
            img = self._generate_icon_logo(spec, palette)
        else:
            img = self._generate_text_logo(spec, palette)

        self.logo_cache[cache_key] = img
        return img.copy()

    def _generate_text_logo(self, spec: LogoSpec, palette: Dict[str, str]) -> Image.Image:
        """Generate a text-based logo."""
        svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg width="{spec.width}" height="{spec.height}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="textGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:{palette["primary"]};stop-opacity:1" />
      <stop offset="100%" style="stop-color:{palette["secondary"]};stop-opacity:1" />
    </linearGradient>
  </defs>
  <text x="10" y="{spec.height * 0.65}"
        font-family="{spec.font_family}, sans-serif"
        font-size="{spec.height * 0.5}"
        font-weight="bold"
        fill="url(#textGrad)">{spec.company_name[:20]}</text>
  {"<text x='10' y='" + str(spec.height * 0.9) + "' font-family='Arial' font-size='" + str(spec.height * 0.18) + "' fill='" + palette["accent"] + "'>" + spec.tagline[:30] + "</text>" if spec.include_tagline and spec.tagline else ""}
</svg>'''
        return self._svg_to_image(svg, spec.width, spec.height)

    def _generate_geometric_logo(self, spec: LogoSpec, palette: Dict[str, str]) -> Image.Image:
        """Generate a geometric logo with shapes."""
        shape_type = self.rng.choice(["squares", "circles", "triangles", "hexagon"])

        if shape_type == "squares":
            shapes = self._generate_square_pattern(spec, palette)
        elif shape_type == "circles":
            shapes = self._generate_circle_pattern(spec, palette)
        elif shape_type == "triangles":
            shapes = self._generate_triangle_pattern(spec, palette)
        else:
            shapes = self._generate_hexagon_pattern(spec, palette)

        svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg width="{spec.width}" height="{spec.height}" xmlns="http://www.w3.org/2000/svg">
  {shapes}
  <text x="{spec.height + 10}" y="{spec.height * 0.6}"
        font-family="{spec.font_family}, sans-serif"
        font-size="{spec.height * 0.35}"
        font-weight="bold"
        fill="{palette["primary"]}">{spec.company_name[:15]}</text>
</svg>'''
        return self._svg_to_image(svg, spec.width, spec.height)

    def _generate_square_pattern(self, spec: LogoSpec, palette: Dict[str, str]) -> str:
        """Generate overlapping squares pattern."""
        size = spec.height * 0.4
        cx, cy = spec.height * 0.5, spec.height * 0.5
        return f'''
  <rect x="{cx - size / 2}" y="{cy - size / 2}" width="{size}" height="{size}"
        fill="{palette["primary"]}" transform="rotate(15 {cx} {cy})"/>
  <rect x="{cx - size * 0.35}" y="{cy - size * 0.35}" width="{size * 0.7}" height="{size * 0.7}"
        fill="{palette["secondary"]}" transform="rotate(-15 {cx} {cy})"/>
  <rect x="{cx - size * 0.2}" y="{cy - size * 0.2}" width="{size * 0.4}" height="{size * 0.4}"
        fill="{palette["accent"]}"/>'''

    def _generate_circle_pattern(self, spec: LogoSpec, palette: Dict[str, str]) -> str:
        """Generate concentric circles pattern."""
        cx, cy = spec.height * 0.5, spec.height * 0.5
        r = spec.height * 0.4
        return f'''
  <circle cx="{cx}" cy="{cy}" r="{r}" fill="{palette["primary"]}"/>
  <circle cx="{cx}" cy="{cy}" r="{r * 0.7}" fill="{palette["secondary"]}"/>
  <circle cx="{cx}" cy="{cy}" r="{r * 0.4}" fill="{palette["accent"]}"/>'''

    def _generate_triangle_pattern(self, spec: LogoSpec, palette: Dict[str, str]) -> str:
        """Generate triangle pattern."""
        cx, cy = spec.height * 0.5, spec.height * 0.5
        size = spec.height * 0.4
        return f'''
  <polygon points="{cx},{cy - size} {cx - size},{cy + size * 0.6} {cx + size},{cy + size * 0.6}"
           fill="{palette["primary"]}"/>
  <polygon points="{cx},{cy - size * 0.5} {cx - size * 0.6},{cy + size * 0.3} {cx + size * 0.6},{cy + size * 0.3}"
           fill="{palette["secondary"]}"/>'''

    def _generate_hexagon_pattern(self, spec: LogoSpec, palette: Dict[str, str]) -> str:
        """Generate hexagon pattern."""
        cx, cy = spec.height * 0.5, spec.height * 0.5
        r = spec.height * 0.4
        points = []
        for i in range(6):
            angle = math.pi / 3 * i - math.pi / 2
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            points.append(f"{x},{y}")
        return f'''
  <polygon points="{" ".join(points)}" fill="{palette["primary"]}"/>'''

    def _generate_monogram_logo(self, spec: LogoSpec, palette: Dict[str, str]) -> Image.Image:
        """Generate a monogram-style logo with initials."""
        initials = spec.initials[:2].upper()
        size = spec.height * 0.8
        cx, cy = spec.height * 0.5, spec.height * 0.5

        svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg width="{spec.width}" height="{spec.height}" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" style="stop-color:{palette["primary"]};stop-opacity:1" />
      <stop offset="100%" style="stop-color:{palette["secondary"]};stop-opacity:1" />
    </linearGradient>
  </defs>
  <circle cx="{cx}" cy="{cy}" r="{size / 2}" fill="url(#bgGrad)"/>
  <text x="{cx}" y="{cy + size * 0.15}"
        text-anchor="middle"
        font-family="{spec.font_family}, serif"
        font-size="{size * 0.5}"
        font-weight="bold"
        fill="white">{initials}</text>
  <text x="{spec.height + 10}" y="{spec.height * 0.6}"
        font-family="{spec.font_family}, sans-serif"
        font-size="{spec.height * 0.3}"
        fill="{palette["primary"]}">{spec.company_name[:18]}</text>
</svg>'''
        return self._svg_to_image(svg, spec.width, spec.height)

    def _generate_icon_logo(self, spec: LogoSpec, palette: Dict[str, str]) -> Image.Image:
        """Generate an icon-based logo with simple symbols."""
        icon_type = self.rng.choice(["building", "leaf", "gear", "graph", "shield"])
        icon_svg = self._get_simple_icon(icon_type, palette, spec.height * 0.7)
        cx = spec.height * 0.5

        svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg width="{spec.width}" height="{spec.height}" xmlns="http://www.w3.org/2000/svg">
  <g transform="translate({cx - spec.height * 0.35}, {spec.height * 0.15})">
    {icon_svg}
  </g>
  <text x="{spec.height + 5}" y="{spec.height * 0.55}"
        font-family="{spec.font_family}, sans-serif"
        font-size="{spec.height * 0.32}"
        font-weight="bold"
        fill="{palette["primary"]}">{spec.company_name[:16]}</text>
</svg>'''
        return self._svg_to_image(svg, spec.width, spec.height)

    def _get_simple_icon(self, icon_type: str, palette: Dict[str, str], size: float) -> str:
        """Get simple SVG icon paths."""
        if icon_type == "building":
            return f'''<rect x="0" y="{size * 0.3}" width="{size}" height="{size * 0.7}" fill="{palette["primary"]}"/>
<rect x="{size * 0.1}" y="{size * 0.4}" width="{size * 0.2}" height="{size * 0.15}" fill="white"/>
<rect x="{size * 0.4}" y="{size * 0.4}" width="{size * 0.2}" height="{size * 0.15}" fill="white"/>
<rect x="{size * 0.7}" y="{size * 0.4}" width="{size * 0.2}" height="{size * 0.15}" fill="white"/>'''
        elif icon_type == "leaf":
            return f'''<ellipse cx="{size * 0.5}" cy="{size * 0.4}" rx="{size * 0.4}" ry="{size * 0.35}"
                       fill="{palette["secondary"]}" transform="rotate(-30 {size * 0.5} {size * 0.4})"/>
<line x1="{size * 0.3}" y1="{size * 0.8}" x2="{size * 0.5}" y2="{size * 0.3}"
      stroke="{palette["primary"]}" stroke-width="3"/>'''
        elif icon_type == "gear":
            return f'''<circle cx="{size * 0.5}" cy="{size * 0.5}" r="{size * 0.35}" fill="{palette["primary"]}"/>
<circle cx="{size * 0.5}" cy="{size * 0.5}" r="{size * 0.15}" fill="white"/>'''
        elif icon_type == "graph":
            return f'''<rect x="0" y="{size * 0.6}" width="{size * 0.2}" height="{size * 0.4}" fill="{palette["accent"]}"/>
<rect x="{size * 0.25}" y="{size * 0.3}" width="{size * 0.2}" height="{size * 0.7}" fill="{palette["secondary"]}"/>
<rect x="{size * 0.5}" y="{size * 0.5}" width="{size * 0.2}" height="{size * 0.5}" fill="{palette["accent"]}"/>
<rect x="{size * 0.75}" y="{size * 0.1}" width="{size * 0.2}" height="{size * 0.9}" fill="{palette["primary"]}"/>'''
        else:  # shield
            return f'''<path d="M{size * 0.5},0 L{size},0 L{size},{size * 0.5} Q{size},{size} {size * 0.5},{size}
                       Q0,{size} 0,{size * 0.5} L0,0 Z" fill="{palette["primary"]}"/>
<path d="M{size * 0.5},{size * 0.2} L{size * 0.8},{size * 0.2} L{size * 0.8},{size * 0.5}
        Q{size * 0.8},{size * 0.8} {size * 0.5},{size * 0.8} Q{size * 0.2},{size * 0.8} {size * 0.2},{size * 0.5}
        L{size * 0.2},{size * 0.2} Z" fill="{palette["accent"]}"/>'''

    # ── Watermark Generation ──────────────────────────────────────────────────

    def generate_watermark(self, spec: WatermarkSpec, target_size: Tuple[int, int]) -> Image.Image:
        """Generate a watermark overlay for a document."""
        width, height = target_size
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        if spec.style == "diagonal":
            self._draw_diagonal_watermark(draw, spec, width, height)
        elif spec.style == "tiled":
            self._draw_tiled_watermark(draw, spec, width, height)
        elif spec.style == "centered":
            self._draw_centered_watermark(draw, spec, width, height)
        elif spec.style == "draft":
            self._draw_draft_watermark(draw, spec, width, height)

        return img

    def _draw_diagonal_watermark(self, draw: ImageDraw.Draw, spec: WatermarkSpec, w: int, h: int) -> None:
        """Draw diagonal text watermark."""
        # Create rotated text
        text_img = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        text_draw = ImageDraw.Draw(text_img)

        alpha = int(255 * spec.opacity)
        color = self._hex_to_rgba(spec.color, alpha)

        # Draw text at center
        cx, cy = w, h
        text_draw.text(
            (cx, cy),
            spec.text,
            fill=color,
            anchor="mm",
        )

        # Rotate
        rotated = text_img.rotate(spec.rotation, expand=False, center=(cx, cy))

        # Crop to original size
        left = (rotated.width - w) // 2
        top = (rotated.height - h) // 2
        cropped = rotated.crop((left, top, left + w, top + h))

        # Paste onto draw's image
        draw._image.paste(cropped, (0, 0), cropped)

    def _draw_tiled_watermark(self, draw: ImageDraw.Draw, spec: WatermarkSpec, w: int, h: int) -> None:
        """Draw tiled watermark pattern."""
        alpha = int(255 * spec.opacity)
        color = self._hex_to_rgba(spec.color, alpha)
        spacing = spec.tile_spacing

        for y in range(-spacing, h + spacing, spacing):
            for x in range(-spacing, w + spacing, spacing):
                # Add slight rotation variation
                rot = spec.rotation + self.rng.uniform(-5, 5)
                tile = Image.new("RGBA", (spacing, spacing), (0, 0, 0, 0))
                tile_draw = ImageDraw.Draw(tile)
                tile_draw.text(
                    (spacing // 2, spacing // 2),
                    spec.text,
                    fill=color,
                    anchor="mm",
                )
                rotated = tile.rotate(rot, expand=False)
                draw._image.paste(rotated, (x, y), rotated)

    def _draw_centered_watermark(self, draw: ImageDraw.Draw, spec: WatermarkSpec, w: int, h: int) -> None:
        """Draw centered single watermark."""
        alpha = int(255 * spec.opacity)
        color = self._hex_to_rgba(spec.color, alpha)

        draw.text(
            (w // 2, h // 2),
            spec.text,
            fill=color,
            anchor="mm",
        )

    def _draw_draft_watermark(self, draw: ImageDraw.Draw, spec: WatermarkSpec, w: int, h: int) -> None:
        """Draw DRAFT-style watermark with border."""
        alpha = int(255 * spec.opacity * 1.5)  # Slightly more visible
        color = self._hex_to_rgba("#FF0000", alpha)

        # Draw diagonal text
        self._draw_diagonal_watermark(
            draw,
            WatermarkSpec(
                text="DRAFT",
                opacity=spec.opacity * 1.5,
                color="#FF0000",
                rotation=-45,
            ),
            w,
            h,
        )

    # ── Stamp/Seal Generation ─────────────────────────────────────────────────

    def generate_stamp(self, spec: StampSpec) -> Image.Image:
        """Generate a stamp or seal image."""
        cache_key = self._hash_spec(spec)
        if cache_key in self.stamp_cache:
            return self.stamp_cache[cache_key].copy()

        size = spec.size
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        color = self._hex_to_rgba(spec.color, 200)
        cx, cy = size // 2, size // 2

        if spec.style == "round":
            self._draw_round_stamp(draw, spec, cx, cy, color)
        elif spec.style == "rectangular":
            self._draw_rectangular_stamp(draw, spec, cx, cy, color)
        elif spec.style == "oval":
            self._draw_oval_stamp(draw, spec, cx, cy, color)

        # Apply ink effect
        if spec.ink_effect:
            img = self._apply_ink_effect(img)

        # Rotate
        if spec.rotation != 0:
            img = img.rotate(spec.rotation, expand=False, resample=Image.BICUBIC)

        self.stamp_cache[cache_key] = img
        return img.copy()

    def _draw_round_stamp(self, draw: ImageDraw.Draw, spec: StampSpec, cx: int, cy: int, color: Tuple) -> None:
        """Draw round stamp with circular text."""
        r = spec.size // 2 - 5
        # Outer circles
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=3)
        draw.ellipse([cx - r + 8, cy - r + 8, cx + r - 8, cy + r - 8], outline=color, width=2)

        # Center text
        draw.text((cx, cy - 10), spec.text, fill=color, anchor="mm")
        if spec.subtext:
            draw.text((cx, cy + 10), spec.subtext, fill=color, anchor="mm")
        if spec.date:
            draw.text((cx, cy + 25), spec.date, fill=color, anchor="mm")

    def _draw_rectangular_stamp(self, draw: ImageDraw.Draw, spec: StampSpec, cx: int, cy: int, color: Tuple) -> None:
        """Draw rectangular stamp."""
        w, h = spec.size - 10, spec.size // 2
        x1, y1 = cx - w // 2, cy - h // 2
        x2, y2 = cx + w // 2, cy + h // 2

        draw.rectangle([x1, y1, x2, y2], outline=color, width=3)
        draw.rectangle([x1 + 5, y1 + 5, x2 - 5, y2 - 5], outline=color, width=2)

        draw.text((cx, cy), spec.text, fill=color, anchor="mm")

    def _draw_oval_stamp(self, draw: ImageDraw.Draw, spec: StampSpec, cx: int, cy: int, color: Tuple) -> None:
        """Draw oval stamp."""
        rx, ry = spec.size // 2 - 5, spec.size // 3
        draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=color, width=3)

        draw.text((cx, cy), spec.text, fill=color, anchor="mm")

    def _apply_ink_effect(self, img: Image.Image) -> Image.Image:
        """Apply realistic ink stamp effect (uneven ink distribution)."""
        # Convert to numpy for manipulation
        import numpy as np

        arr = np.array(img)

        # Add noise to alpha channel
        if arr.shape[2] == 4:
            alpha = arr[:, :, 3].astype(float)
            noise = np.random.uniform(0.7, 1.0, alpha.shape)
            alpha = (alpha * noise).clip(0, 255).astype(np.uint8)
            arr[:, :, 3] = alpha

        # Add slight blur for ink spread
        result = Image.fromarray(arr)
        result = result.filter(ImageFilter.GaussianBlur(radius=0.5))

        return result

    # ── Letterhead Generation ─────────────────────────────────────────────────

    def generate_letterhead(self, spec: LetterheadSpec) -> Image.Image:
        """Generate a company letterhead."""
        palette = LOGO_PALETTES[spec.palette_idx % len(LOGO_PALETTES)]

        # Generate logo
        logo_spec = LogoSpec(
            style=self.rng.choice(["text", "geometric", "monogram"]),
            company_name=spec.company_name,
            initials=spec.company_name[:2],
            palette_idx=spec.palette_idx,
            width=180,
            height=60,
        )
        logo = self.generate_logo(logo_spec)

        # Create letterhead image
        img = Image.new("RGB", (spec.width, spec.height), "white")
        draw = ImageDraw.Draw(img)

        if spec.style == "corporate":
            self._draw_corporate_letterhead(img, draw, spec, palette, logo)
        elif spec.style == "minimal":
            self._draw_minimal_letterhead(img, draw, spec, palette, logo)
        elif spec.style == "traditional":
            self._draw_traditional_letterhead(img, draw, spec, palette, logo)
        else:
            self._draw_modern_letterhead(img, draw, spec, palette, logo)

        return img

    def _draw_corporate_letterhead(
        self,
        img: Image.Image,
        draw: ImageDraw.Draw,
        spec: LetterheadSpec,
        palette: Dict[str, str],
        logo: Image.Image,
    ) -> None:
        """Draw corporate-style letterhead with header bar."""
        # Header bar
        bar_height = 8
        draw.rectangle([0, 0, spec.width, bar_height], fill=palette["primary"])

        # Logo
        if spec.logo_position == "left":
            img.paste(logo, (20, bar_height + 15), logo if logo.mode == "RGBA" else None)
            text_x = 220
        elif spec.logo_position == "center":
            img.paste(
                logo,
                ((spec.width - logo.width) // 2, bar_height + 15),
                logo if logo.mode == "RGBA" else None,
            )
            text_x = 20
        else:
            img.paste(
                logo,
                (spec.width - logo.width - 20, bar_height + 15),
                logo if logo.mode == "RGBA" else None,
            )
            text_x = 20

        # Address block
        y = bar_height + 25
        for line in spec.address_lines[:3]:
            draw.text((text_x, y), line, fill="#333333")
            y += 18

        # Contact info on right
        right_x = spec.width - 200
        y = bar_height + 25
        if spec.phone:
            draw.text((right_x, y), f"Tel: {spec.phone}", fill="#555555")
            y += 16
        if spec.email:
            draw.text((right_x, y), spec.email, fill="#555555")
            y += 16
        if spec.gstin:
            draw.text((right_x, y), f"GSTIN: {spec.gstin}", fill="#555555")

        # Bottom line
        draw.line(
            [(20, spec.height - 10), (spec.width - 20, spec.height - 10)],
            fill=palette["accent"],
            width=1,
        )

    def _draw_minimal_letterhead(
        self,
        img: Image.Image,
        draw: ImageDraw.Draw,
        spec: LetterheadSpec,
        palette: Dict[str, str],
        logo: Image.Image,
    ) -> None:
        """Draw minimal-style letterhead."""
        # Just logo and company name
        img.paste(logo, (20, 20), logo if logo.mode == "RGBA" else None)

        # Thin line
        draw.line([(20, 90), (spec.width - 20, 90)], fill="#EEEEEE", width=1)

    def _draw_traditional_letterhead(
        self,
        img: Image.Image,
        draw: ImageDraw.Draw,
        spec: LetterheadSpec,
        palette: Dict[str, str],
        logo: Image.Image,
    ) -> None:
        """Draw traditional-style letterhead with borders."""
        # Border
        draw.rectangle([10, 10, spec.width - 10, spec.height - 10], outline=palette["primary"], width=2)
        draw.rectangle([15, 15, spec.width - 15, spec.height - 15], outline=palette["accent"], width=1)

        # Centered logo and company name
        img.paste(
            logo,
            ((spec.width - logo.width) // 2, 30),
            logo if logo.mode == "RGBA" else None,
        )

        # Address centered below
        y = 100
        for line in spec.address_lines[:2]:
            draw.text((spec.width // 2, y), line, fill="#333333", anchor="mm")
            y += 16

    def _draw_modern_letterhead(
        self,
        img: Image.Image,
        draw: ImageDraw.Draw,
        spec: LetterheadSpec,
        palette: Dict[str, str],
        logo: Image.Image,
    ) -> None:
        """Draw modern-style letterhead with gradient accent."""
        # Gradient bar simulation
        for x in range(spec.width):
            progress = x / spec.width
            r1, g1, b1 = self._hex_to_rgb(palette["primary"])
            r2, g2, b2 = self._hex_to_rgb(palette["secondary"])
            r = int(r1 + (r2 - r1) * progress)
            g = int(g1 + (g2 - g1) * progress)
            b = int(b1 + (b2 - b1) * progress)
            draw.line([(x, 0), (x, 5)], fill=(r, g, b))

        # Logo
        img.paste(logo, (20, 20), logo if logo.mode == "RGBA" else None)

        # Contact on right
        y = 25
        right_x = spec.width - 20
        if spec.website:
            draw.text((right_x, y), spec.website, fill="#333333", anchor="rm")
            y += 18
        if spec.email:
            draw.text((right_x, y), spec.email, fill="#555555", anchor="rm")

    # ── Utility Methods ───────────────────────────────────────────────────────

    def _svg_to_image(self, svg: str, width: int, height: int) -> Image.Image:
        """Convert SVG string to PIL Image."""
        if CAIROSVG_AVAILABLE:
            png_data = cairosvg.svg2png(
                bytestring=svg.encode("utf-8"),
                output_width=width,
                output_height=height,
            )
            return Image.open(io.BytesIO(png_data)).convert("RGBA")
        else:
            # Fallback: create simple placeholder
            img = Image.new("RGBA", (width, height), (240, 240, 240, 255))
            draw = ImageDraw.Draw(img)
            draw.text((10, height // 2), "[Logo]", fill=(100, 100, 100))
            return img

    def _hex_to_rgb(self, hex_color: str) -> Tuple[int, int, int]:
        """Convert hex color to RGB tuple."""
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))

    def _hex_to_rgba(self, hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
        """Convert hex color to RGBA tuple."""
        r, g, b = self._hex_to_rgb(hex_color)
        return (r, g, b, alpha)

    def _hash_spec(self, spec: Any) -> str:
        """Create hash key for caching."""
        import json
        from dataclasses import asdict

        return hashlib.md5(json.dumps(asdict(spec), sort_keys=True).encode()).hexdigest()

    # ── Random Generation Methods ─────────────────────────────────────────────

    def random_logo(self, company_name: str) -> Image.Image:
        """Generate a random logo for a company."""
        spec = LogoSpec(
            style=self.rng.choice(["text", "geometric", "monogram", "icon"]),
            company_name=company_name,
            initials=company_name[:2].upper(),
            palette_idx=self.rng.randint(0, len(LOGO_PALETTES) - 1),
            width=self.rng.choice([180, 200, 220]),
            height=self.rng.choice([60, 70, 80]),
            include_tagline=self.rng.random() < 0.3,
            tagline=self.rng.choice(
                [
                    "Quality First",
                    "Since 1990",
                    "Trusted Partner",
                    "Excellence Always",
                    "",
                ]
            ),
        )
        return self.generate_logo(spec)

    def random_stamp(self, text: str = "APPROVED") -> Image.Image:
        """Generate a random stamp."""
        spec = StampSpec(
            style=self.rng.choice(["round", "rectangular", "oval"]),
            text=text,
            subtext=self.rng.choice(["", "VERIFIED", "CHECKED", "OK"]),
            date=self.rng.choice(["", "07-05-2026", "MAY 2026"]),
            color=self.rng.choice(["#0000AA", "#AA0000", "#00AA00", "#000000"]),
            size=self.rng.randint(80, 140),
            ink_effect=True,
            rotation=self.rng.uniform(-15, 15),
        )
        return self.generate_stamp(spec)

    def random_watermark(self, target_size: Tuple[int, int], text: str = "COPY") -> Image.Image:
        """Generate a random watermark."""
        spec = WatermarkSpec(
            style=self.rng.choice(["diagonal", "tiled", "centered"]),
            text=text,
            opacity=self.rng.uniform(0.08, 0.20),
            color=self.rng.choice(["#808080", "#A0A0A0", "#606060"]),
            rotation=self.rng.uniform(-45, -25),
        )
        return self.generate_watermark(spec, target_size)
