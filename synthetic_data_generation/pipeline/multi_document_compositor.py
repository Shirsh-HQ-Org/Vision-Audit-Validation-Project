"""
Multi-Document Compositor Module - Composes multiple documents in scenes.

Provides:
- Stapled document stacks (page 2+ with staple shadows)
- Clipped attachments (invoice + challan + certificate)
- Sticky note overlays (partially covering content)
- Register binding (visible binding edge, ring marks)
- Plastic sleeve effects (glare, reflections)
- Envelope window views (address through cutout)

Tools: ReportLab, Pillow, OpenCV, NumPy
"""

import io
import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


class CompositionType(Enum):
    """Types of multi-document compositions."""

    STAPLED_STACK = "stapled_stack"
    CLIPPED_BUNDLE = "clipped_bundle"
    STICKY_NOTE = "sticky_note"
    REGISTER_BOUND = "register_bound"
    PLASTIC_SLEEVE = "plastic_sleeve"
    ENVELOPE_WINDOW = "envelope_window"
    FOLDER_PARTIAL = "folder_partial"
    CLIPBOARD = "clipboard"
    OVERLAPPING = "overlapping"


class ClipType(Enum):
    """Types of document clips."""

    PAPER_CLIP = "paper_clip"
    BINDER_CLIP = "binder_clip"
    BULLDOG_CLIP = "bulldog_clip"
    STAPLE = "staple"


class StickyNoteColor(Enum):
    """Sticky note colors."""

    YELLOW = (255, 255, 150)
    PINK = (255, 200, 200)
    BLUE = (200, 220, 255)
    GREEN = (200, 255, 200)
    ORANGE = (255, 220, 180)


@dataclass
class MultiDocConfig:
    """Configuration for multi-document composition."""

    stapled_stack_probability: float = 0.08
    clipped_bundle_probability: float = 0.06
    sticky_note_probability: float = 0.10
    register_bound_probability: float = 0.04
    plastic_sleeve_probability: float = 0.05
    envelope_window_probability: float = 0.03
    folder_partial_probability: float = 0.05

    max_stack_pages: int = 5
    max_sticky_notes: int = 3

    seed: Optional[int] = None


@dataclass
class StackConfig:
    """Configuration for stacked documents."""

    num_pages: int = 2
    page_offset: Tuple[int, int] = (3, 3)
    staple_position: str = "top_left"
    show_page_edges: bool = True


class StapleGenerator:
    """Generates realistic staple marks and shadows."""

    @staticmethod
    def create_staple_mark(
        size: Tuple[int, int] = (20, 8), position: str = "top_left", style: str = "standard", with_rust: bool = False
    ) -> Image.Image:
        """Create a staple mark image."""
        width, height = size
        staple = Image.new("RGBA", (width * 2, height * 3), (255, 255, 255, 0))
        draw = ImageDraw.Draw(staple)

        staple_color = (80, 80, 90, 255)
        if with_rust:
            rust_factor = random.uniform(0.2, 0.5)
            staple_color = (int(80 + 100 * rust_factor), int(80 - 20 * rust_factor), int(90 - 40 * rust_factor), 255)

        crown_y = height // 2
        leg_length = height

        draw.rectangle([(2, crown_y), (width - 2, crown_y + 2)], fill=staple_color)

        draw.rectangle([(2, crown_y + 2), (4, crown_y + 2 + leg_length)], fill=staple_color)
        draw.rectangle([(width - 4, crown_y + 2), (width - 2, crown_y + 2 + leg_length)], fill=staple_color)

        shadow_color = (0, 0, 0, 60)
        draw.rectangle([(4, crown_y + 3), (width - 2, crown_y + 5)], fill=shadow_color)

        return staple

    @staticmethod
    def create_staple_shadow(size: Tuple[int, int] = (25, 12), depth: int = 2) -> Image.Image:
        """Create shadow effect for stapled pages."""
        width, height = size
        shadow = Image.new("RGBA", (width + 10, height + 10), (255, 255, 255, 0))
        draw = ImageDraw.Draw(shadow)

        for i in range(depth):
            alpha = 40 - i * 10
            offset = i * 2
            draw.ellipse([(offset, offset), (width + offset, height + offset)], fill=(0, 0, 0, alpha))

        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=2))

        return shadow


class StickyNoteGenerator:
    """Generates realistic sticky notes."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)

        self._load_fonts()

    def _load_fonts(self):
        """Load fonts for sticky note text."""
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]

        self.fonts = {}
        for size in [10, 12, 14, 16]:
            for font_path in font_paths:
                try:
                    self.fonts[size] = ImageFont.truetype(font_path, size)
                    break
                except:
                    pass
            if size not in self.fonts:
                self.fonts[size] = ImageFont.load_default()

    def create_sticky_note(
        self,
        text: str,
        size: Tuple[int, int] = (100, 80),
        color: StickyNoteColor = StickyNoteColor.YELLOW,
        rotation: float = 0,
        curl_corner: bool = True,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create a sticky note with handwritten text."""
        width, height = size
        note = Image.new("RGBA", (width + 20, height + 20), (255, 255, 255, 0))
        draw = ImageDraw.Draw(note)

        base_color = color.value
        note_color = (*base_color, 240)

        points = [
            (5, 5),
            (width + 5, 5 + random.randint(-2, 2)),
            (width + 5 + random.randint(-3, 3), height + 5),
            (5 + random.randint(-2, 2), height + 5 + random.randint(-2, 2)),
        ]
        draw.polygon(points, fill=note_color)

        shadow_color = (0, 0, 0, 40)
        shadow_points = [(p[0] + 3, p[1] + 3) for p in points]
        shadow_note = Image.new("RGBA", note.size, (255, 255, 255, 0))
        shadow_draw = ImageDraw.Draw(shadow_note)
        shadow_draw.polygon(shadow_points, fill=shadow_color)
        shadow_note = shadow_note.filter(ImageFilter.GaussianBlur(radius=3))

        combined = Image.alpha_composite(shadow_note, note)
        draw = ImageDraw.Draw(combined)

        if curl_corner:
            curl_size = random.randint(10, 20)
            curl_points = [
                (width + 5 - curl_size, height + 5),
                (width + 5, height + 5 - curl_size),
                (width + 5, height + 5),
            ]

            darker_color = tuple(max(0, c - 30) for c in base_color) + (255,)
            draw.polygon(curl_points, fill=darker_color)

        font = self.fonts.get(12, self.fonts[10])
        text_color = (60, 60, 80, 255)

        lines = text.split("\n")
        y_offset = 15
        for line in lines[:4]:
            x_wobble = random.gauss(0, 2)
            y_wobble = random.gauss(0, 1)
            draw.text((15 + x_wobble, y_offset + y_wobble), line[:15], fill=text_color, font=font)
            y_offset += 18

        if rotation != 0:
            combined = combined.rotate(rotation, resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255, 0))

        return combined, {
            "type": "sticky_note",
            "color": color.name,
            "text": text,
            "rotation": rotation,
        }


class ClipGenerator:
    """Generates paper clips and binder clips."""

    @staticmethod
    def create_paper_clip(
        size: Tuple[int, int] = (40, 15), color: Tuple[int, int, int, int] = (180, 180, 190, 255), style: str = "standard"
    ) -> Image.Image:
        """Create a paper clip image."""
        width, height = size
        clip = Image.new("RGBA", (width, height * 3), (255, 255, 255, 0))
        draw = ImageDraw.Draw(clip)

        wire_width = 2

        draw.arc([(0, 0), (20, height * 2)], 90, 270, fill=color, width=wire_width)

        draw.line([(10, 0), (width - 10, 0)], fill=color, width=wire_width)

        draw.arc([(width - 20, 0), (width, height * 2)], -90, 90, fill=color, width=wire_width)

        draw.line([(10, height * 2), (width - 10, height * 2)], fill=color, width=wire_width)

        draw.arc([(5, height), (25, height * 3)], 90, 270, fill=color, width=wire_width)

        return clip

    @staticmethod
    def create_binder_clip(size: Tuple[int, int] = (50, 30), color: Tuple[int, int, int, int] = (30, 30, 30, 255)) -> Image.Image:
        """Create a binder clip image."""
        width, height = size
        clip = Image.new("RGBA", (width, height + 20), (255, 255, 255, 0))
        draw = ImageDraw.Draw(clip)

        body_height = height // 2
        draw.rectangle([(5, 0), (width - 5, body_height)], fill=color, outline=(60, 60, 60, 255), width=1)

        handle_color = (180, 180, 180, 255)
        handle_width = 3

        draw.arc([(0, -body_height), (width // 2 - 5, body_height + 10)], 0, 180, fill=handle_color, width=handle_width)

        draw.arc([(width // 2 + 5, -body_height), (width, body_height + 10)], 0, 180, fill=handle_color, width=handle_width)

        return clip

    @staticmethod
    def create_bulldog_clip(size: Tuple[int, int] = (60, 25)) -> Image.Image:
        """Create a bulldog clip image."""
        width, height = size
        clip = Image.new("RGBA", (width, height + 10), (255, 255, 255, 0))
        draw = ImageDraw.Draw(clip)

        body_color = (50, 50, 55, 255)
        draw.polygon([(10, 0), (width - 10, 0), (width - 5, height), (5, height)], fill=body_color)

        jaw_color = (70, 70, 75, 255)
        draw.polygon([(5, height), (width - 5, height), (width - 8, height + 8), (8, height + 8)], fill=jaw_color)

        handle_color = (180, 180, 180, 255)
        draw.ellipse([(width // 2 - 8, -5), (width // 2 + 8, 10)], outline=handle_color, width=2)

        return clip


class PlasticSleeveEffect:
    """Creates plastic sleeve/poly bag effects."""

    @staticmethod
    def apply_sleeve_effect(
        document: Image.Image, glare_intensity: float = 0.3, crinkle_amount: float = 0.2, edge_reflection: bool = True
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply plastic sleeve effect to document."""
        width, height = document.size
        result = document.convert("RGBA")
        img_array = np.array(result).astype(float)

        if glare_intensity > 0:
            glare_overlay = np.zeros((height, width), dtype=float)

            num_glares = random.randint(1, 3)
            for _ in range(num_glares):
                cx = random.randint(width // 4, 3 * width // 4)
                cy = random.randint(height // 4, 3 * height // 4)
                rx = random.randint(50, 150)
                ry = random.randint(30, 80)

                y_coords, x_coords = np.ogrid[:height, :width]
                ellipse = ((x_coords - cx) / rx) ** 2 + ((y_coords - cy) / ry) ** 2
                glare = np.clip(1 - ellipse, 0, 1) * glare_intensity * 255

                glare_overlay = np.maximum(glare_overlay, glare)

            for c in range(3):
                img_array[:, :, c] = np.clip(img_array[:, :, c] + glare_overlay, 0, 255)

        if crinkle_amount > 0:
            freq = random.uniform(0.02, 0.05)
            x_coords = np.arange(width).reshape(1, -1)
            y_coords = np.arange(height).reshape(-1, 1)

            crinkle = np.sin(freq * x_coords + random.random() * 10) * np.sin(freq * y_coords + random.random() * 10)
            crinkle = crinkle * crinkle_amount * 20

            for c in range(3):
                img_array[:, :, c] = np.clip(img_array[:, :, c] + crinkle, 0, 255)

        if edge_reflection:
            edge_width = 30
            edge_gradient = np.zeros((height, width), dtype=float)

            for i in range(edge_width):
                intensity = (edge_width - i) / edge_width * 30
                if i < height:
                    edge_gradient[i, :] = intensity
                    edge_gradient[height - 1 - i, :] = intensity
                if i < width:
                    edge_gradient[:, i] = np.maximum(edge_gradient[:, i], intensity)
                    edge_gradient[:, width - 1 - i] = np.maximum(edge_gradient[:, width - 1 - i], intensity)

            for c in range(3):
                img_array[:, :, c] = np.clip(img_array[:, :, c] + edge_gradient, 0, 255)

        result = Image.fromarray(img_array.astype(np.uint8))

        return result.convert("RGB"), {
            "effect": "plastic_sleeve",
            "glare_intensity": glare_intensity,
            "crinkle_amount": crinkle_amount,
        }


class EnvelopeWindowEffect:
    """Creates envelope window view effect."""

    @staticmethod
    def create_envelope_window_view(
        document: Image.Image, window_region: Tuple[int, int, int, int], envelope_color: Tuple[int, int, int] = (245, 240, 230)
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create view of document through envelope window.

        Only the window_region of the document is visible.
        """
        doc_width, doc_height = document.size
        x1, y1, x2, y2 = window_region

        result = Image.new("RGB", (doc_width, doc_height), envelope_color)

        window_content = document.crop(window_region)

        window_overlay = Image.new("RGBA", (x2 - x1, y2 - y1), (255, 255, 255, 0))
        window_overlay.paste(window_content, (0, 0))

        glare = Image.new("RGBA", (x2 - x1, y2 - y1), (255, 255, 255, 30))
        window_overlay = Image.alpha_composite(window_overlay.convert("RGBA"), glare)

        result.paste(window_overlay.convert("RGB"), (x1, y1))

        draw = ImageDraw.Draw(result)

        paper_texture = np.random.normal(0, 3, (doc_height, doc_width))
        result_array = np.array(result).astype(float)
        for c in range(3):
            result_array[:, :, c] = np.clip(result_array[:, :, c] + paper_texture, 0, 255)

        result = Image.fromarray(result_array.astype(np.uint8))

        return result, {
            "effect": "envelope_window",
            "window_region": window_region,
        }


class MultiDocumentCompositor:
    """
    Main compositor for multi-document scenes.

    Combines documents with clips, notes, sleeves, and other elements
    to create realistic multi-document scenarios.
    """

    def __init__(self, config: Optional[MultiDocConfig] = None):
        self.config = config or MultiDocConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

        self.sticky_note_gen = StickyNoteGenerator(self.config.seed)

    def create_stapled_stack(
        self, pages: List[Image.Image], staple_position: str = "top_left", page_offset: Tuple[int, int] = (4, 4)
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create a stapled document stack.

        Shows multiple pages with offset and staple.
        """
        if not pages:
            raise ValueError("At least one page required")

        base_page = pages[0]
        base_width, base_height = base_page.size

        total_offset_x = page_offset[0] * (len(pages) - 1)
        total_offset_y = page_offset[1] * (len(pages) - 1)

        result_width = base_width + total_offset_x + 20
        result_height = base_height + total_offset_y + 20

        result = Image.new("RGB", (result_width, result_height), (240, 240, 240))

        for i in range(len(pages) - 1, -1, -1):
            page = pages[i]
            offset_x = 10 + page_offset[0] * i
            offset_y = 10 + page_offset[1] * i

            shadow = Image.new("RGBA", page.size, (0, 0, 0, 0))
            shadow_draw = ImageDraw.Draw(shadow)
            shadow_draw.rectangle([(0, 0), (page.size[0], page.size[1])], fill=(0, 0, 0, 30))
            shadow = shadow.filter(ImageFilter.GaussianBlur(radius=3))

            result.paste(shadow, (offset_x + 3, offset_y + 3), shadow)
            result.paste(page, (offset_x, offset_y))

        staple = StapleGenerator.create_staple_mark(with_rust=random.random() < 0.2)

        if staple_position == "top_left":
            staple_x, staple_y = 20, 20
            staple = staple.rotate(45, expand=True)
        elif staple_position == "top_center":
            staple_x, staple_y = result_width // 2 - 10, 15
        elif staple_position == "top_right":
            staple_x, staple_y = result_width - 40, 20
            staple = staple.rotate(-45, expand=True)
        else:
            staple_x, staple_y = 20, 20

        result_rgba = result.convert("RGBA")
        result_rgba.paste(staple, (staple_x, staple_y), staple)

        return result_rgba.convert("RGB"), {
            "composition": "stapled_stack",
            "num_pages": len(pages),
            "staple_position": staple_position,
            "page_offset": page_offset,
        }

    def create_clipped_bundle(
        self, documents: List[Image.Image], clip_type: ClipType = ClipType.PAPER_CLIP, clip_position: str = "top"
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create a clipped document bundle.
        """
        if not documents:
            raise ValueError("At least one document required")

        base_width, base_height = documents[0].size

        result_width = base_width + 30
        result_height = base_height + 30

        result = Image.new("RGB", (result_width, result_height), (245, 245, 240))

        for i, doc in enumerate(reversed(documents)):
            offset_x = 15 + i * 3
            offset_y = 15 + i * 3
            result.paste(doc, (offset_x, offset_y))

        if clip_type == ClipType.PAPER_CLIP:
            clip = ClipGenerator.create_paper_clip()
        elif clip_type == ClipType.BINDER_CLIP:
            clip = ClipGenerator.create_binder_clip()
        elif clip_type == ClipType.BULLDOG_CLIP:
            clip = ClipGenerator.create_bulldog_clip()
        else:
            clip = StapleGenerator.create_staple_mark()

        if clip_position == "top":
            clip_x = result_width // 2 - clip.width // 2
            clip_y = 5
        elif clip_position == "top_right":
            clip_x = result_width - clip.width - 20
            clip_y = 10
        else:
            clip_x = 10
            clip_y = 10

        result_rgba = result.convert("RGBA")
        result_rgba.paste(clip, (clip_x, clip_y), clip)

        return result_rgba.convert("RGB"), {
            "composition": "clipped_bundle",
            "num_documents": len(documents),
            "clip_type": clip_type.value,
            "clip_position": clip_position,
        }

    def add_sticky_note(
        self,
        document: Image.Image,
        text: str,
        position: Optional[Tuple[int, int]] = None,
        color: Optional[StickyNoteColor] = None,
        rotation: Optional[float] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Add a sticky note to document.
        """
        doc_width, doc_height = document.size

        if color is None:
            color = random.choice(list(StickyNoteColor))

        if rotation is None:
            rotation = random.uniform(-15, 15)

        note_size = (random.randint(80, 120), random.randint(60, 100))
        note, note_meta = self.sticky_note_gen.create_sticky_note(text, size=note_size, color=color, rotation=rotation)

        if position is None:
            position = (random.randint(20, doc_width - note.width - 20), random.randint(20, doc_height - note.height - 20))

        result = document.convert("RGBA")
        result.paste(note, position, note)

        metadata = {
            "composition": "sticky_note",
            "position": position,
            **note_meta,
        }

        return result.convert("RGB"), metadata

    def create_folder_partial_view(
        self, document: Image.Image, visible_portion: float = 0.7, folder_color: Tuple[int, int, int] = (200, 180, 150), folder_side: str = "right"
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create document partially in folder.
        """
        doc_width, doc_height = document.size

        result = Image.new("RGB", (doc_width, doc_height), (240, 240, 235))

        if folder_side == "right":
            visible_width = int(doc_width * visible_portion)
            result.paste(document.crop((0, 0, visible_width, doc_height)), (0, 0))

            folder = Image.new("RGB", (doc_width - visible_width + 20, doc_height), folder_color)
            folder_draw = ImageDraw.Draw(folder)

            folder_draw.line([(0, 0), (0, doc_height)], fill=tuple(max(0, c - 30) for c in folder_color), width=3)

            tab_height = 40
            tab_points = [
                (folder.width - 60, 30),
                (folder.width - 10, 30),
                (folder.width - 10, 30 + tab_height),
                (folder.width - 60, 30 + tab_height),
            ]
            folder_draw.polygon(tab_points, fill=tuple(min(255, c + 20) for c in folder_color))

            result.paste(folder, (visible_width - 10, 0))

        elif folder_side == "bottom":
            visible_height = int(doc_height * visible_portion)
            result.paste(document.crop((0, 0, doc_width, visible_height)), (0, 0))

            folder = Image.new("RGB", (doc_width, doc_height - visible_height + 20), folder_color)
            result.paste(folder, (0, visible_height - 10))

        return result, {
            "composition": "folder_partial",
            "visible_portion": visible_portion,
            "folder_side": folder_side,
        }

    def create_clipboard_view(
        self, document: Image.Image, clipboard_color: Tuple[int, int, int] = (139, 90, 43)
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Create document on clipboard.
        """
        doc_width, doc_height = document.size

        clip_width = 80
        clip_height = 30

        result_height = doc_height + clip_height + 20
        result_width = doc_width + 40

        result = Image.new("RGB", (result_width, result_height), (200, 200, 195))

        board = Image.new("RGB", (doc_width + 20, doc_height + clip_height + 10), clipboard_color)
        board_draw = ImageDraw.Draw(board)

        for i in range(0, board.width, 50):
            board_draw.line([(i, 0), (i, board.height)], fill=tuple(c - 10 for c in clipboard_color), width=1)

        result.paste(board, (10, 10))

        result.paste(document, (20, clip_height + 15))

        clip = Image.new("RGBA", (clip_width, clip_height), (0, 0, 0, 0))
        clip_draw = ImageDraw.Draw(clip)

        clip_draw.rectangle([(0, clip_height // 2), (clip_width, clip_height)], fill=(60, 60, 65, 255))

        clip_draw.arc([(-10, 0), (clip_width + 10, clip_height)], 180, 360, fill=(80, 80, 85, 255), width=5)

        clip_x = (result_width - clip_width) // 2
        result_rgba = result.convert("RGBA")
        result_rgba.paste(clip, (clip_x, 5), clip)

        return result_rgba.convert("RGB"), {
            "composition": "clipboard",
            "clipboard_color": clipboard_color,
        }

    def apply_random_composition(
        self, document: Image.Image, additional_docs: Optional[List[Image.Image]] = None
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """
        Apply random composition based on probabilities.
        """
        r = random.random()

        if r < self.config.sticky_note_probability:
            notes = ["Check this!", "Call vendor", "Verify amt", "Pending", "OK", "?", "Urgent"]
            return self.add_sticky_note(document, random.choice(notes))

        elif r < self.config.sticky_note_probability + self.config.folder_partial_probability:
            return self.create_folder_partial_view(document, visible_portion=random.uniform(0.6, 0.85))

        elif r < (self.config.sticky_note_probability + self.config.folder_partial_probability + self.config.plastic_sleeve_probability):
            return PlasticSleeveEffect.apply_sleeve_effect(document, glare_intensity=random.uniform(0.2, 0.4))

        elif additional_docs and r < (
            self.config.sticky_note_probability
            + self.config.folder_partial_probability
            + self.config.plastic_sleeve_probability
            + self.config.stapled_stack_probability
        ):
            pages = [document] + additional_docs[: self.config.max_stack_pages - 1]
            return self.create_stapled_stack(pages)

        return document, {"composition": None}


class MultiDocFactory:
    """Factory for common multi-document compositions."""

    @staticmethod
    def create_invoice_with_attachments(
        invoice: Image.Image, challan: Optional[Image.Image] = None, receipt: Optional[Image.Image] = None, seed: Optional[int] = None
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create invoice with typical attachments."""
        compositor = MultiDocumentCompositor(MultiDocConfig(seed=seed))

        docs = [invoice]
        if challan:
            docs.append(challan)
        if receipt:
            docs.append(receipt)

        if len(docs) > 1:
            return compositor.create_clipped_bundle(docs, clip_type=random.choice([ClipType.PAPER_CLIP, ClipType.BINDER_CLIP]))

        return invoice, {"composition": None}

    @staticmethod
    def create_annotated_document(document: Image.Image, num_notes: int = 2, seed: Optional[int] = None) -> Tuple[Image.Image, List[Dict[str, Any]]]:
        """Create document with multiple sticky notes."""
        compositor = MultiDocumentCompositor(MultiDocConfig(seed=seed))

        result = document
        annotations = []

        note_texts = ["Check!", "Verify", "Call", "Pending", "Approved", "Query", "Follow up", "Urgent", "OK", "Review"]

        for _ in range(num_notes):
            result, meta = compositor.add_sticky_note(result, text=random.choice(note_texts))
            annotations.append(meta)

        return result, annotations
