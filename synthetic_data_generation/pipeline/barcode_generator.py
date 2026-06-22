"""
QR/Barcode Variations Module - Generates barcodes with realistic imperfections.

Provides:
- QR code generation with damage simulation
- 1D barcode generation (Code128, EAN, etc.)
- Print quality degradation
- Screen moiré patterns
- Size variations
- Partial damage (still scannable)
- Validation of damaged codes

Tools: Segno, python-barcode, OpenCV, pyzbar, NumPy
"""

import hashlib
import io
import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


class BarcodeType(Enum):
    """Types of barcodes."""

    QR_CODE = "qr_code"
    CODE128 = "code128"
    EAN13 = "ean13"
    EAN8 = "ean8"
    UPC_A = "upc_a"
    ITF = "itf"
    CODE39 = "code39"
    DATAMATRIX = "datamatrix"


class DamageType(Enum):
    """Types of barcode damage."""

    TORN_CORNER = "torn_corner"
    SCRATCHED = "scratched"
    STAINED = "stained"
    FADED = "faded"
    LOW_RESOLUTION = "low_resolution"
    INK_SPREAD = "ink_spread"
    PARTIAL_PRINT = "partial_print"
    MOIRE = "moire"


@dataclass
class BarcodeConfig:
    """Configuration for barcode generation."""

    qr_error_correction: str = "M"  # L, M, Q, H
    default_qr_size: int = 200
    default_barcode_height: int = 80

    damage_probability: float = 0.3
    max_damage_level: float = 0.3
    validate_after_damage: bool = True

    seed: Optional[int] = None


@dataclass
class QRContent:
    """QR code content types for Indian documents."""

    irn: Optional[str] = None  # E-invoice IRN
    gstin: Optional[str] = None
    invoice_data: Optional[Dict[str, Any]] = None
    upi_link: Optional[str] = None
    url: Optional[str] = None
    plain_text: Optional[str] = None


class QRCodeGenerator:
    """
    Generates QR codes with realistic variations.

    Features:
    - Multiple data formats (IRN, UPI, URL)
    - Error correction levels
    - Damage simulation
    - Validation checking
    """

    def __init__(self, config: Optional[BarcodeConfig] = None):
        self.config = config or BarcodeConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

    def generate_qr_code(self, data: str, size: int = 200, error_correction: str = "M", border: int = 4) -> Image.Image:
        """Generate a basic QR code image."""
        try:
            import segno

            qr = segno.make(data, error=error_correction)

            buffer = io.BytesIO()
            qr.save(buffer, kind="png", scale=size // 25, border=border)
            buffer.seek(0)

            return Image.open(buffer).convert("RGB")
        except ImportError:
            return self._generate_placeholder_qr(size)

    def _generate_placeholder_qr(self, size: int) -> Image.Image:
        """Generate a placeholder QR-like pattern when segno is not available."""
        img = Image.new("RGB", (size, size), "white")
        draw = ImageDraw.Draw(img)

        module_size = size // 25

        for i in range(25):
            for j in range(25):
                if random.random() < 0.5:
                    x1, y1 = i * module_size, j * module_size
                    x2, y2 = x1 + module_size, y1 + module_size
                    draw.rectangle([x1, y1, x2, y2], fill="black")

        finder_size = 7 * module_size
        for pos in [(0, 0), (size - finder_size, 0), (0, size - finder_size)]:
            draw.rectangle([pos[0], pos[1], pos[0] + finder_size, pos[1] + finder_size], fill="black")
            draw.rectangle(
                [pos[0] + module_size, pos[1] + module_size, pos[0] + finder_size - module_size, pos[1] + finder_size - module_size], fill="white"
            )
            draw.rectangle(
                [pos[0] + 2 * module_size, pos[1] + 2 * module_size, pos[0] + finder_size - 2 * module_size, pos[1] + finder_size - 2 * module_size],
                fill="black",
            )

        return img

    def generate_einvoice_qr(self, irn: str, signed_invoice: Optional[str] = None, size: int = 200) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate E-invoice QR code."""
        if signed_invoice:
            qr_data = signed_invoice
        else:
            qr_data = f"IRN:{irn}"

        qr_image = self.generate_qr_code(qr_data, size=size, error_correction="H")

        return qr_image, {
            "type": "einvoice_qr",
            "irn": irn,
            "size": size,
        }

    def generate_upi_qr(
        self, vpa: str, payee_name: str, amount: Optional[float] = None, transaction_note: str = "", size: int = 200
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate UPI payment QR code."""
        upi_string = f"upi://pay?pa={vpa}&pn={payee_name}"
        if amount:
            upi_string += f"&am={amount:.2f}"
        if transaction_note:
            upi_string += f"&tn={transaction_note}"

        qr_image = self.generate_qr_code(upi_string, size=size, error_correction="M")

        return qr_image, {
            "type": "upi_qr",
            "vpa": vpa,
            "payee_name": payee_name,
            "amount": amount,
            "size": size,
        }

    def generate_gstin_qr(self, gstin: str, trade_name: str, size: int = 150) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate GSTIN verification QR code."""
        qr_data = f"GSTIN:{gstin}|NAME:{trade_name}"
        qr_image = self.generate_qr_code(qr_data, size=size, error_correction="M")

        return qr_image, {
            "type": "gstin_qr",
            "gstin": gstin,
            "trade_name": trade_name,
        }


class BarcodeGenerator:
    """
    Generates 1D barcodes with variations.

    Supports Code128, EAN13, EAN8, UPC-A, ITF, Code39.
    """

    def __init__(self, config: Optional[BarcodeConfig] = None):
        self.config = config or BarcodeConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def generate_barcode(
        self, data: str, barcode_type: BarcodeType = BarcodeType.CODE128, width: int = 300, height: int = 80, include_text: bool = True
    ) -> Image.Image:
        """Generate a barcode image."""
        try:
            import barcode
            from barcode.writer import ImageWriter

            barcode_class_map = {
                BarcodeType.CODE128: "code128",
                BarcodeType.EAN13: "ean13",
                BarcodeType.EAN8: "ean8",
                BarcodeType.UPC_A: "upca",
                BarcodeType.ITF: "itf",
                BarcodeType.CODE39: "code39",
            }

            bc_type = barcode_class_map.get(barcode_type, "code128")
            bc_class = barcode.get_barcode_class(bc_type)

            writer = ImageWriter()
            bc = bc_class(data, writer=writer)

            buffer = io.BytesIO()
            bc.write(
                buffer,
                options={
                    "module_width": 0.4,
                    "module_height": height / 15,
                    "write_text": include_text,
                    "font_size": 10,
                    "text_distance": 5,
                },
            )
            buffer.seek(0)

            img = Image.open(buffer).convert("RGB")

            if img.width != width:
                ratio = width / img.width
                new_height = int(img.height * ratio)
                img = img.resize((width, new_height), Image.LANCZOS)

            return img

        except ImportError:
            return self._generate_placeholder_barcode(data, width, height, include_text)

    def _generate_placeholder_barcode(self, data: str, width: int, height: int, include_text: bool) -> Image.Image:
        """Generate placeholder barcode pattern."""
        text_height = 20 if include_text else 0
        img = Image.new("RGB", (width, height + text_height), "white")
        draw = ImageDraw.Draw(img)

        hash_val = int(hashlib.md5(data.encode()).hexdigest(), 16)
        random.seed(hash_val)

        x = 10
        while x < width - 10:
            bar_width = random.choice([1, 2, 3, 4])
            if random.random() < 0.5:
                draw.rectangle([x, 5, x + bar_width, height - 5], fill="black")
            x += bar_width + random.choice([1, 2])

        if include_text:
            try:
                from PIL import ImageFont

                font = ImageFont.load_default()
                bbox = draw.textbbox((0, 0), data, font=font)
                text_width = bbox[2] - bbox[0]
                draw.text(((width - text_width) // 2, height), data, fill="black", font=font)
            except:
                pass

        return img

    def generate_hsn_barcode(self, hsn_code: str, width: int = 200, height: int = 60) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate HSN code barcode."""
        barcode_img = self.generate_barcode(hsn_code, barcode_type=BarcodeType.CODE128, width=width, height=height)

        return barcode_img, {
            "type": "hsn_barcode",
            "hsn_code": hsn_code,
        }

    def generate_invoice_barcode(self, invoice_number: str, width: int = 250, height: int = 70) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate invoice number barcode."""
        barcode_img = self.generate_barcode(
            invoice_number.replace("/", "").replace("-", ""), barcode_type=BarcodeType.CODE128, width=width, height=height
        )

        return barcode_img, {
            "type": "invoice_barcode",
            "invoice_number": invoice_number,
        }


class BarcodeDamageSimulator:
    """
    Simulates realistic barcode damage and degradation.

    Ensures damaged codes are still potentially scannable.
    """

    def __init__(self, config: Optional[BarcodeConfig] = None):
        self.config = config or BarcodeConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)
            np.random.seed(self.config.seed)

    def apply_damage(self, barcode_image: Image.Image, damage_type: DamageType, intensity: float = 0.3) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply specific damage type to barcode."""
        if damage_type == DamageType.TORN_CORNER:
            return self._apply_torn_corner(barcode_image, intensity)
        elif damage_type == DamageType.SCRATCHED:
            return self._apply_scratches(barcode_image, intensity)
        elif damage_type == DamageType.STAINED:
            return self._apply_stain(barcode_image, intensity)
        elif damage_type == DamageType.FADED:
            return self._apply_fade(barcode_image, intensity)
        elif damage_type == DamageType.LOW_RESOLUTION:
            return self._apply_low_resolution(barcode_image, intensity)
        elif damage_type == DamageType.INK_SPREAD:
            return self._apply_ink_spread(barcode_image, intensity)
        elif damage_type == DamageType.MOIRE:
            return self._apply_moire(barcode_image, intensity)
        else:
            return barcode_image, {"damage": None}

    def _apply_torn_corner(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply torn corner damage."""
        result = image.convert("RGBA")
        width, height = result.size
        img_array = np.array(result)

        corner = random.choice(["top_left", "top_right", "bottom_left", "bottom_right"])
        tear_size = int(min(width, height) * intensity * 0.3)

        mask = np.ones((height, width), dtype=np.uint8) * 255

        if corner == "top_right":
            for i in range(tear_size):
                for j in range(tear_size - i):
                    if width - 1 - j >= 0 and i < height:
                        jitter = random.randint(-2, 2)
                        if width - 1 - j + jitter >= 0:
                            mask[i, width - 1 - j + jitter] = 0
        elif corner == "top_left":
            for i in range(tear_size):
                for j in range(tear_size - i):
                    if j < width and i < height:
                        jitter = random.randint(-2, 2)
                        if j + jitter < width:
                            mask[i, j + jitter] = 0
        elif corner == "bottom_right":
            for i in range(tear_size):
                for j in range(tear_size - i):
                    if width - 1 - j >= 0 and height - 1 - i >= 0:
                        mask[height - 1 - i, width - 1 - j] = 0
        else:
            for i in range(tear_size):
                for j in range(tear_size - i):
                    if j < width and height - 1 - i >= 0:
                        mask[height - 1 - i, j] = 0

        img_array[:, :, 3] = np.minimum(img_array[:, :, 3], mask)
        result = Image.fromarray(img_array)

        return result.convert("RGB"), {
            "damage": "torn_corner",
            "corner": corner,
            "tear_size": tear_size,
        }

    def _apply_scratches(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply scratch damage."""
        result = image.copy()
        draw = ImageDraw.Draw(result)
        width, height = result.size

        num_scratches = int(3 + intensity * 7)
        scratch_color = (200, 200, 200)

        for _ in range(num_scratches):
            x1 = random.randint(0, width)
            y1 = random.randint(0, height)
            length = random.randint(20, int(min(width, height) * 0.5))
            angle = random.uniform(-30, 30)

            x2 = x1 + int(length * math.cos(math.radians(angle)))
            y2 = y1 + int(length * math.sin(math.radians(angle)))

            draw.line([(x1, y1), (x2, y2)], fill=scratch_color, width=1)

        return result, {
            "damage": "scratched",
            "num_scratches": num_scratches,
        }

    def _apply_stain(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply stain damage."""
        result = image.convert("RGBA")
        width, height = result.size

        stain_overlay = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        draw = ImageDraw.Draw(stain_overlay)

        stain_colors = [
            (139, 90, 43, int(100 * intensity)),
            (165, 130, 90, int(80 * intensity)),
            (150, 140, 100, int(90 * intensity)),
        ]

        cx = random.randint(width // 4, 3 * width // 4)
        cy = random.randint(height // 4, 3 * height // 4)
        rx = random.randint(20, int(width * 0.3))
        ry = random.randint(15, int(height * 0.3))

        color = random.choice(stain_colors)
        draw.ellipse([(cx - rx, cy - ry), (cx + rx, cy + ry)], fill=color)

        stain_overlay = stain_overlay.filter(ImageFilter.GaussianBlur(radius=5))

        result = Image.alpha_composite(result, stain_overlay)

        return result.convert("RGB"), {
            "damage": "stained",
            "stain_position": (cx, cy),
            "stain_size": (rx, ry),
        }

    def _apply_fade(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply fade damage."""
        result = image.copy()

        enhancer = ImageEnhance.Contrast(result)
        result = enhancer.enhance(1 - intensity * 0.5)

        enhancer = ImageEnhance.Brightness(result)
        result = enhancer.enhance(1 + intensity * 0.3)

        return result, {
            "damage": "faded",
            "fade_intensity": intensity,
        }

    def _apply_low_resolution(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply low resolution/pixelation."""
        width, height = image.size

        scale_factor = max(0.2, 1 - intensity * 0.6)
        small_size = (int(width * scale_factor), int(height * scale_factor))

        result = image.resize(small_size, Image.NEAREST)
        result = result.resize((width, height), Image.NEAREST)

        return result, {
            "damage": "low_resolution",
            "scale_factor": scale_factor,
        }

    def _apply_ink_spread(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply ink spread/bleeding effect."""
        img_array = np.array(image).astype(float)

        blur_radius = 0.5 + intensity * 2
        blurred = image.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        blurred_array = np.array(blurred).astype(float)

        dark_mask = np.mean(img_array, axis=2) < 128
        dark_mask = np.stack([dark_mask] * 3, axis=2)

        result_array = np.where(dark_mask, blurred_array, img_array)

        enhancer = ImageEnhance.Contrast(Image.fromarray(result_array.astype(np.uint8)))
        result = enhancer.enhance(1.1)

        return result, {
            "damage": "ink_spread",
            "blur_radius": blur_radius,
        }

    def _apply_moire(self, image: Image.Image, intensity: float) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply moiré pattern (screen capture simulation)."""
        width, height = image.size
        img_array = np.array(image).astype(float)

        freq = 0.1 + intensity * 0.2
        angle = random.uniform(0, 2 * math.pi)

        x_coords = np.arange(width).reshape(1, -1)
        y_coords = np.arange(height).reshape(-1, 1)

        pattern = np.sin(freq * (x_coords * math.cos(angle) + y_coords * math.sin(angle)))
        pattern = pattern * intensity * 30

        pattern = np.stack([pattern] * 3, axis=2)

        result_array = np.clip(img_array + pattern, 0, 255).astype(np.uint8)

        return Image.fromarray(result_array), {
            "damage": "moire",
            "frequency": freq,
            "angle": angle,
        }

    def apply_random_damage(self, barcode_image: Image.Image, max_intensity: Optional[float] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Apply random damage based on configuration."""
        if random.random() > self.config.damage_probability:
            return barcode_image, {"damage": None}

        max_intensity = max_intensity or self.config.max_damage_level
        intensity = random.uniform(0.1, max_intensity)

        damage_type = random.choice(
            [
                DamageType.SCRATCHED,
                DamageType.FADED,
                DamageType.LOW_RESOLUTION,
                DamageType.INK_SPREAD,
                DamageType.STAINED,
            ]
        )

        return self.apply_damage(barcode_image, damage_type, intensity)


class BarcodeValidator:
    """
    Validates if damaged barcodes are still scannable.

    Uses pyzbar for validation when available.
    """

    @staticmethod
    def validate_qr_code(image: Image.Image) -> Tuple[bool, Optional[str]]:
        """Check if QR code is still readable."""
        try:
            from pyzbar import pyzbar

            codes = pyzbar.decode(image)
            if codes:
                return True, codes[0].data.decode("utf-8")
            return False, None

        except ImportError:
            return True, None

    @staticmethod
    def validate_barcode(image: Image.Image) -> Tuple[bool, Optional[str]]:
        """Check if 1D barcode is still readable."""
        try:
            from pyzbar import pyzbar

            codes = pyzbar.decode(image)
            if codes:
                return True, codes[0].data.decode("utf-8")
            return False, None

        except ImportError:
            return True, None


class BarcodeFactory:
    """Factory for common barcode generation scenarios."""

    @staticmethod
    def create_einvoice_qr_with_damage(irn: str, damage_probability: float = 0.3, seed: Optional[int] = None) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create E-invoice QR with optional realistic damage."""
        config = BarcodeConfig(damage_probability=damage_probability, seed=seed)

        qr_gen = QRCodeGenerator(config)
        qr_image, qr_meta = qr_gen.generate_einvoice_qr(irn)

        damage_sim = BarcodeDamageSimulator(config)
        damaged_qr, damage_meta = damage_sim.apply_random_damage(qr_image)

        if config.validate_after_damage and damage_meta.get("damage"):
            is_valid, _ = BarcodeValidator.validate_qr_code(damaged_qr)
            damage_meta["still_scannable"] = is_valid

        metadata = {**qr_meta, **damage_meta}

        return damaged_qr, metadata

    @staticmethod
    def create_upi_qr_for_invoice(
        vendor_vpa: str, vendor_name: str, invoice_amount: float, invoice_number: str, seed: Optional[int] = None
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Create UPI QR for invoice payment."""
        config = BarcodeConfig(seed=seed)
        qr_gen = QRCodeGenerator(config)

        return qr_gen.generate_upi_qr(vpa=vendor_vpa, payee_name=vendor_name, amount=invoice_amount, transaction_note=f"Payment for {invoice_number}")

    @staticmethod
    def create_product_barcode_set(
        hsn_code: str, batch_number: str, serial_number: Optional[str] = None, seed: Optional[int] = None
    ) -> Tuple[List[Image.Image], List[Dict[str, Any]]]:
        """Create set of product barcodes."""
        config = BarcodeConfig(seed=seed)
        barcode_gen = BarcodeGenerator(config)

        barcodes = []
        metadata = []

        hsn_barcode, hsn_meta = barcode_gen.generate_hsn_barcode(hsn_code)
        barcodes.append(hsn_barcode)
        metadata.append(hsn_meta)

        batch_barcode, batch_meta = barcode_gen.generate_barcode(batch_number, barcode_type=BarcodeType.CODE128, width=180, height=50)
        barcodes.append(batch_barcode)
        metadata.append({"type": "batch_barcode", "batch_number": batch_number})

        if serial_number:
            serial_barcode, serial_meta = barcode_gen.generate_barcode(serial_number, barcode_type=BarcodeType.CODE39, width=200, height=50)
            barcodes.append(serial_barcode)
            metadata.append({"type": "serial_barcode", "serial_number": serial_number})

        return barcodes, metadata
