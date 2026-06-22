"""
background_compositor.py
------------------------
Places a rendered/augmented document onto a real or synthetic capture scene.

The compositor tracks the document quadrilateral in final image coordinates,
adds shadows, supports optional distractor documents, and falls back to
procedural backgrounds when no real background directory is provided.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from pipeline.tracer import get_current_tracer

Point = Tuple[float, float]


@dataclass
class CompositionMetadata:
    scene_width: int
    scene_height: int
    document_obb: List[List[float]]
    local_document_corners: List[List[float]]
    paste_position: List[int]
    document_scale: float
    background_type: str
    background_path: Optional[str] = None
    is_partial_document: bool = False
    background_tags: List[str] = field(default_factory=list)
    distractor_documents: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BackgroundCompositor:
    """Composites a document image into a configurable scene."""

    def __init__(self, cfg: Dict[str, Any], seed: int = 0):
        self.root_cfg = cfg
        self.cfg = cfg.get("backgrounds", {})
        self.aug_cfg = cfg.get("augmentation", {})
        self.rng = random.Random(seed)
        self.scene_w = int(self.cfg.get("scene_width_px", 1600))
        self.scene_h = int(self.cfg.get("scene_height_px", 1200))
        self.real_backgrounds = self._discover_real_backgrounds(self.cfg.get("real_bg_dir", ""))

    def _trace(self, effect_name: str, params: Dict[str, Any]) -> None:
        """Log a compositing effect to the tracer if available."""
        tracer = get_current_tracer()
        if tracer is None:
            return
        tracer.log(
            function=effect_name,
            parameters=params,
            module="background_compositor",
            result="applied",
        )

    def composite(
        self,
        document: Image.Image,
        local_corners: Optional[Sequence[Sequence[float]]] = None,
        profile: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Image.Image, CompositionMetadata]:
        """Return final scene image plus placement metadata."""
        tags = set((profile or {}).get("all_tags", []))
        bg, bg_type, bg_path = self._choose_background(tags)
        bg = bg.convert("RGBA")

        self._trace(
            "choose_background",
            {
                "background_type": bg_type,
                "background_path": bg_path,
                "scene_size": (self.scene_w, self.scene_h),
            },
        )

        distractors: List[Dict[str, Any]] = []
        if (
            self.rng.random() < self.aug_cfg.get("multi_doc_frame_prob", 0.0)
            or "other_documents_in_frame" in tags
            or "side_by_side_documents" in tags
            or "overlapping_documents" in tags
        ):
            distractors.append(self._add_distractor_document(bg, overlap="overlapping_documents" in tags))
            self._trace(
                "add_distractor_document",
                {
                    "overlap": "overlapping_documents" in tags,
                    "triggered_by_tags": [t for t in tags if "document" in t],
                },
            )
        if "envelope_or_folder" in tags:
            self._add_folder_layer(bg)
            self._trace("add_folder_layer", {"triggered_by": "envelope_or_folder"})

        doc = document.convert("RGBA")
        w, h = doc.size
        if local_corners is None:
            local_corners = [(0, 0), (w, 0), (w, h), (0, h)]
        corners = [(float(x), float(y)) for x, y in local_corners]

        max_scale = min(self.scene_w / max(w, 1), self.scene_h / max(h, 1))
        # Keep document large enough to be readable (min 70% of scene, typically 80-95%)
        scale = max(0.70, max_scale * self.rng.uniform(0.80, 0.98))
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        doc = doc.resize((new_w, new_h), Image.Resampling.BICUBIC)
        scaled_corners = [(x * scale, y * scale) for x, y in corners]

        allow_partial = (
            self.rng.random() < self.aug_cfg.get("partial_document_prob", 0.04) or "partial_document" in tags or "small_document_fraction" in tags
        )
        if "small_document_fraction" in tags:
            # Even for small fraction, keep readable (min 65%)
            scale *= self.rng.uniform(0.65, 0.85)
            new_w = max(1, int(w * scale))
            new_h = max(1, int(h * scale))
            doc = document.convert("RGBA").resize((new_w, new_h), Image.Resampling.BICUBIC)
            scaled_corners = [(cx * scale, cy * scale) for cx, cy in corners]
        if allow_partial:
            x = self.rng.randint(-int(new_w * 0.18), self.scene_w - int(new_w * 0.82))
            y = self.rng.randint(-int(new_h * 0.18), self.scene_h - int(new_h * 0.82))
        else:
            x = self.rng.randint(12, max(12, self.scene_w - new_w - 12))
            y = self.rng.randint(12, max(12, self.scene_h - new_h - 12))

        final_corners = [[round(x + px, 2), round(y + py, 2)] for px, py in scaled_corners]
        polygon = [(px, py) for px, py in scaled_corners]
        mask = Image.new("L", doc.size, 0)
        ImageDraw.Draw(mask).polygon(polygon, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(radius=0.4))

        self._paste_shadow(bg, mask, x, y)
        # Re-mask the full document layer so perspective-fill corners disappear.
        masked_doc = Image.new("RGBA", doc.size, (0, 0, 0, 0))
        masked_doc.paste(doc, (0, 0), mask)
        self._alpha_composite_clipped(bg, masked_doc, x, y)

        meta = CompositionMetadata(
            scene_width=self.scene_w,
            scene_height=self.scene_h,
            document_obb=final_corners,
            local_document_corners=[[round(px, 2), round(py, 2)] for px, py in scaled_corners],
            paste_position=[x, y],
            document_scale=round(scale, 6),
            background_type=bg_type,
            background_path=bg_path,
            is_partial_document=allow_partial,
            background_tags=sorted(
                tag
                for tag in tags
                if tag.endswith("_surface")
                or "environment" in tag
                or tag
                in {
                    "other_documents_in_frame",
                    "side_by_side_documents",
                    "overlapping_documents",
                    "envelope_or_folder",
                }
            ),
            distractor_documents=distractors,
        )

        self._trace(
            "composite_complete",
            {
                "document_scale": round(scale, 4),
                "paste_position": [x, y],
                "is_partial_document": allow_partial,
                "num_distractors": len(distractors),
                "background_tags": list(meta.background_tags),
            },
        )

        return bg.convert("RGB"), meta

    def _discover_real_backgrounds(self, root: str) -> List[Path]:
        if not root:
            return []
        p = Path(root).expanduser()
        if not p.exists():
            return []
        patterns = ("*.jpg", "*.jpeg", "*.png", "*.webp")
        files: List[Path] = []
        for pattern in patterns:
            files.extend(p.rglob(pattern))
        return sorted(files)

    def _choose_background(self, tags: set) -> Tuple[Image.Image, str, Optional[str]]:
        use_real = self.real_backgrounds and self.rng.random() < float(self.cfg.get("use_real_prob", 0.55))
        if use_real:
            path = self.rng.choice(self.real_backgrounds)
            try:
                return self._fit_background(Image.open(path)), "real", str(path)
            except Exception:
                pass
        return self._synthetic_background(tags), "synthetic", None

    def _fit_background(self, img: Image.Image) -> Image.Image:
        img = img.convert("RGB")
        scale = max(self.scene_w / img.width, self.scene_h / img.height)
        resized = img.resize(
            (int(img.width * scale) + 1, int(img.height * scale) + 1),
            Image.Resampling.BICUBIC,
        )
        x = self.rng.randint(0, max(0, resized.width - self.scene_w))
        y = self.rng.randint(0, max(0, resized.height - self.scene_h))
        return resized.crop((x, y, x + self.scene_w, y + self.scene_h))

    def _synthetic_background(self, tags: set) -> Image.Image:
        kind = self.cfg.get("synthetic_type", "perlin")
        palettes = {
            "plain_light_surface": ((232, 231, 224), (170, 168, 160), "paper_desk"),
            "plain_dark_surface": ((45, 48, 49), (18, 18, 18), "dark_counter"),
            "patterned_surface": ((184, 148, 104), (92, 54, 26), "wood"),
            "fabric_surface": ((104, 120, 142), (44, 52, 67), "fabric"),
            "transparent_surface": ((160, 180, 190), (70, 95, 105), "glass"),
            "warehouse_environment": ((132, 146, 150), (62, 72, 76), "concrete"),
            "outdoor_field_environment": ((165, 155, 128), (87, 80, 60), "outdoor"),
            "rural_business_environment": ((174, 128, 84), (84, 56, 35), "rough_wood"),
            # Additional environments sampled by diversity_sampler
            "small_shop_environment": ((210, 195, 168), (120, 100, 80), "shop_counter"),
            "corporate_office_environment": (
                (235, 235, 240),
                (160, 165, 175),
                "office_desk",
            ),
            "monsoon_effect": ((140, 160, 170), (70, 90, 105), "wet_surface"),
            "extreme_heat_effect": ((230, 210, 170), (140, 110, 60), "sun_baked"),
        }
        selected = next((tag for tag in tags if tag in palettes), None)
        palette = palettes[selected] if selected else self.rng.choice(list(palettes.values()))
        base, accent, texture_name = palette
        arr = np.zeros((self.scene_h, self.scene_w, 3), dtype=np.float32)
        arr[:] = np.array(base, dtype=np.float32)
        noise = np.random.default_rng(self.rng.randint(0, 2**31 - 1)).normal(0, self.rng.uniform(4, 18), arr.shape)
        arr += noise

        if kind == "perlin" or texture_name in ("wood", "fabric"):
            x = np.linspace(0, self.rng.uniform(12, 32), self.scene_w)
            y = np.linspace(0, self.rng.uniform(8, 20), self.scene_h)
            xx, yy = np.meshgrid(x, y)
            wave = np.sin(xx + np.sin(yy * 0.7) * 1.8) * self.rng.uniform(5, 18)
            arr += wave[:, :, None]

        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGB")
        draw = ImageDraw.Draw(img, "RGBA")
        if "transparent_surface" in tags:
            draw = ImageDraw.Draw(img, "RGBA")
            for x in range(-100, self.scene_w, 90):
                draw.line(
                    [(x, 0), (x + self.scene_h, self.scene_h)],
                    fill=(255, 255, 255, 42),
                    width=3,
                )
        if self.rng.random() < 0.45 or "cluttered_environment" in tags:
            self._draw_clutter(draw, accent)
        return img

    def _draw_clutter(self, draw: ImageDraw.ImageDraw, accent: Tuple[int, int, int]) -> None:
        for _ in range(self.rng.randint(2, 8)):
            x = self.rng.randint(-80, self.scene_w - 80)
            y = self.rng.randint(-80, self.scene_h - 80)
            w = self.rng.randint(50, 220)
            h = self.rng.randint(12, 160)
            color = tuple(int(c + self.rng.randint(-20, 25)) for c in accent)
            alpha = self.rng.randint(35, 100)
            draw.rounded_rectangle([x, y, x + w, y + h], radius=4, fill=color + (alpha,))

    def _add_distractor_document(self, bg: Image.Image, overlap: bool = False) -> Dict[str, Any]:
        doc_w = self.rng.randint(260, 520)
        doc_h = int(doc_w * self.rng.uniform(1.15, 1.55))
        sheet = Image.new("RGBA", (doc_w, doc_h), (248, 247, 242, 230))
        d = ImageDraw.Draw(sheet, "RGBA")
        for row in range(self.rng.randint(7, 18)):
            y = 28 + row * self.rng.randint(16, 24)
            x = self.rng.randint(18, 42)
            d.rectangle(
                [x, y, x + self.rng.randint(80, doc_w - 50), y + 3],
                fill=(60, 60, 60, self.rng.randint(40, 90)),
            )
        angle = self.rng.uniform(-18, 18)
        sheet = sheet.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
        if overlap:
            x = self.rng.randint(self.scene_w // 4, self.scene_w // 2)
            y = self.rng.randint(self.scene_h // 4, self.scene_h // 2)
        else:
            x = self.rng.randint(-60, self.scene_w - min(80, sheet.width))
            y = self.rng.randint(-60, self.scene_h - min(80, sheet.height))
        shadow = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
        smask = sheet.getchannel("A").filter(ImageFilter.GaussianBlur(radius=12))
        shadow.paste((0, 0, 0, 70), (0, 0), smask)
        self._alpha_composite_clipped(bg, shadow, x + 10, y + 12)
        self._alpha_composite_clipped(bg, sheet, x, y)
        return {
            "type": "synthetic_adjacent_document",
            "bbox": [x, y, x + sheet.width, y + sheet.height],
            "overlap": overlap,
        }

    def _add_folder_layer(self, bg: Image.Image) -> None:
        d = ImageDraw.Draw(bg, "RGBA")
        color = self.rng.choice([(232, 214, 145, 120), (180, 205, 230, 115), (230, 230, 230, 120)])
        y = self.rng.randint(40, 180)
        d.rounded_rectangle(
            [60, y, self.scene_w - 80, self.scene_h - 80],
            radius=8,
            fill=color,
            outline=(120, 120, 90, 90),
        )
        d.rectangle([90, y - 28, 360, y + 8], fill=color, outline=(120, 120, 90, 90))

    def _paste_shadow(self, bg: Image.Image, mask: Image.Image, x: int, y: int) -> None:
        shadow = Image.new("RGBA", mask.size, (0, 0, 0, 0))
        blur = mask.filter(ImageFilter.GaussianBlur(radius=self.rng.uniform(10, 24)))
        shadow_alpha = blur.point(lambda p: int(p * self.rng.uniform(0.25, 0.48)))
        shadow.paste((0, 0, 0, 255), (0, 0), shadow_alpha)
        self._alpha_composite_clipped(
            bg,
            shadow,
            x + self.rng.randint(8, 22),
            y + self.rng.randint(10, 28),
        )

    @staticmethod
    def _alpha_composite_clipped(base: Image.Image, layer: Image.Image, x: int, y: int) -> None:
        """Alpha-composite layer while safely handling negative/off-frame positions."""
        left = max(0, x)
        top = max(0, y)
        right = min(base.width, x + layer.width)
        bottom = min(base.height, y + layer.height)
        if right <= left or bottom <= top:
            return
        src_left = left - x
        src_top = top - y
        crop = layer.crop((src_left, src_top, src_left + (right - left), src_top + (bottom - top)))
        base.alpha_composite(crop, (left, top))
