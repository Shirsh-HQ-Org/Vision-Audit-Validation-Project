"""
font_manager.py
---------------
Font management for regional Indian scripts and handwriting simulation.

Handles:
- Regional fonts (Mangal/Hindi, Latha/Tamil, Nirmala UI, etc.)
- Handwriting fonts with variant glyphs
- Font fallback chains for mixed-script text
- Browser rendering simulation differences
"""

from __future__ import annotations

import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

try:
    from fontTools.ttLib import TTFont

    FONTTOOLS_AVAILABLE = True
except ImportError:
    FONTTOOLS_AVAILABLE = False


# ── Regional Font Configuration ───────────────────────────────────────────────

REGIONAL_FONTS = {
    # Hindi / Devanagari
    "hindi": {
        "primary": ["Mangal", "Noto Sans Devanagari", "Lohit Devanagari"],
        "display": ["Poppins Devanagari", "Tiro Devanagari Hindi"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Tamil
    "tamil": {
        "primary": ["Latha", "Noto Sans Tamil", "Lohit Tamil"],
        "display": ["Tiro Tamil", "Meera"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Telugu
    "telugu": {
        "primary": ["Noto Sans Telugu", "Lohit Telugu", "Gautami"],
        "display": ["Tiro Telugu"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Kannada
    "kannada": {
        "primary": ["Noto Sans Kannada", "Lohit Kannada", "Tunga"],
        "display": ["Tiro Kannada"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Marathi (uses Devanagari)
    "marathi": {
        "primary": ["Shree Devanagari 714", "Mangal", "Noto Sans Devanagari"],
        "display": ["Modak"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Gujarati
    "gujarati": {
        "primary": ["Noto Sans Gujarati", "Lohit Gujarati", "Shruti"],
        "display": ["Tiro Gujarati"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Punjabi / Gurmukhi
    "punjabi": {
        "primary": ["Noto Sans Gurmukhi", "Lohit Punjabi", "Raavi"],
        "display": [],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Bengali
    "bengali": {
        "primary": ["Noto Sans Bengali", "Lohit Bengali", "Vrinda"],
        "display": ["Tiro Bangla"],
        "fallback": ["Arial Unicode MS", "FreeSans"],
    },
    # Urdu (RTL)
    "urdu": {
        "primary": ["Noto Nastaliq Urdu", "Jameel Noori Nastaleeq", "Nafees"],
        "display": [],
        "fallback": ["Arial Unicode MS", "Scheherazade"],
        "rtl": True,
    },
    # English (default)
    "english": {
        "primary": ["Arial", "Helvetica", "Liberation Sans"],
        "display": ["Times New Roman", "Georgia"],
        "fallback": ["DejaVu Sans", "FreeSans"],
    },
}

# Common system font paths
SYSTEM_FONT_PATHS = [
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    "~/.fonts",
    "~/.local/share/fonts",
    "/System/Library/Fonts",  # macOS
    "/Library/Fonts",  # macOS
    "C:/Windows/Fonts",  # Windows
]

# Handwriting font characteristics
HANDWRITING_STYLES = {
    "casual": {
        "slant": (-10, 10),
        "baseline_wobble": 2,
        "size_variation": 0.15,
        "spacing_variation": 0.2,
        "pressure_variation": True,
    },
    "neat": {
        "slant": (-5, 5),
        "baseline_wobble": 1,
        "size_variation": 0.08,
        "spacing_variation": 0.1,
        "pressure_variation": False,
    },
    "rushed": {
        "slant": (5, 20),
        "baseline_wobble": 4,
        "size_variation": 0.25,
        "spacing_variation": 0.35,
        "pressure_variation": True,
    },
    "formal": {
        "slant": (0, 5),
        "baseline_wobble": 0.5,
        "size_variation": 0.05,
        "spacing_variation": 0.08,
        "pressure_variation": False,
    },
}


@dataclass
class FontSpec:
    """Specification for font rendering."""

    family: str = "Arial"
    size: int = 12
    weight: str = "normal"  # normal, bold
    style: str = "normal"  # normal, italic
    color: str = "#000000"
    locale: str = "english"


@dataclass
class HandwritingSpec:
    """Specification for handwriting simulation."""

    style: str = "casual"  # casual, neat, rushed, formal
    ink_color: str = "#000066"  # blue-black ink
    pen_type: str = "ballpoint"  # ballpoint, gel, fountain, pencil
    size: int = 14
    text: str = ""


@dataclass
class FontInfo:
    """Information about a loaded font."""

    name: str
    path: str
    supports_scripts: List[str] = field(default_factory=list)
    is_handwriting: bool = False
    weight: str = "normal"
    style: str = "normal"


@dataclass
class FontManagerConfig:
    """Configuration for font management."""

    regional_fonts_enabled: bool = True
    handwriting_enabled: bool = True
    custom_font_dir: str = ""
    seed: int = 0


class FontManager:
    """
    Manages fonts for document generation with regional script support.
    """

    def __init__(self, cfg: Any, seed: int = 0):
        if isinstance(cfg, dict):
            self.cfg = cfg.get("fonts", cfg)
        elif hasattr(cfg, "__dict__"):
            self.cfg = cfg.__dict__
        else:
            self.cfg = {}
        self.rng = random.Random(seed)
        self.font_cache: Dict[str, ImageFont.FreeTypeFont] = {}
        self.available_fonts: Dict[str, FontInfo] = {}
        self.custom_font_dir = Path(self.cfg.get("custom_font_dir", ""))

        self._scan_fonts()

    def _scan_fonts(self) -> None:
        """Scan system for available fonts."""
        search_paths = [Path(p).expanduser() for p in SYSTEM_FONT_PATHS if Path(p).expanduser().exists()]

        if self.custom_font_dir.exists():
            search_paths.append(self.custom_font_dir)

        for font_dir in search_paths:
            if not font_dir.exists():
                continue
            for font_path in font_dir.rglob("*.ttf"):
                self._register_font(font_path)
            for font_path in font_dir.rglob("*.otf"):
                self._register_font(font_path)

    def _register_font(self, path: Path) -> None:
        """Register a font file."""
        try:
            font_name = path.stem
            # Detect script support if fontTools available
            scripts = []
            if FONTTOOLS_AVAILABLE:
                try:
                    ttf = TTFont(str(path))
                    scripts = self._detect_scripts(ttf)
                    ttf.close()
                except Exception:
                    pass

            self.available_fonts[font_name.lower()] = FontInfo(
                name=font_name,
                path=str(path),
                supports_scripts=scripts,
                is_handwriting="handwrit" in font_name.lower() or "script" in font_name.lower(),
                weight="bold" if "bold" in font_name.lower() else "normal",
                style="italic" if "italic" in font_name.lower() else "normal",
            )
        except Exception:
            pass

    def _detect_scripts(self, ttf: "TTFont") -> List[str]:
        """Detect which scripts a font supports."""
        scripts = []
        try:
            cmap = ttf.getBestCmap()
            if not cmap:
                return scripts

            # Check for Devanagari (Hindi, Marathi)
            if any(0x0900 <= cp <= 0x097F for cp in cmap.keys()):
                scripts.extend(["hindi", "marathi"])

            # Tamil
            if any(0x0B80 <= cp <= 0x0BFF for cp in cmap.keys()):
                scripts.append("tamil")

            # Telugu
            if any(0x0C00 <= cp <= 0x0C7F for cp in cmap.keys()):
                scripts.append("telugu")

            # Kannada
            if any(0x0C80 <= cp <= 0x0CFF for cp in cmap.keys()):
                scripts.append("kannada")

            # Gujarati
            if any(0x0A80 <= cp <= 0x0AFF for cp in cmap.keys()):
                scripts.append("gujarati")

            # Gurmukhi (Punjabi)
            if any(0x0A00 <= cp <= 0x0A7F for cp in cmap.keys()):
                scripts.append("punjabi")

            # Bengali
            if any(0x0980 <= cp <= 0x09FF for cp in cmap.keys()):
                scripts.append("bengali")

            # Arabic/Urdu
            if any(0x0600 <= cp <= 0x06FF for cp in cmap.keys()):
                scripts.append("urdu")

            # Latin
            if any(0x0041 <= cp <= 0x007A for cp in cmap.keys()):
                scripts.append("english")

        except Exception:
            pass

        return scripts

    # ── Font Loading ──────────────────────────────────────────────────────────

    def get_font(
        self,
        family: str,
        size: int,
        weight: str = "normal",
        style: str = "normal",
    ) -> ImageFont.FreeTypeFont:
        """Get a font by family name with caching."""
        cache_key = f"{family}_{size}_{weight}_{style}"
        if cache_key in self.font_cache:
            return self.font_cache[cache_key]

        font_path = self._find_font(family, weight, style)
        if font_path:
            try:
                font = ImageFont.truetype(font_path, size)
                self.font_cache[cache_key] = font
                return font
            except Exception:
                pass

        # Fallback to default
        try:
            font = ImageFont.truetype("arial.ttf", size)
        except Exception:
            font = ImageFont.load_default()

        self.font_cache[cache_key] = font
        return font

    def _find_font(self, family: str, weight: str = "normal", style: str = "normal") -> Optional[str]:
        """Find font file path by family name."""
        family_lower = family.lower()

        # Direct match
        if family_lower in self.available_fonts:
            return self.available_fonts[family_lower].path

        # Search with weight/style
        for name, info in self.available_fonts.items():
            if family_lower in name:
                if weight == "bold" and info.weight == "bold":
                    return info.path
                if style == "italic" and info.style == "italic":
                    return info.path
                if weight == "normal" and style == "normal":
                    return info.path

        # Fallback search
        for name, info in self.available_fonts.items():
            if family_lower in name:
                return info.path

        return None

    def get_font_for_locale(self, locale: str, size: int, purpose: str = "primary") -> ImageFont.FreeTypeFont:
        """Get appropriate font for a locale."""
        locale_key = locale.replace("_mixed", "").lower()
        font_config = REGIONAL_FONTS.get(locale_key, REGIONAL_FONTS["english"])

        font_list = font_config.get(purpose, font_config["primary"])
        font_list = font_list + font_config.get("fallback", [])

        for font_name in font_list:
            font = self.get_font(font_name, size)
            if font:
                return font

        return ImageFont.load_default()

    # ── Handwriting Simulation ────────────────────────────────────────────────

    def render_handwriting(
        self,
        text: str,
        spec: HandwritingSpec,
        max_width: int = 400,
    ) -> Image.Image:
        """
        Render text as handwriting with natural variations.

        Creates realistic handwritten appearance by:
        - Varying character sizes and spacing
        - Adding baseline wobble
        - Simulating pen pressure variations
        - Applying ink effects
        """
        style = HANDWRITING_STYLES.get(spec.style, HANDWRITING_STYLES["casual"])

        # Get handwriting font or fallback
        hw_font = self._get_handwriting_font(spec.size)

        # Calculate dimensions
        char_width = spec.size * 0.6
        char_height = spec.size * 1.4
        padding = 20

        # Estimate dimensions
        lines = self._wrap_text(text, max_width, char_width)
        width = min(max_width + padding * 2, int(max(len(line) for line in lines) * char_width) + padding * 2)
        height = int(len(lines) * char_height * 1.3) + padding * 2

        # Create image
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        ink_color = self._get_ink_color(spec.pen_type, spec.ink_color)

        y = padding
        for line in lines:
            x = padding
            baseline = y + char_height

            for char in line:
                if char == " ":
                    x += char_width * self.rng.uniform(0.8, 1.2)
                    continue

                # Apply variations
                size_mult = 1 + self.rng.uniform(-style["size_variation"], style["size_variation"])
                actual_size = int(spec.size * size_mult)

                # Baseline wobble
                wobble = self.rng.uniform(-style["baseline_wobble"], style["baseline_wobble"])

                # Character slant (rotation)
                slant = self.rng.uniform(*style["slant"])

                # Get font for this character
                char_font = self.get_font(hw_font.path if hasattr(hw_font, "path") else "Arial", actual_size)

                # Draw character
                char_y = baseline + wobble - actual_size

                # Create character image for rotation
                char_img = Image.new("RGBA", (actual_size * 2, actual_size * 2), (0, 0, 0, 0))
                char_draw = ImageDraw.Draw(char_img)

                # Apply pressure variation (opacity)
                if style["pressure_variation"]:
                    alpha = int(255 * self.rng.uniform(0.7, 1.0))
                    color_with_alpha = ink_color[:3] + (alpha,)
                else:
                    color_with_alpha = ink_color

                char_draw.text(
                    (actual_size // 2, actual_size // 2),
                    char,
                    font=char_font,
                    fill=color_with_alpha,
                )

                # Rotate for slant
                if abs(slant) > 1:
                    char_img = char_img.rotate(
                        -slant,
                        expand=False,
                        resample=Image.BICUBIC,
                        center=(actual_size // 2, actual_size // 2),
                    )

                # Paste onto main image
                paste_x = int(x - actual_size // 4)
                paste_y = int(char_y - actual_size // 4)
                if paste_x >= 0 and paste_y >= 0:
                    img.paste(char_img, (paste_x, paste_y), char_img)

                # Advance x with spacing variation
                spacing_mult = 1 + self.rng.uniform(-style["spacing_variation"], style["spacing_variation"])
                x += char_width * spacing_mult

            y += char_height * 1.3

        # Apply ink effect
        img = self._apply_pen_effect(img, spec.pen_type)

        return img

    def _get_handwriting_font(self, size: int) -> ImageFont.FreeTypeFont:
        """Get a handwriting-style font."""
        # Look for handwriting fonts
        for name, info in self.available_fonts.items():
            if info.is_handwriting:
                return self.get_font(info.name, size)

        # Fallback to common handwriting-like fonts
        handwriting_fonts = [
            "Comic Sans MS",
            "Bradley Hand",
            "Brush Script MT",
            "Lucida Handwriting",
            "Segoe Script",
            "Arial",  # Ultimate fallback
        ]

        for font_name in handwriting_fonts:
            font = self.get_font(font_name, size)
            if font:
                return font

        return ImageFont.load_default()

    def _wrap_text(self, text: str, max_width: int, char_width: float) -> List[str]:
        """Wrap text to fit within max_width."""
        words = text.split()
        lines = []
        current_line = []
        current_width = 0
        chars_per_line = max_width / char_width

        for word in words:
            word_width = len(word) * char_width
            if current_width + word_width <= max_width or not current_line:
                current_line.append(word)
                current_width += word_width + char_width
            else:
                lines.append(" ".join(current_line))
                current_line = [word]
                current_width = word_width

        if current_line:
            lines.append(" ".join(current_line))

        return lines if lines else [text]

    def _get_ink_color(self, pen_type: str, base_color: str) -> Tuple[int, int, int, int]:
        """Get ink color based on pen type."""
        r, g, b = self._hex_to_rgb(base_color)

        if pen_type == "pencil":
            # Graphite gray
            return (80, 80, 80, 200)
        elif pen_type == "fountain":
            # Slightly varied ink
            return (r, g, min(255, b + 20), 240)
        elif pen_type == "gel":
            # Vibrant
            return (r, g, b, 255)
        else:  # ballpoint
            # Standard
            return (r, g, b, 230)

    def _apply_pen_effect(self, img: Image.Image, pen_type: str) -> Image.Image:
        """Apply pen-specific visual effects."""
        import numpy as np
        from PIL import ImageFilter

        arr = np.array(img)

        if pen_type == "pencil":
            # Add slight smudge/grain
            noise = np.random.normal(0, 5, arr.shape[:2]).astype(np.int16)
            for c in range(3):
                arr[:, :, c] = np.clip(arr[:, :, c].astype(np.int16) + noise, 0, 255).astype(np.uint8)

        elif pen_type == "fountain":
            # Slight ink pooling at start/end of strokes
            alpha = arr[:, :, 3].astype(float)
            alpha = np.where(alpha > 50, alpha * 1.1, alpha * 0.9)
            arr[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)

        elif pen_type == "gel":
            # Smooth, consistent lines
            result = Image.fromarray(arr)
            result = result.filter(ImageFilter.SMOOTH)
            return result

        return Image.fromarray(arr)

    def _hex_to_rgb(self, hex_color: str) -> Tuple[int, int, int]:
        """Convert hex color to RGB."""
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))

    # ── Text Rendering with Regional Support ──────────────────────────────────

    def render_text(
        self,
        draw: ImageDraw.Draw,
        text: str,
        position: Tuple[int, int],
        spec: FontSpec,
    ) -> None:
        """Render text with appropriate font for locale."""
        font = self.get_font_for_locale(
            spec.locale,
            spec.size,
            "display" if spec.weight == "bold" else "primary",
        )

        color = self._hex_to_rgb(spec.color)
        draw.text(position, text, font=font, fill=color)

    def render_mixed_script(
        self,
        draw: ImageDraw.Draw,
        segments: List[Tuple[str, str]],  # (text, locale) pairs
        position: Tuple[int, int],
        base_size: int,
        color: str = "#000000",
    ) -> None:
        """
        Render text with multiple scripts (code-mixed text).

        Example: [("Invoice No.", "english"), ("चालान संख्या", "hindi")]
        """
        x, y = position
        rgb_color = self._hex_to_rgb(color)

        for text, locale in segments:
            font = self.get_font_for_locale(locale, base_size)

            # Check if RTL
            is_rtl = REGIONAL_FONTS.get(locale, {}).get("rtl", False)

            if is_rtl:
                # Reverse text for RTL rendering
                text = text[::-1]

            draw.text((x, y), text, font=font, fill=rgb_color)

            # Get text width for next segment
            bbox = draw.textbbox((0, 0), text, font=font)
            x += bbox[2] - bbox[0] + base_size // 4  # Add small gap

    # ── Font Information ──────────────────────────────────────────────────────

    def list_fonts_for_locale(self, locale: str) -> List[str]:
        """List available fonts that support a locale."""
        locale_key = locale.replace("_mixed", "").lower()
        available = []

        for name, info in self.available_fonts.items():
            if locale_key in info.supports_scripts or locale_key == "english":
                available.append(info.name)

        return available

    def list_handwriting_fonts(self) -> List[str]:
        """List available handwriting fonts."""
        return [info.name for info in self.available_fonts.values() if info.is_handwriting]

    # ── Random Font Selection ─────────────────────────────────────────────────

    def random_font_for_locale(self, locale: str, size: int) -> ImageFont.FreeTypeFont:
        """Get a random font appropriate for the locale."""
        fonts = self.list_fonts_for_locale(locale)
        if fonts:
            return self.get_font(self.rng.choice(fonts), size)
        return self.get_font_for_locale(locale, size)

    def random_handwriting_spec(self) -> HandwritingSpec:
        """Generate random handwriting specification."""
        return HandwritingSpec(
            style=self.rng.choice(list(HANDWRITING_STYLES.keys())),
            ink_color=self.rng.choice(
                [
                    "#000066",  # Blue-black
                    "#000000",  # Black
                    "#0000AA",  # Blue
                    "#003366",  # Dark blue
                    "#333333",  # Dark gray (pencil-like)
                ]
            ),
            pen_type=self.rng.choice(["ballpoint", "gel", "fountain", "pencil"]),
            size=self.rng.randint(12, 18),
        )
