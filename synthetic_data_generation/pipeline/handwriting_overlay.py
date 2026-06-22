"""
Handwriting Overlay Module - Adds realistic handwritten annotations.

Provides:
- Margin calculations with scratched numbers
- Strikethrough corrections
- Whiteout/correction fluid patches
- Rubber stamp date fills
- Circled amounts with arrows
- Checkmarks and ticks
- Initials and approval marks
- Verified notations

Tools: Pillow, OpenCV, fontTools, NumPy
"""

import io
import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


class AnnotationType(Enum):
    """Types of handwritten annotations."""

    MARGIN_CALCULATION = "margin_calculation"
    STRIKETHROUGH = "strikethrough"
    WHITEOUT = "whiteout"
    DATE_STAMP_FILL = "date_stamp_fill"
    CIRCLE_AMOUNT = "circle_amount"
    CHECKMARK = "checkmark"
    TICK = "tick"
    INITIALS = "initials"
    VERIFIED = "verified"
    ARROW = "arrow"
    UNDERLINE = "underline"
    BRACKET = "bracket"
    QUESTION_MARK = "question_mark"
    EXCLAMATION = "exclamation"


class PenType(Enum):
    """Types of writing instruments."""

    BALLPOINT_BLUE = "ballpoint_blue"
    BALLPOINT_BLACK = "ballpoint_black"
    BALLPOINT_RED = "ballpoint_red"
    GEL_BLUE = "gel_blue"
    GEL_BLACK = "gel_black"
    PENCIL = "pencil"
    MARKER_RED = "marker_red"
    HIGHLIGHTER_YELLOW = "highlighter_yellow"
    HIGHLIGHTER_PINK = "highlighter_pink"


@dataclass
class HandwritingConfig:
    """Configuration for handwriting overlay."""

    enabled: bool = True

    margin_calc_probability: float = 0.08
    strikethrough_probability: float = 0.10
    whiteout_probability: float = 0.04
    date_fill_probability: float = 0.06
    circle_probability: float = 0.08
    checkmark_probability: float = 0.12
    initials_probability: float = 0.10
    verified_probability: float = 0.05

    max_annotations_per_doc: int = 5
    pressure_variance: float = 0.3
    baseline_wobble: float = 3.0

    seed: Optional[int] = None


@dataclass
class StrokeParams:
    """Parameters for a single stroke."""

    color: Tuple[int, int, int, int]
    width: float
    pressure_variance: float
    wobble: float
    fade: float = 0.0


class HandwritingStyle:
    """Defines handwriting characteristics."""

    PEN_COLORS: Dict[PenType, Tuple[int, int, int, int]] = {
        PenType.BALLPOINT_BLUE: (0, 0, 180, 255),
        PenType.BALLPOINT_BLACK: (20, 20, 20, 255),
        PenType.BALLPOINT_RED: (180, 0, 0, 255),
        PenType.GEL_BLUE: (0, 50, 220, 255),
        PenType.GEL_BLACK: (0, 0, 0, 255),
        PenType.PENCIL: (80, 80, 80, 200),
        PenType.MARKER_RED: (220, 0, 0, 255),
        PenType.HIGHLIGHTER_YELLOW: (255, 255, 0, 100),
        PenType.HIGHLIGHTER_PINK: (255, 150, 200, 100),
    }

    PEN_WIDTHS: Dict[PenType, Tuple[float, float]] = {
        PenType.BALLPOINT_BLUE: (1.5, 2.5),
        PenType.BALLPOINT_BLACK: (1.5, 2.5),
        PenType.BALLPOINT_RED: (1.5, 2.5),
        PenType.GEL_BLUE: (2.0, 3.0),
        PenType.GEL_BLACK: (2.0, 3.0),
        PenType.PENCIL: (1.0, 2.0),
        PenType.MARKER_RED: (3.0, 5.0),
        PenType.HIGHLIGHTER_YELLOW: (15.0, 25.0),
        PenType.HIGHLIGHTER_PINK: (15.0, 25.0),
    }

    @classmethod
    def get_stroke_params(cls, pen_type: PenType, pressure: float = 1.0) -> StrokeParams:
        """Get stroke parameters for a pen type."""
        color = cls.PEN_COLORS[pen_type]
        width_range = cls.PEN_WIDTHS[pen_type]
        width = random.uniform(*width_range) * pressure

        if pen_type == PenType.PENCIL:
            color = tuple(list(color[:3]) + [int(200 * pressure)])
            wobble = 1.5
        elif pen_type in [PenType.HIGHLIGHTER_YELLOW, PenType.HIGHLIGHTER_PINK]:
            wobble = 2.0
        else:
            wobble = 0.8

        return StrokeParams(
            color=color,
            width=width,
            pressure_variance=0.2,
            wobble=wobble,
        )


class HandwritingRenderer:
    """Renders handwritten elements onto images."""

    def __init__(self, config: Optional[HandwritingConfig] = None):
        self.config = config or HandwritingConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

        self._load_fonts()

    def _load_fonts(self):
        """Load handwriting-style fonts."""
        handwriting_fonts = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
        ]

        self.fonts = {}
        for size in [12, 14, 16, 18, 20, 24, 28, 32]:
            for font_path in handwriting_fonts:
                try:
                    self.fonts[size] = ImageFont.truetype(font_path, size)
                    break
                except:
                    continue

            if size not in self.fonts:
                self.fonts[size] = ImageFont.load_default()

    def _draw_wobbly_line(
        self, draw: ImageDraw.ImageDraw, start: Tuple[float, float], end: Tuple[float, float], params: StrokeParams, segments: int = 10
    ):
        """Draw a line with natural hand wobble."""
        points = []

        for i in range(segments + 1):
            t = i / segments
            x = start[0] + (end[0] - start[0]) * t
            y = start[1] + (end[1] - start[1]) * t

            if i > 0 and i < segments:
                x += random.gauss(0, params.wobble)
                y += random.gauss(0, params.wobble * 0.5)

            points.append((x, y))

        for i in range(len(points) - 1):
            pressure_mod = 1.0 + random.gauss(0, params.pressure_variance)
            width = max(1, int(params.width * pressure_mod))

            draw.line([points[i], points[i + 1]], fill=params.color, width=width)

    def _draw_wobbly_circle(self, draw: ImageDraw.ImageDraw, center: Tuple[float, float], radius: float, params: StrokeParams, segments: int = 24):
        """Draw a hand-drawn circle with imperfections."""
        points = []

        for i in range(segments + 3):
            angle = (i / segments) * 2 * math.pi
            r = radius + random.gauss(0, radius * 0.08)
            x = center[0] + r * math.cos(angle) + random.gauss(0, params.wobble)
            y = center[1] + r * math.sin(angle) + random.gauss(0, params.wobble)
            points.append((x, y))

        for i in range(len(points) - 1):
            pressure_mod = 1.0 + random.gauss(0, params.pressure_variance)
            width = max(1, int(params.width * pressure_mod))
            draw.line([points[i], points[i + 1]], fill=params.color, width=width)

    def add_margin_calculation(
        self,
        image: Image.Image,
        numbers: List[str],
        position: Optional[Tuple[int, int]] = None,
        pen_type: PenType = PenType.BALLPOINT_BLUE,
        include_scratched: bool = True,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add margin calculation with running totals.

        Simulates accountant's margin notes with:
        - Column of numbers
        - Running totals
        - Scratched out mistakes
        - Underlines
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        width, height = result.size

        if position is None:
            position = (width - random.randint(80, 150), random.randint(50, height // 3))

        params = HandwritingStyle.get_stroke_params(pen_type)
        font = self.fonts.get(14, self.fonts[12])

        x, y = position
        line_height = 20
        scratched_idx = random.randint(0, len(numbers) - 1) if include_scratched and len(numbers) > 1 else -1

        for i, num in enumerate(numbers):
            wobble_x = random.gauss(0, 2)
            wobble_y = random.gauss(0, 1)

            text_pos = (x + wobble_x, y + i * line_height + wobble_y)

            draw.text(text_pos, num, fill=params.color, font=font)

            if i == scratched_idx:
                bbox = draw.textbbox(text_pos, num, font=font)
                strike_y = (bbox[1] + bbox[3]) / 2
                self._draw_wobbly_line(draw, (bbox[0] - 3, strike_y), (bbox[2] + 3, strike_y), params)

        if len(numbers) > 1:
            total_y = y + len(numbers) * line_height
            line_y = total_y - 5
            self._draw_wobbly_line(draw, (x - 5, line_y), (x + 60, line_y), params)

            total = sum(float(n.replace(",", "")) for n in numbers if n.replace(",", "").replace(".", "").isdigit())
            total_text = f"{total:,.2f}"
            draw.text((x + random.gauss(0, 2), total_y + random.gauss(0, 1)), total_text, fill=params.color, font=font)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "margin_calculation",
            "position": position,
            "numbers": numbers,
            "scratched_index": scratched_idx,
        }

    def add_strikethrough(
        self,
        image: Image.Image,
        region: Tuple[int, int, int, int],
        style: str = "single",
        pen_type: PenType = PenType.BALLPOINT_RED,
        replacement_text: Optional[str] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add strikethrough correction.

        Styles:
        - single: Single horizontal line
        - double: Two parallel lines
        - scribble: Messy scribble over text
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        x1, y1, x2, y2 = region
        mid_y = (y1 + y2) / 2

        params = HandwritingStyle.get_stroke_params(pen_type)

        if style == "single":
            self._draw_wobbly_line(draw, (x1 - 3, mid_y), (x2 + 3, mid_y), params)
        elif style == "double":
            offset = 3
            self._draw_wobbly_line(draw, (x1 - 3, mid_y - offset), (x2 + 3, mid_y - offset), params)
            self._draw_wobbly_line(draw, (x1 - 3, mid_y + offset), (x2 + 3, mid_y + offset), params)
        elif style == "scribble":
            for _ in range(random.randint(3, 6)):
                start_y = random.uniform(y1, y2)
                end_y = random.uniform(y1, y2)
                self._draw_wobbly_line(draw, (x1 - 5, start_y), (x2 + 5, end_y), params)

        if replacement_text:
            font = self.fonts.get(14, self.fonts[12])
            text_y = y1 - 20
            draw.text((x1 + random.gauss(0, 2), text_y), replacement_text, fill=params.color, font=font)

            caret_x = x1 + len(replacement_text) * 4
            draw.polygon(
                [
                    (caret_x, y1 - 5),
                    (caret_x - 5, y1 - 15),
                    (caret_x + 5, y1 - 15),
                ],
                fill=params.color,
            )

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "strikethrough",
            "region": region,
            "style": style,
            "replacement": replacement_text,
        }

    def add_whiteout(
        self, image: Image.Image, region: Tuple[int, int, int, int], text_over: Optional[str] = None, pen_type: PenType = PenType.BALLPOINT_BLACK
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add correction fluid (whiteout) patch.

        Simulates:
        - White opaque patch
        - Slightly raised texture
        - Text written over (optional)
        """
        result = image.convert("RGBA")

        x1, y1, x2, y2 = region
        padding = 3

        whiteout = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(whiteout)

        points = []
        num_points = 12
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        rx, ry = (x2 - x1) / 2 + padding, (y2 - y1) / 2 + padding

        for i in range(num_points):
            angle = (i / num_points) * 2 * math.pi
            wobble_r = random.uniform(0.85, 1.15)
            x = cx + rx * wobble_r * math.cos(angle) + random.gauss(0, 2)
            y = cy + ry * wobble_r * math.sin(angle) + random.gauss(0, 1)
            points.append((x, y))

        whiteout_color = (252, 252, 250, 245)
        draw.polygon(points, fill=whiteout_color)

        draw.polygon(points, outline=(240, 240, 235, 200), width=1)

        result = Image.alpha_composite(result, whiteout)

        if text_over:
            text_overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
            text_draw = ImageDraw.Draw(text_overlay)

            params = HandwritingStyle.get_stroke_params(pen_type)
            font = self.fonts.get(12, self.fonts[12])

            text_x = x1 + padding + random.gauss(0, 1)
            text_y = y1 + padding + random.gauss(0, 1)

            text_draw.text((text_x, text_y), text_over, fill=params.color, font=font)

            result = Image.alpha_composite(result, text_overlay)

        return result.convert("RGB"), {
            "annotation": "whiteout",
            "region": region,
            "text_over": text_over,
        }

    def add_circle_amount(
        self,
        image: Image.Image,
        center: Tuple[int, int],
        radius: int = 25,
        pen_type: PenType = PenType.BALLPOINT_RED,
        add_arrow: bool = False,
        arrow_text: Optional[str] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add circle around amount with optional arrow.

        Auditor-style highlighting of key figures.
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        params = HandwritingStyle.get_stroke_params(pen_type)

        self._draw_wobbly_circle(draw, center, radius, params)

        if add_arrow:
            arrow_angle = random.uniform(0.5, 1.5)
            arrow_start = (center[0] + radius * 1.3 * math.cos(arrow_angle), center[1] + radius * 1.3 * math.sin(arrow_angle))
            arrow_end = (center[0] + radius * 2.5 * math.cos(arrow_angle), center[1] + radius * 2.5 * math.sin(arrow_angle))

            self._draw_wobbly_line(draw, arrow_start, arrow_end, params)

            arrow_head_angle = math.atan2(arrow_start[1] - arrow_end[1], arrow_start[0] - arrow_end[0])
            head_len = 10
            for offset in [-0.4, 0.4]:
                head_angle = arrow_head_angle + offset
                head_point = (arrow_start[0] + head_len * math.cos(head_angle), arrow_start[1] + head_len * math.sin(head_angle))
                self._draw_wobbly_line(draw, arrow_start, head_point, params, segments=3)

            if arrow_text:
                font = self.fonts.get(12, self.fonts[12])
                text_x = arrow_end[0] + 5
                text_y = arrow_end[1] - 8
                draw.text((text_x, text_y), arrow_text, fill=params.color, font=font)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "circle_amount",
            "center": center,
            "radius": radius,
            "has_arrow": add_arrow,
            "arrow_text": arrow_text,
        }

    def add_checkmark(
        self, image: Image.Image, position: Tuple[int, int], size: int = 20, pen_type: PenType = PenType.BALLPOINT_BLUE, style: str = "check"
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add checkmark or tick.

        Styles:
        - check: Standard checkmark
        - tick: Quick tick mark
        - cross: X mark
        - circle: Small circle
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        x, y = position
        params = HandwritingStyle.get_stroke_params(pen_type)

        if style == "check":
            p1 = (x, y + size * 0.5)
            p2 = (x + size * 0.35, y + size)
            p3 = (x + size, y)

            self._draw_wobbly_line(draw, p1, p2, params, segments=5)
            self._draw_wobbly_line(draw, p2, p3, params, segments=8)

        elif style == "tick":
            p1 = (x, y + size * 0.7)
            p2 = (x + size * 0.5, y + size)

            self._draw_wobbly_line(draw, p1, p2, params, segments=4)

        elif style == "cross":
            self._draw_wobbly_line(draw, (x, y), (x + size, y + size), params)
            self._draw_wobbly_line(draw, (x + size, y), (x, y + size), params)

        elif style == "circle":
            self._draw_wobbly_circle(draw, (x + size / 2, y + size / 2), size / 2, params, segments=12)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "checkmark",
            "position": position,
            "style": style,
            "size": size,
        }

    def add_initials(
        self,
        image: Image.Image,
        position: Tuple[int, int],
        initials: str = "RK",
        pen_type: PenType = PenType.BALLPOINT_BLUE,
        add_date: bool = False,
        date_text: str = "15/3",
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add handwritten initials (approval mark).
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        x, y = position
        params = HandwritingStyle.get_stroke_params(pen_type)
        font = self.fonts.get(16, self.fonts[14])

        for i, char in enumerate(initials):
            char_x = x + i * 12 + random.gauss(0, 2)
            char_y = y + random.gauss(0, 2)

            rotation = random.uniform(-10, 10)

            char_img = Image.new("RGBA", (30, 30), (255, 255, 255, 0))
            char_draw = ImageDraw.Draw(char_img)
            char_draw.text((5, 5), char, fill=params.color, font=font)

            char_img = char_img.rotate(rotation, resample=Image.BICUBIC, expand=False)

            overlay.paste(char_img, (int(char_x) - 5, int(char_y) - 5), char_img)

        if add_date:
            date_x = x + random.gauss(0, 2)
            date_y = y + 20 + random.gauss(0, 1)
            small_font = self.fonts.get(10, self.fonts[12])
            draw.text((date_x, date_y), date_text, fill=params.color, font=small_font)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "initials",
            "position": position,
            "initials": initials,
            "has_date": add_date,
        }

    def add_verified_stamp(
        self,
        image: Image.Image,
        position: Tuple[int, int],
        text: str = "VERIFIED",
        pen_type: PenType = PenType.BALLPOINT_RED,
        employee_code: Optional[str] = None,
        date_text: Optional[str] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add handwritten verification notation.
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        x, y = position
        params = HandwritingStyle.get_stroke_params(pen_type)
        font = self.fonts.get(14, self.fonts[12])
        small_font = self.fonts.get(10, self.fonts[12])

        for i, char in enumerate(text):
            char_x = x + i * 10 + random.gauss(0, 1.5)
            char_y = y + random.gauss(0, 1)
            draw.text((char_x, char_y), char, fill=params.color, font=font)

        line_y = y + 18
        self._draw_wobbly_line(draw, (x - 5, line_y), (x + len(text) * 10 + 5, line_y), params)

        if employee_code:
            draw.text((x + random.gauss(0, 1), y + 22), employee_code, fill=params.color, font=small_font)

        if date_text:
            draw.text((x + 50 + random.gauss(0, 1), y + 22), date_text, fill=params.color, font=small_font)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "verified",
            "position": position,
            "text": text,
            "employee_code": employee_code,
            "date": date_text,
        }

    def add_highlight(
        self, image: Image.Image, region: Tuple[int, int, int, int], color: PenType = PenType.HIGHLIGHTER_YELLOW
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add highlighter mark over text.
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        x1, y1, x2, y2 = region
        params = HandwritingStyle.get_stroke_params(color)

        mid_y = (y1 + y2) / 2
        num_strokes = max(1, int((y2 - y1) / params.width))

        for i in range(num_strokes):
            stroke_y = y1 + (i + 0.5) * (y2 - y1) / num_strokes
            self._draw_wobbly_line(draw, (x1 - 2, stroke_y + random.gauss(0, 1)), (x2 + 2, stroke_y + random.gauss(0, 1)), params, segments=15)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "highlight",
            "region": region,
            "color": color.value,
        }

    def add_bracket(
        self,
        image: Image.Image,
        region: Tuple[int, int, int, int],
        side: str = "right",
        pen_type: PenType = PenType.BALLPOINT_RED,
        annotation_text: Optional[str] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add bracket annotation around content.
        """
        result = image.convert("RGBA")
        overlay = Image.new("RGBA", result.size, (255, 255, 255, 0))
        draw = ImageDraw.Draw(overlay)

        x1, y1, x2, y2 = region
        params = HandwritingStyle.get_stroke_params(pen_type)

        bracket_size = 10

        if side == "right":
            bx = x2 + 5
            self._draw_wobbly_line(draw, (bx, y1), (bx + bracket_size, y1), params, segments=3)
            self._draw_wobbly_line(draw, (bx + bracket_size, y1), (bx + bracket_size, y2), params, segments=8)
            self._draw_wobbly_line(draw, (bx + bracket_size, y2), (bx, y2), params, segments=3)

            if annotation_text:
                font = self.fonts.get(12, self.fonts[12])
                draw.text((bx + bracket_size + 5, (y1 + y2) / 2 - 6), annotation_text, fill=params.color, font=font)

        elif side == "left":
            bx = x1 - 5
            self._draw_wobbly_line(draw, (bx, y1), (bx - bracket_size, y1), params, segments=3)
            self._draw_wobbly_line(draw, (bx - bracket_size, y1), (bx - bracket_size, y2), params, segments=8)
            self._draw_wobbly_line(draw, (bx - bracket_size, y2), (bx, y2), params, segments=3)

        result = Image.alpha_composite(result, overlay)

        return result.convert("RGB"), {
            "annotation": "bracket",
            "region": region,
            "side": side,
            "text": annotation_text,
        }

    def apply_random_annotations(self, image: Image.Image, num_annotations: Optional[int] = None) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """
        Apply random annotations based on config probabilities.
        """
        if num_annotations is None:
            num_annotations = random.randint(1, self.config.max_annotations_per_doc)

        width, height = image.size
        result = image
        annotations = []

        for _ in range(num_annotations):
            r = random.random()

            if r < self.config.checkmark_probability:
                pos = (random.randint(50, width - 50), random.randint(50, height - 50))
                result, ann = self.add_checkmark(result, pos, style=random.choice(["check", "tick"]))
                annotations.append(ann)

            elif r < self.config.checkmark_probability + self.config.circle_probability:
                center = (random.randint(100, width - 100), random.randint(100, height - 100))
                result, ann = self.add_circle_amount(result, center, radius=random.randint(15, 40), add_arrow=random.random() < 0.5)
                annotations.append(ann)

            elif r < self.config.checkmark_probability + self.config.circle_probability + self.config.initials_probability:
                pos = (random.randint(width - 150, width - 50), random.randint(height - 150, height - 50))
                initials = random.choice(["RK", "SK", "AK", "PK", "VK", "MK", "SS", "RS"])
                result, ann = self.add_initials(result, pos, initials=initials, add_date=random.random() < 0.6)
                annotations.append(ann)

        return result, annotations


class HandwritingOverlayGenerator:
    """Factory for generating handwriting overlays."""

    @staticmethod
    def create_auditor_annotations(
        image: Image.Image, num_circles: int = 2, num_ticks: int = 3, add_initials: bool = True, seed: Optional[int] = None
    ) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Create auditor-style annotations."""
        renderer = HandwritingRenderer(HandwritingConfig(seed=seed))
        result = image
        annotations = []

        width, height = image.size

        for _ in range(num_circles):
            center = (random.randint(100, width - 100), random.randint(100, height - 100))
            result, ann = renderer.add_circle_amount(
                result,
                center,
                pen_type=PenType.BALLPOINT_RED,
                add_arrow=random.random() < 0.5,
                arrow_text=random.choice(["Check", "Verify", "?", "OK", None]),
            )
            annotations.append(ann)

        for _ in range(num_ticks):
            pos = (random.randint(30, 80), random.randint(50, height - 50))
            result, ann = renderer.add_checkmark(result, pos, style="check")
            annotations.append(ann)

        if add_initials:
            pos = (width - 80, height - 80)
            result, ann = renderer.add_initials(
                result, pos, initials=random.choice(["RK", "SK", "AK"]), add_date=True, date_text=f"{random.randint(1, 28)}/{random.randint(1, 12)}"
            )
            annotations.append(ann)

        return result, annotations

    @staticmethod
    def create_correction_overlay(
        image: Image.Image, num_corrections: int = 2, seed: Optional[int] = None
    ) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Create document with corrections."""
        renderer = HandwritingRenderer(HandwritingConfig(seed=seed))
        result = image
        annotations = []

        width, height = image.size

        for _ in range(num_corrections):
            if random.random() < 0.5:
                x1 = random.randint(100, width - 200)
                y1 = random.randint(100, height - 100)
                region = (x1, y1, x1 + random.randint(50, 150), y1 + 20)
                result, ann = renderer.add_strikethrough(
                    result, region, style=random.choice(["single", "double"]), replacement_text=str(random.randint(1000, 9999))
                )
            else:
                x1 = random.randint(100, width - 100)
                y1 = random.randint(100, height - 100)
                region = (x1, y1, x1 + random.randint(40, 80), y1 + 18)
                result, ann = renderer.add_whiteout(result, region, text_over=str(random.randint(100, 999)))
            annotations.append(ann)

        return result, annotations
