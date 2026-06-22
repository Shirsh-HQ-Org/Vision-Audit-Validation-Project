"""
template_renderer.py
────────────────────
Renders a ContentPackage into a clean, high-quality document image using
Pillow (PIL).  Supports 12+ visual template styles per document type.
No external browser or WeasyPrint required.

Architecture:
  TemplateRenderer.render(pkg) → PIL.Image (RGB, 150 DPI equivalent)
    └─ _select_template(doc_type, variant) → TemplateSpec
    └─ _draw_document(image, pkg, spec) → draws all content
"""

from __future__ import annotations

import math
import random
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from pipeline.content_generator import ContentPackage
from pipeline.tracer import get_current_tracer

# ── Font loading (fall back to default if file not found) ─────────────────────

# Indic font paths for different scripts
INDIC_FONTS = {
    "devanagari": [
        "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ],
    "kannada": [
        "/usr/share/fonts/truetype/lohit-kannada/Lohit-Kannada.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf",
    ],
    "tamil": [
        "/usr/share/fonts/truetype/lohit-tamil/Lohit-Tamil.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
    ],
    "telugu": [
        "/usr/share/fonts/truetype/lohit-telugu/Lohit-Telugu.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
    ],
    "gujarati": [
        "/usr/share/fonts/truetype/lohit-gujarati/Lohit-Gujarati.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansGujarati-Regular.ttf",
    ],
    "punjabi": [
        "/usr/share/fonts/truetype/lohit-punjabi/Lohit-Punjabi.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansGurmukhi-Regular.ttf",
    ],
    "arabic": [
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ],
}

LOCALE_TO_SCRIPT = {
    "hindi_mixed": "devanagari",
    "marathi_mixed": "devanagari",
    "kannada_mixed": "kannada",
    "tamil_mixed": "tamil",
    "telugu_mixed": "telugu",
    "gujarati_mixed": "gujarati",
    "punjabi_mixed": "punjabi",
    "urdu_mixed": "arabic",
}


def _load_font(size: int, bold: bool = False, locale: str = "english_only") -> ImageFont.ImageFont:
    """Try to load a system font; fall back to PIL default. Supports Indic scripts."""
    # For Indic locales, try script-specific fonts first
    script = LOCALE_TO_SCRIPT.get(locale)
    if script and script in INDIC_FONTS:
        for path in INDIC_FONTS[script]:
            if Path(path).exists():
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    pass

    # Standard Latin fonts
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        # Noto Sans as fallback (has good Unicode coverage)
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


# ── Color palette library ─────────────────────────────────────────────────────

PALETTES = [
    # (header_bg, header_text, accent, border, body_bg)
    ("#1a237e", "#ffffff", "#3949ab", "#c5cae9", "#f8f9ff"),  # deep blue
    ("#b71c1c", "#ffffff", "#e53935", "#ffcdd2", "#fff8f8"),  # red
    ("#1b5e20", "#ffffff", "#388e3c", "#c8e6c9", "#f8fff8"),  # green
    ("#37474f", "#ffffff", "#607d8b", "#eceff1", "#f9fafb"),  # slate grey
    ("#4a148c", "#ffffff", "#7b1fa2", "#e1bee7", "#fdf8ff"),  # purple
    ("#e65100", "#ffffff", "#f4511e", "#ffe0b2", "#fff8f0"),  # orange
    ("#006064", "#ffffff", "#00838f", "#b2ebf2", "#f0fdff"),  # teal
    ("#880e4f", "#ffffff", "#c2185b", "#fce4ec", "#fff5f8"),  # pink
    ("#212121", "#ffffff", "#424242", "#eeeeee", "#fafafa"),  # neutral dark
    ("#004d40", "#ffffff", "#00695c", "#b2dfdb", "#f0f8f7"),  # emerald
    ("#0277bd", "#ffffff", "#0288d1", "#b3e5fc", "#f0f8ff"),  # sky blue
    ("#f57f17", "#ffffff", "#f9a825", "#fff9c4", "#fffdf0"),  # amber
    # Additional palettes for more variety
    ("#263238", "#eceff1", "#455a64", "#90a4ae", "#fafafa"),  # blue grey
    ("#3e2723", "#ffffff", "#5d4037", "#d7ccc8", "#efebe9"),  # brown
    ("#01579b", "#ffffff", "#0277bd", "#81d4fa", "#e1f5fe"),  # light blue
    ("#311b92", "#ffffff", "#512da8", "#b39ddb", "#ede7f6"),  # deep purple
    ("#1a1a2e", "#ffffff", "#16213e", "#0f3460", "#e8e8e8"),  # midnight
    ("#2d3436", "#ffffff", "#636e72", "#b2bec3", "#ffffff"),  # concrete
    ("#192a56", "#ffffff", "#273c75", "#7f8fa6", "#f5f6fa"),  # navy
    ("#2c3e50", "#ffffff", "#34495e", "#95a5a6", "#ecf0f1"),  # wet asphalt
]


@dataclass
class TemplateSpec:
    palette_idx: int
    logo_text: str  # company logo text (first char as icon)
    show_logo_box: bool
    table_style: str  # "full_border" | "row_stripe" | "minimal" | "header_only"
    header_layout: str  # "left" | "centered" | "two_column"
    footer_style: str  # "standard" | "bank_detail" | "minimal"
    watermark: str | None  # None | "PAID" | "CANCELLED" | "DRAFT" | "COPY"
    font_size_base: int  # 11–15
    line_height_mult: float  # 1.1–1.6


# ── Main renderer ─────────────────────────────────────────────────────────────


class TemplateRenderer:
    """Renders ContentPackage → PIL.Image using parameterised templates.

    Supports multiple rendering backends:
    - "pil": Pure PIL-based rendering (default)
    - "weasyprint": Production-grade HTML/CSS rendering via WeasyPrint
    """

    # Page dimensions (A4 at 150 DPI)
    PAGE_W = 1240
    PAGE_H = 1754
    MARGIN = 60

    def __init__(self, cfg: dict[str, Any], seed: int = 0):
        self.cfg = cfg
        self.rng = random.Random(seed)
        self._font_cache: dict[tuple[int, bool, str], ImageFont.ImageFont] = {}
        self._current_locale: str = "english_only"

        # Check renderer type from config
        self._renderer_type = cfg.get("rendering", {}).get("renderer", "pil")
        self._weasyprint_renderer = None

        if self._renderer_type == "weasyprint":
            try:
                from pipeline.weasyprint_renderer import WeasyPrintRenderer

                self._weasyprint_renderer = WeasyPrintRenderer(cfg, seed)
            except ImportError as e:
                print(f"Warning: WeasyPrint not available ({e}), falling back to PIL")
                self._renderer_type = "pil"

    def _font(self, size: int, bold: bool = False) -> ImageFont.ImageFont:
        key = (size, bold, self._current_locale)
        if key not in self._font_cache:
            self._font_cache[key] = _load_font(size, bold, self._current_locale)
        return self._font_cache[key]

    def _trace(self, effect_name: str, params: dict) -> None:
        """Log a rendering event to the tracer if available."""
        tracer = get_current_tracer()
        if tracer is None:
            return
        tracer.log(
            function=effect_name,
            parameters=params,
            module="template_renderer",
            result="applied",
        )

    def render(self, pkg: ContentPackage) -> Image.Image:
        # Use WeasyPrint if configured and available
        if self._renderer_type == "weasyprint" and self._weasyprint_renderer:
            self._trace("render_start", {"backend": "weasyprint", "doc_type": pkg.doc_type})
            return self._weasyprint_renderer.render(pkg)

        # Fall back to PIL rendering
        self._current_locale = pkg.locale
        spec = self._select_template(pkg)

        self._trace(
            "render_start",
            {
                "backend": "pil",
                "doc_type": pkg.doc_type,
                "locale": pkg.locale,
                "template_variant": pkg.template_variant,
                "palette_idx": spec.palette_idx,
                "table_style": spec.table_style,
                "header_layout": spec.header_layout,
                "footer_style": spec.footer_style,
                "watermark": spec.watermark,
                "font_size_base": spec.font_size_base,
            },
        )

        img = Image.new("RGB", (self.PAGE_W, self.PAGE_H), "white")
        draw = ImageDraw.Draw(img)
        palette = PALETTES[spec.palette_idx % len(PALETTES)]
        _y = self._draw_document(img, draw, pkg, spec, palette)
        self._draw_diversity_overlays(img, draw, pkg, spec, palette)
        if spec.watermark:
            self._draw_watermark(img, spec.watermark, palette[0])
            self._trace("draw_watermark", {"text": spec.watermark})

        self._trace("render_complete", {"image_size": img.size})
        return img

    # ── Template selection ────────────────────────────────────────────────────

    def _select_template(self, pkg: ContentPackage) -> TemplateSpec:
        v = pkg.template_variant
        table_styles = ["full_border", "row_stripe", "minimal", "header_only"]
        header_layouts = ["two_column", "left", "centered"]
        footer_styles = ["bank_detail", "standard", "minimal"]

        watermark = None
        status = pkg.doc_fields.get("doc_status", "")
        if "CANCELLED" in status:
            watermark = "CANCELLED"
        elif "DRAFT" in status or "PROFORMA" in status:
            watermark = "DRAFT"
        elif "PAID" in pkg.doc_fields.get("payment_mode", ""):
            watermark = "PAID"
        elif self.rng.random() < 0.05:
            watermark = self.rng.choice(["ORIGINAL", "COPY", "DUPLICATE"])

        return TemplateSpec(
            palette_idx=v % len(PALETTES),
            logo_text=pkg.vendor_record["name"][:2].upper() if pkg.vendor_record else "AC",
            show_logo_box=(v % 3 != 0),
            table_style=table_styles[v % len(table_styles)],
            header_layout=header_layouts[v % len(header_layouts)],
            footer_style=footer_styles[v % len(footer_styles)],
            watermark=watermark,
            font_size_base=11 + (v % 5),
            line_height_mult=1.1 + (v % 5) * 0.1,
        )

    # ── Core drawing ──────────────────────────────────────────────────────────

    def _draw_document(
        self,
        img: Image.Image,
        draw: ImageDraw.Draw,
        pkg: ContentPackage,
        spec: TemplateSpec,
        palette: tuple,
    ) -> int:
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        _fs = spec.font_size_base
        M = self.MARGIN

        # Fill body background
        draw.rectangle(
            [M, M, self.PAGE_W - M, self.PAGE_H - M],
            fill=body_bg,
            outline=border_col,
            width=2,
        )

        y = M

        # ── Header band ───────────────────────────────────────────────────────
        y = self._draw_header(draw, pkg, spec, palette, y)

        # ── Document title ────────────────────────────────────────────────────
        y = self._draw_title_band(draw, pkg, spec, palette, y)

        # ── Vendor / buyer block ──────────────────────────────────────────────
        y = self._draw_party_block(draw, pkg, spec, palette, y)

        # ── Domain / regulatory / lifecycle fields ───────────────────────────
        y = self._draw_extra_fields(draw, pkg, spec, palette, y)

        # ── Line items table ──────────────────────────────────────────────────
        y = self._draw_line_items(draw, pkg, spec, palette, y)

        # ── Summary / totals ──────────────────────────────────────────────────
        y = self._draw_totals(draw, pkg, spec, palette, y)

        # ── Footer ────────────────────────────────────────────────────────────
        self._draw_footer(draw, pkg, spec, palette)

        return y

    def _draw_header(self, draw, pkg, spec, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = spec.font_size_base

        hdr_h = 90
        draw.rectangle([M, y, W - M, y + hdr_h], fill=hdr_bg)

        # Logo box
        if spec.show_logo_box:
            draw.rectangle(
                [M + 10, y + 10, M + 70, y + hdr_h - 10],
                fill=accent,
                outline="white",
                width=2,
            )
            draw.text(
                (M + 25, y + 28),
                spec.logo_text,
                font=self._font(fs + 10, True),
                fill="white",
            )

        # Company name
        company = pkg.vendor_record["name"] if pkg.vendor_record else "Company Name"
        x_name = M + 85 if spec.show_logo_box else M + 20
        draw.text((x_name, y + 12), company[:40], font=self._font(fs + 6, True), fill=hdr_txt)

        if pkg.vendor_record:
            draw.text(
                (x_name, y + 38),
                pkg.vendor_record.get("address", "")[:60],
                font=self._font(fs - 1),
                fill=hdr_txt,
            )
            gstin_line = f"GSTIN: {pkg.vendor_record.get('gstin', '')}"
            draw.text((x_name, y + 56), gstin_line, font=self._font(fs - 1), fill=hdr_txt)

        # IRN (if present)
        if pkg.irn:
            draw.text(
                (M + 10, y + hdr_h + 6),
                f"IRN: {pkg.irn[:30]}...",
                font=self._font(fs - 2),
                fill=accent,
            )
            return y + hdr_h + 22
        return y + hdr_h + 10

    def _draw_title_band(self, draw, pkg, spec, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = spec.font_size_base

        status = pkg.doc_fields.get("doc_status", "TAX INVOICE")
        band_h = 32
        draw.rectangle([M, y, W - M, y + band_h], fill=accent)
        draw.text((W // 2 - 120, y + 7), status, font=self._font(fs + 4, True), fill="white")

        # Invoice / Doc number and date on right
        doc_no = pkg.doc_fields.get(
            "invoice_number",
            pkg.doc_fields.get(
                "po_number",
                pkg.doc_fields.get("grn_number", pkg.doc_fields.get("receipt_number", "")),
            ),
        )
        doc_date = pkg.doc_fields.get(
            "invoice_date",
            pkg.doc_fields.get("po_date", pkg.doc_fields.get("grn_date", "")),
        )
        if doc_no:
            draw.text(
                (W - M - 250, y + 4),
                f"No: {doc_no}",
                font=self._font(fs, True),
                fill="white",
            )
        if doc_date:
            draw.text(
                (W - M - 250, y + 18),
                f"Date: {doc_date}",
                font=self._font(fs),
                fill="white",
            )

        return y + band_h + 10

    def _draw_party_block(self, draw, pkg, spec, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = spec.font_size_base
        labels = pkg.field_labels

        col_w = (W - 2 * M - 10) // 2
        y_start = y

        def _box(x, y_b, w, rows):
            """Draw a labelled info box."""
            draw.rectangle(
                [x, y_b, x + w, y_b + len(rows) * (fs + 6) + 14],
                outline=border_col,
                width=1,
            )
            draw.rectangle([x, y_b, x + w, y_b + fs + 8], fill=accent + "44")
            cy = y_b + 4
            for i, (lbl, val) in enumerate(rows):
                if i == 0:
                    draw.text((x + 6, cy), lbl, font=self._font(fs, True), fill=hdr_bg)
                else:
                    draw.text((x + 6, cy), f"{lbl}: ", font=self._font(fs - 1), fill="#444444")
                    draw.text(
                        (x + 90, cy),
                        str(val)[:35],
                        font=self._font(fs - 1),
                        fill="#111111",
                    )
                cy += fs + 6
            return y_b + len(rows) * (fs + 6) + 14

        # Left: Bill From
        from_rows: list[tuple[str, str]] = [(labels.get("vendor", "Bill From"), "")]
        if pkg.vendor_record:
            from_rows += [
                ("Name", pkg.vendor_record["name"][:30]),
                ("Address", pkg.vendor_record["address"][:35]),
                ("GSTIN", pkg.vendor_record.get("gstin", "")),
                ("PAN", pkg.vendor_record.get("pan", "")),
            ]
        y_left = _box(M, y_start, col_w, from_rows)

        # Right: Bill To
        to_rows: list[tuple[str, str]] = [(labels.get("bill_to", "Bill To"), "")]
        buyer_name = pkg.doc_fields.get("buyer_name", "")
        buyer_addr = pkg.doc_fields.get("buyer_address", "")
        buyer_gstin = pkg.doc_fields.get("buyer_gstin", "")
        if buyer_name:
            to_rows += [
                ("Name", buyer_name[:30]),
                ("Address", buyer_addr[:35]),
                ("GSTIN", buyer_gstin),
            ]

        po_ref = pkg.doc_fields.get("po_reference", "")
        if po_ref:
            to_rows.append(("PO Ref.", po_ref))
        y_right = _box(M + col_w + 10, y_start, col_w, to_rows)

        return max(y_left, y_right) + 12

    def _draw_line_items(self, draw, pkg, spec, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = spec.font_size_base
        items = pkg.line_items
        if not items:
            return y

        # Get layout tags for table structure variations
        layout_tags = set(pkg.diversity_profile.get("layout_tags", []))
        has_merged_cells = "merged_cells" in layout_tags
        has_multi_row_headers = "multi_row_headers" in layout_tags
        has_irregular_cells = "irregular_cells" in layout_tags

        # Determine columns by doc type
        doc_type = pkg.doc_type
        if doc_type in (
            "tax_invoice",
            "proforma_invoice",
            "credit_note",
            "debit_note",
            "recurring_invoice",
            "self_billing_invoice",
            "purchase_order",
            "blanket_po",
            "amended_po",
        ):
            cols = [
                ("#", 30),
                ("Description", 280),
                ("HSN", 70),
                ("Qty", 60),
                ("Unit", 50),
                ("Price", 90),
                ("Taxable", 100),
                ("GST%", 50),
                ("CGST", 80),
                ("SGST", 80),
                ("IGST", 80),
                ("Total", 100),
            ]
        elif doc_type == "bank_statement":
            cols = [
                ("Date", 100),
                ("Description", 300),
                ("Ref", 130),
                ("Debit", 100),
                ("Credit", 100),
                ("Balance", 110),
            ]
        elif doc_type in ("salary_slip",):
            # Salary slip has earnings / deductions side-by-side
            return self._draw_salary_table(draw, pkg, palette, y)
        elif doc_type in (
            "grn",
            "delivery_challan",
            "e_way_bill",
            "airway_bill",
            "bill_of_lading",
        ):
            cols = [
                ("#", 30),
                ("Description", 300),
                ("Unit", 60),
                ("Ordered Qty", 110),
                ("Received Qty", 120),
            ]
        else:
            cols = [
                ("#", 30),
                ("Description", 350),
                ("Qty", 80),
                ("Unit", 60),
                ("Amount", 120),
            ]

        # Table header
        row_h = fs + 10
        hdr_h = row_h + 4
        cat_h = 0  # Category header height (for multi-row headers)

        # Multi-row headers: add category row above main header
        if has_multi_row_headers and doc_type in ("tax_invoice", "proforma_invoice", "credit_note", "purchase_order"):
            cat_h = hdr_h - 2
            draw.rectangle([M, y, W - M, y + cat_h], fill=hdr_bg)
            # Draw category groupings
            cx = M
            categories = [
                ("Item Details", 360),  # Description + HSN
                ("Quantity", 170),  # Qty + Unit + Price
                ("Tax Components", 290),  # Taxable + GST% + CGST + SGST + IGST
                ("Total", 100),
            ]
            for cat_name, cat_w in categories:
                draw.text((cx + 4, y + 2), cat_name, font=self._font(fs - 2, True), fill="white")
                draw.line([(cx, y), (cx, y + cat_h)], fill="white", width=1)
                cx += cat_w
            y += cat_h

        cx = M
        draw.rectangle([M, y, W - M, y + hdr_h], fill=hdr_bg)
        for col_name, col_w in cols:
            draw.text((cx + 4, y + 5), col_name, font=self._font(fs - 1, True), fill="white")
            cx += col_w

        y += hdr_h
        table_start_y = (
            y - hdr_h - (cat_h if has_multi_row_headers and doc_type in ("tax_invoice", "proforma_invoice", "credit_note", "purchase_order") else 0)
        )

        # Rows
        max_rows_on_page = min(len(items), (self.PAGE_H - y - 250) // row_h)
        merged_desc_until = -1  # Track merged description cell spanning rows

        for idx, item in enumerate(items[:max_rows_on_page]):
            # Row background
            row_bg = "#f0f4ff" if (idx % 2 == 0 and spec.table_style == "row_stripe") else "white"

            # Irregular cells: occasionally use slightly different row height
            actual_row_h = row_h
            if has_irregular_cells and self.rng.random() < 0.15:
                actual_row_h = row_h + self.rng.randint(-2, 4)

            draw.rectangle([M, y, W - M, y + actual_row_h], fill=row_bg)

            cx = M
            skip_desc_draw = False

            # Merged cells: merge Description across rows for same category items
            if has_merged_cells and idx > 0 and idx < len(items) - 1:
                prev_item = items[idx - 1] if idx > 0 else None
                if prev_item and item.get("category") == prev_item.get("category"):
                    if merged_desc_until == -1:
                        merged_desc_until = idx + self.rng.randint(1, 2)
                if merged_desc_until > idx:
                    skip_desc_draw = True
                elif merged_desc_until == idx:
                    merged_desc_until = -1

            for col_name, col_w in cols:
                # Skip drawing description if merged from above
                if skip_desc_draw and col_name == "Description":
                    cx += col_w
                    continue

                val = self._get_col_val(item, col_name, pkg.doc_type)
                draw.text(
                    (cx + 4, y + 3),
                    str(val)[:18],
                    font=self._font(fs - 1),
                    fill="#111111",
                )
                if spec.table_style in ("full_border", "header_only"):
                    # Irregular cells: occasionally skip border lines
                    if not (has_irregular_cells and self.rng.random() < 0.08):
                        draw.line([(cx, y), (cx, y + actual_row_h)], fill=border_col, width=1)
                cx += col_w

            if spec.table_style in ("full_border", "row_stripe"):
                # Irregular cells: occasionally use dashed/lighter borders
                border_width = 1 if not (has_irregular_cells and self.rng.random() < 0.1) else 0
                if border_width > 0:
                    draw.line([(M, y + actual_row_h), (W - M, y + actual_row_h)], fill=border_col, width=border_width)
            y += actual_row_h

        # Table border
        draw.rectangle(
            [M, table_start_y, W - M, y],
            outline=border_col,
            width=1,
        )

        if len(items) > max_rows_on_page:
            draw.text(
                (M + 10, y + 4),
                f"... {len(items) - max_rows_on_page} more items continued on next page",
                font=self._font(fs - 2),
                fill="#666666",
            )
            y += row_h

        return y + 10

    def _draw_extra_fields(self, draw, pkg, spec, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = spec.font_size_base
        tags = set(pkg.diversity_profile.get("all_tags", []))
        suppress = {
            "subtotal",
            "total_cgst",
            "total_sgst",
            "total_igst",
            "total_tax",
            "tds_amount",
            "advance_paid",
            "round_off",
            "grand_total",
            "net_payable",
            "amount_in_words",
            "vendor_name",
            "vendor_address",
            "vendor_gstin",
            "vendor_pan",
            "buyer_name",
            "buyer_address",
            "buyer_gstin",
            "doc_status",
            "bank_account",
            "bank_ifsc",
            "payment_terms",
            "po_reference",
        }
        extra = [(k, v) for k, v in pkg.doc_fields.items() if k not in suppress and not isinstance(v, (dict, list)) and v not in ("", None)]
        if not extra:
            return y
        max_items = 12 if "two_column_body" in tags else 8
        extra = extra[:max_items]
        if "box_form_grid" in tags or pkg.doc_type in {
            "petty_cash_voucher",
            "expense_claim",
        }:
            row_h = fs + 13
            col_w = (W - 2 * M) // 3
            rows = math.ceil(len(extra) / 3)
            draw.rectangle([M, y, W - M, y + rows * row_h], outline=border_col, width=1)
            for i, (key, val) in enumerate(extra):
                c = i % 3
                r = i // 3
                x0 = M + c * col_w
                y0 = y + r * row_h
                draw.rectangle([x0, y0, x0 + col_w, y0 + row_h], outline=border_col, width=1)
                draw.text(
                    (x0 + 5, y0 + 3),
                    key.replace("_", " ").title()[:18],
                    font=self._font(fs - 3, True),
                    fill=accent,
                )
                draw.text(
                    (x0 + 5, y0 + fs + 1),
                    str(val)[:24],
                    font=self._font(fs - 2),
                    fill="#111",
                )
            return y + rows * row_h + 10

        if "two_column_body" in tags:
            col_w = (W - 2 * M - 16) // 2
            for i, (key, val) in enumerate(extra):
                x = M if i % 2 == 0 else M + col_w + 16
                yy = y + (i // 2) * (fs + 8)
                draw.text(
                    (x, yy),
                    f"{key.replace('_', ' ').title()}: {str(val)[:34]}",
                    font=self._font(fs - 1),
                    fill="#222",
                )
            return y + math.ceil(len(extra) / 2) * (fs + 8) + 10

        for key, val in extra:
            draw.text(
                (M + 10, y),
                f"{key.replace('_', ' ').title()}: {str(val)[:80]}",
                font=self._font(fs - 1),
                fill="#222",
            )
            y += fs + 7
        return y + 8

    def _get_col_val(self, item: dict, col_name: str, doc_type: str) -> str:
        mapping = {
            "#": "line_no",
            "Description": "description",
            "HSN": "hsn_code",
            "Qty": "qty",
            "Unit": "unit",
            "Price": "unit_price",
            "Taxable": "taxable_amount",
            "GST%": "gst_rate",
            "CGST": "cgst",
            "SGST": "sgst",
            "IGST": "igst",
            "Total": "total",
            "Date": "txn_date",
            "Ref": "ref_number",
            "Debit": "debit",
            "Credit": "credit",
            "Balance": "balance",
            "Ordered Qty": "ordered_qty",
            "Received Qty": "received_qty",
            "Amount": "total",
        }
        key = mapping.get(col_name, col_name.lower())
        val = item.get(key, "")
        if isinstance(val, float):
            val = f"{val:,.2f}"
        return str(val)

    def _draw_salary_table(self, draw, pkg, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = 12
        f = pkg.doc_fields

        # Employee info
        info = [
            ("Employee", f.get("employee_name", "")),
            ("ID", f.get("employee_id", "")),
            ("Designation", f.get("designation", "")),
            ("Month", f.get("month_year", "")),
        ]
        for lbl, val in info:
            draw.text((M + 10, y), f"{lbl}: {val}", font=self._font(fs), fill="#111")
            y += fs + 6
        y += 10

        # Two-column earnings / deductions
        col_w = (W - 2 * M - 10) // 2
        earnings = [
            ("Basic Salary", f.get("basic", 0)),
            ("HRA", f.get("hra", 0)),
            ("DA", f.get("da", 0)),
            ("Special Allowance", f.get("special_allowance", 0)),
            ("Gross", f.get("gross_salary", 0)),
        ]
        deductions = [
            ("Provident Fund", f.get("pf", 0)),
            ("ESI", f.get("esi", 0)),
            ("TDS", f.get("tds", 0)),
            ("Total Deductions", f.get("total_deductions", 0)),
        ]

        y_e = y
        for i, (lbl, val) in enumerate(earnings):
            bg = "#e8f5e9" if i % 2 == 0 else "white"
            draw.rectangle([M, y_e, M + col_w, y_e + fs + 6], fill=bg)
            draw.text((M + 6, y_e + 2), lbl, font=self._font(fs - 1), fill="#333")
            draw.text(
                (M + col_w - 80, y_e + 2),
                f"₹{val:,.2f}",
                font=self._font(fs - 1, True),
                fill="#111",
            )
            y_e += fs + 6

        y_d = y
        for i, (lbl, val) in enumerate(deductions):
            bg = "#fce4ec" if i % 2 == 0 else "white"
            draw.rectangle([M + col_w + 10, y_d, W - M, y_d + fs + 6], fill=bg)
            draw.text((M + col_w + 16, y_d + 2), lbl, font=self._font(fs - 1), fill="#333")
            draw.text(
                (W - M - 80, y_d + 2),
                f"₹{val:,.2f}",
                font=self._font(fs - 1, True),
                fill="#c62828",
            )
            y_d += fs + 6

        y = max(y_e, y_d) + 10
        net = f.get("net_salary", 0)
        draw.rectangle([M, y, W - M, y + fs + 12], fill=hdr_bg)
        draw.text(
            (M + 20, y + 5),
            f"Net Pay: ₹{net:,.2f}",
            font=self._font(fs + 2, True),
            fill="white",
        )
        return y + fs + 22

    def _draw_totals(self, draw, pkg, spec, palette, y):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        fs = spec.font_size_base
        f = pkg.doc_fields

        # Pull totals from doc_fields
        totals_rows = []
        for key, label in [
            ("subtotal", "Sub Total"),
            ("total_cgst", "CGST"),
            ("total_sgst", "SGST"),
            ("total_igst", "IGST"),
            ("total_tax", "Total Tax"),
            ("tds_amount", "TDS Deducted"),
            ("advance_paid", "Advance Paid"),
            ("round_off", "Round Off"),
            ("grand_total", "Grand Total"),
            ("net_payable", "Net Payable"),
        ]:
            if key in f and f[key] not in (None, "", 0, 0.0):
                totals_rows.append((label, f[key]))

        # Fallback for receipts
        if not totals_rows:
            for key, label in [
                ("subtotal", "Sub Total"),
                ("tax", "Tax/GST"),
                ("delivery_charge", "Delivery"),
                ("grand_total", "Total"),
                ("discount", "Discount"),
            ]:
                if key in f and f[key] not in (None, "", 0, 0.0):
                    totals_rows.append((label, f[key]))

        if not totals_rows:
            return y

        box_w = 280
        box_x = W - M - box_w
        row_h = fs + 8

        draw.rectangle(
            [box_x, y, W - M, y + len(totals_rows) * row_h + 4],
            outline=border_col,
            width=1,
        )

        for i, (label, val) in enumerate(totals_rows):
            is_total = "Total" in label or "Payable" in label
            bg = hdr_bg if is_total else ("white" if i % 2 == 0 else body_bg)
            txt_color = "white" if is_total else "#111111"
            draw.rectangle([box_x, y, W - M, y + row_h], fill=bg)
            draw.text(
                (box_x + 8, y + 3),
                label,
                font=self._font(fs - 1, is_total),
                fill=txt_color,
            )
            val_str = f"₹{val:,.2f}" if isinstance(val, (int, float)) else str(val)
            draw.text(
                (box_x + box_w - 100, y + 3),
                val_str,
                font=self._font(fs - 1, is_total),
                fill=txt_color,
            )
            y += row_h

        y += 8

        # Amount in words
        if pkg.amount_in_words:
            wrapped = textwrap.fill(pkg.amount_in_words, width=60)
            draw.text(
                (M + 10, y),
                "Amount in words:",
                font=self._font(fs - 1, True),
                fill="#444",
            )
            y += fs + 4
            for line in wrapped.split("\n"):
                draw.text((M + 10, y), line, font=self._font(fs - 1), fill="#333")
                y += fs + 4

        return y + 10

    def _draw_footer(self, draw, pkg, spec, palette):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        M = self.MARGIN
        W = self.PAGE_W
        H = self.PAGE_H
        fs = spec.font_size_base

        footer_y = H - M - 80

        # Bank details
        if spec.footer_style == "bank_detail" and pkg.vendor_record:
            draw.line([(M, footer_y), (W - M, footer_y)], fill=border_col, width=1)
            draw.text(
                (M + 10, footer_y + 6),
                f"Bank: {pkg.vendor_record.get('bank_ifsc', '')[:20]}  A/c: {pkg.vendor_record.get('bank_account', '')[:16]}",
                font=self._font(fs - 1),
                fill="#444444",
            )
            footer_y += fs + 10

        # Terms
        terms = pkg.doc_fields.get("payment_terms", "Net 30 days")
        draw.text(
            (M + 10, footer_y + 6),
            f"Terms: {terms}  |  Subject to Bengaluru jurisdiction",
            font=self._font(fs - 2),
            fill="#666666",
        )

        # Signature block
        sig_x = W - M - 180
        draw.line([(sig_x, H - M - 30), (W - M - 20, H - M - 30)], fill="#333333", width=1)
        draw.text(
            (sig_x + 10, H - M - 22),
            "Authorised Signature",
            font=self._font(fs - 2),
            fill="#444444",
        )

    def _draw_watermark(self, img: Image.Image, text: str, color: str) -> None:
        """Overlay a diagonal watermark text."""
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        _d = ImageDraw.Draw(overlay)
        font = self._font(130, True)
        # Parse color
        try:
            r = int(color[1:3], 16)
            g = int(color[3:5], 16)
            b = int(color[5:7], 16)
        except Exception:
            r, g, b = 100, 100, 100
        alpha = 28

        # Draw text rotated at 45°
        txt_img = Image.new("RGBA", (800, 200), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt_img)
        td.text((20, 20), text, font=font, fill=(r, g, b, alpha))
        rotated = txt_img.rotate(45, expand=True)

        cx = (img.width - rotated.width) // 2
        cy = (img.height - rotated.height) // 2
        overlay.paste(rotated, (cx, cy), rotated)

        img_rgba = img.convert("RGBA")
        combined = Image.alpha_composite(img_rgba, overlay)
        img.paste(combined.convert("RGB"))

    def _draw_diversity_overlays(self, img, draw, pkg, spec, palette):
        hdr_bg, hdr_txt, accent, border_col, body_bg = palette
        tags = set(pkg.diversity_profile.get("all_tags", []))
        M = self.MARGIN
        W = self.PAGE_W
        H = self.PAGE_H
        fs = spec.font_size_base

        if "sidebar_marginalia" in tags:
            side_x = W - M - 95
            draw.rectangle(
                [side_x, M + 150, W - M - 8, H - M - 180],
                outline=border_col,
                fill="#fffdf0",
            )
            sidebar = Image.new("RGBA", (H // 2, 34), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sidebar)
            sd.text(
                (8, 6),
                "Internal use / ledger coding / reviewer notes",
                font=self._font(fs - 1),
                fill=accent,
            )
            rotated = sidebar.rotate(90, expand=True)
            img.paste(rotated.convert("RGB"), (side_x + 20, M + 210))

        if "checkboxes_radio" in tags:
            x = M + 12
            y = H - M - 138
            options = ["Original", "Verified", "Tax paid", "Manager approved"]
            for i, option in enumerate(options):
                bx = x + i * 170
                draw.rectangle([bx, y, bx + 16, y + 16], outline=accent, width=2)
                if i == pkg.template_variant % len(options):
                    draw.line(
                        [(bx + 3, y + 8), (bx + 7, y + 13), (bx + 14, y + 3)],
                        fill=accent,
                        width=2,
                    )
                draw.text((bx + 22, y - 1), option, font=self._font(fs - 2), fill="#333")

        if "qr_code_or_hyperlink" in tags:
            qr_size = 82
            x = W - M - qr_size - 14
            y = M + 108
            cell = qr_size // 9
            draw.rectangle([x, y, x + qr_size, y + qr_size], fill="white", outline=border_col)
            local_rng = random.Random(pkg.sample_id + "qr")
            for r in range(9):
                for c in range(9):
                    if local_rng.random() < 0.42 or (r < 3 and c < 3) or (r < 3 and c > 5) or (r > 5 and c < 3):
                        draw.rectangle(
                            [
                                x + c * cell,
                                y + r * cell,
                                x + (c + 1) * cell - 1,
                                y + (r + 1) * cell - 1,
                            ],
                            fill="#111",
                        )

        if "web_portal_screenshot" in tags:
            draw.rectangle([0, 0, W, 44], fill="#e8eaed")
            draw.rounded_rectangle([70, 9, W - 110, 34], radius=10, fill="white", outline="#c9cdd3")
            draw.text(
                (88, 15),
                "https://erp.auditcorp.local/documents/view",
                font=self._font(12),
                fill="#555",
            )
            for cx, color in [(18, "#ff605c"), (38, "#ffbd44"), (58, "#00ca4e")]:
                draw.ellipse([cx - 5, 17, cx + 5, 27], fill=color)

        if "email_forward_wrapper" in tags:
            y = 44 if "web_portal_screenshot" in tags else 0
            draw.rectangle([0, y, W, y + 60], fill="#f7f7f7", outline="#d0d0d0")
            draw.text(
                (M, y + 8),
                "Fwd: Vendor document for validation",
                font=self._font(15, True),
                fill="#222",
            )
            draw.text(
                (M, y + 32),
                "From: accounts@vendor.example  To: audit@corp.example",
                font=self._font(12),
                fill="#555",
            )

        if "continued_table" in tags:
            draw.text(
                (W // 2 - 80, H - M - 55),
                "Page 1 of 2 | Continued...",
                font=self._font(fs - 1),
                fill="#555",
            )

        if "page_number_field_confusion" in tags:
            draw.text(
                (W - M - 130, M + 170),
                f"Ref/Page: {pkg.template_variant + 1}",
                font=self._font(fs + 2, True),
                fill=accent,
            )

        # Additional layout features from Extended Diversity Taxonomy PART 2
        if "annexure_attachment" in tags:
            # Draw "See Annexure" reference and a small annexure indicator
            y_ann = H - M - 100
            draw.rectangle(
                [M, y_ann, M + 280, y_ann + 45],
                outline=accent,
                fill="#fffef0",
                width=1,
            )
            draw.text(
                (M + 8, y_ann + 4),
                "See Annexure-I for detailed breakdown",
                font=self._font(fs - 2, True),
                fill=accent,
            )
            draw.text(
                (M + 8, y_ann + 22),
                f"Items: {len(pkg.line_items)} | Ref: {pkg.sample_id[:8]}",
                font=self._font(fs - 3),
                fill="#555",
            )

        if "rotated_column_headers" in tags:
            # Draw rotated text indicator in header region
            rot_x = W - M - 190
            rot_y = M + 150
            for i, text in enumerate(["Amt", "Tax", "Qty"]):
                txt_img = Image.new("RGBA", (50, 20), (0, 0, 0, 0))
                td = ImageDraw.Draw(txt_img)
                td.text((2, 2), text, font=self._font(fs - 2, True), fill=accent)
                rotated = txt_img.rotate(90, expand=True)
                img.paste(rotated, (rot_x + i * 25, rot_y), rotated)

        if "merged_header_cells" in tags:
            # Draw merged header cell indicator
            merge_y = M + 200
            draw.rectangle(
                [M + 100, merge_y, M + 350, merge_y + 30],
                outline=border_col,
                fill=hdr_bg + "22",
            )
            draw.text(
                (M + 140, merge_y + 6),
                "Tax Details (CGST+SGST)",
                font=self._font(fs - 1, True),
                fill=hdr_bg,
            )

        if "dense_multiline_cells" in tags:
            # Draw indicator for dense multi-line content
            dense_y = H // 2 + 50
            cell_h = 45
            draw.rectangle([M + 350, dense_y, M + 600, dense_y + cell_h], outline=border_col)
            for i, line in enumerate(["Line 1: Product details", "Line 2: Specifications", "Line 3: Notes"]):
                draw.text(
                    (M + 355, dense_y + 3 + i * 13),
                    line[:28],
                    font=self._font(fs - 3),
                    fill="#333",
                )

        if "non_tabular_itemization" in tags:
            # Draw non-tabular list format
            nt_y = H // 2 - 60
            for i in range(min(3, len(pkg.line_items) if pkg.line_items else 0)):
                item = pkg.line_items[i] if pkg.line_items else {}
                desc = item.get("description", f"Item {i + 1}")[:40]
                amt = item.get("total", 0)
                draw.text(
                    (M + 20, nt_y + i * 22),
                    f"• {desc}",
                    font=self._font(fs - 1),
                    fill="#222",
                )
                draw.text(
                    (W - M - 120, nt_y + i * 22),
                    f"₹{amt:,.2f}" if isinstance(amt, (int, float)) else str(amt),
                    font=self._font(fs - 1),
                    fill="#222",
                )

        if "header_footer_misplaced" in tags:
            # Draw footer content in unexpected position (header area)
            draw.text(
                (W // 2 - 100, M + 95),
                "E&OE | Subject to Terms | Print Copy",
                font=self._font(fs - 3),
                fill="#999",
            )

        if "missing_unlabelled_columns" in tags:
            # Draw column with no header label
            no_lbl_x = W - M - 100
            no_lbl_y = M + 220
            draw.rectangle([no_lbl_x, no_lbl_y, W - M - 10, no_lbl_y + 80], outline=border_col)
            for i in range(4):
                val = self.rng.randint(100, 9999)
                draw.text(
                    (no_lbl_x + 20, no_lbl_y + 5 + i * 18),
                    str(val),
                    font=self._font(fs - 1),
                    fill="#333",
                )
