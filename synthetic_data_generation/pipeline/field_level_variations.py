"""
Field-Level Micro-Variations Module

Generates realistic field-level imperfections and variations in documents:
- Invoice number gaps and sequence anomalies
- Date format inconsistencies and drift
- Amount corrections and overwrites
- Typos with corrections
- Alignment inconsistencies
- Print quality variations within documents
- Unit/description variations
"""

import math
import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union


class VariationType(Enum):
    """Types of field variations."""

    SEQUENCE_GAP = "sequence_gap"
    SEQUENCE_RESET = "sequence_reset"
    DATE_FORMAT_DRIFT = "date_format_drift"
    AMOUNT_CORRECTION = "amount_correction"
    TYPO_CORRECTION = "typo_correction"
    ALIGNMENT_SHIFT = "alignment_shift"
    PRINT_QUALITY_DROP = "print_quality_drop"
    UNIT_VARIATION = "unit_variation"
    ABBREVIATION_MIX = "abbreviation_mix"


@dataclass
class VariationConfig:
    """Configuration for field variations."""

    # Probability of each variation type
    sequence_gap_probability: float = 0.15
    date_drift_probability: float = 0.20
    amount_correction_probability: float = 0.08
    typo_probability: float = 0.12
    alignment_shift_probability: float = 0.25
    print_quality_variation: float = 0.15
    unit_variation_probability: float = 0.30
    abbreviation_mix_probability: float = 0.35

    # Variation intensities
    max_sequence_gap: int = 5
    max_alignment_shift_px: int = 3
    print_quality_range: Tuple[float, float] = (0.7, 1.0)


@dataclass
class FieldVariation:
    """Represents a single field variation."""

    variation_type: VariationType
    original_value: Any
    varied_value: Any
    field_name: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class InvoiceNumberVariationGenerator:
    """
    Generates realistic invoice number variations including:
    - Sequence gaps (missing numbers)
    - Year-end resets
    - Format changes mid-sequence
    - Duplicate handling (with suffix)
    """

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()
        self._last_sequence = {}

    def generate_sequence_with_gaps(self, prefix: str, count: int, start: int = 1, financial_year: str = "2023-24") -> List[Dict[str, Any]]:
        """Generate invoice number sequence with realistic gaps."""
        invoices = []
        current = start

        for i in range(count):
            # Decide if there's a gap
            if random.random() < self.config.sequence_gap_probability and i > 0:
                gap = random.randint(1, self.config.max_sequence_gap)
                current += gap
                gap_reason = random.choice(["cancelled", "voided", "test_entry", "system_error", "duplicate_skipped"])
            else:
                gap_reason = None

            invoice_num = f"{prefix}/{financial_year}/{current:05d}"

            invoices.append({"number": invoice_num, "sequence": current, "gap_before": gap_reason, "has_gap": gap_reason is not None})

            current += 1

        return invoices

    def generate_format_drift_sequence(self, count: int, start_date: date = None) -> List[Dict[str, Any]]:
        """Generate sequence where format changes over time."""
        start = start_date or date(2023, 4, 1)
        formats = [
            ("INV/{fy}/{seq:05d}", 0.0),  # Initial format
            ("INV-{fy}-{seq:06d}", 0.3),  # Format change after 30%
            ("SI/{fy}/{seq:06d}", 0.7),  # Another change at 70%
        ]

        invoices = []
        fy = f"{start.year}-{(start.year + 1) % 100:02d}"

        for i in range(count):
            progress = i / count

            # Determine current format
            current_format = formats[0][0]
            for fmt, threshold in formats:
                if progress >= threshold:
                    current_format = fmt

            invoice_num = current_format.format(fy=fy, seq=i + 1)
            invoices.append({"number": invoice_num, "sequence": i + 1, "format_version": sum(1 for _, t in formats if progress >= t)})

        return invoices

    def generate_year_end_reset(self, fy_end_sequence: int, new_fy_prefix: str) -> Tuple[str, str]:
        """Generate invoice numbers around financial year transition."""
        old_fy = "2022-23"
        new_fy = "2023-24"

        last_of_old = f"INV/{old_fy}/{fy_end_sequence:05d}"
        first_of_new = f"{new_fy_prefix}/{new_fy}/00001"

        return last_of_old, first_of_new


class DateFormatVariationGenerator:
    """
    Generates date format variations and inconsistencies:
    - Format drift over time
    - Mixed formats in same document
    - Regional variations
    - Separator inconsistencies
    """

    DATE_FORMATS = [
        ("{d}/{m}/{y}", "d/m/yy"),
        ("{dd}/{mm}/{yy}", "dd/mm/yy"),
        ("{dd}-{mm}-{yy}", "dd-mm-yy"),
        ("{dd}/{mm}/{yyyy}", "dd/mm/yyyy"),
        ("{dd}-{mm}-{yyyy}", "dd-mm-yyyy"),
        ("{dd}.{mm}.{yyyy}", "dd.mm.yyyy"),
        ("{d}-{mon}-{yy}", "d-Mon-yy"),
        ("{d}-{mon}-{yyyy}", "d-Mon-yyyy"),
        ("{mon} {d}, {yyyy}", "Mon d, yyyy"),
    ]

    MONTHS_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()
        self._primary_format = None

    def set_primary_format(self, format_pattern: str = None):
        """Set primary date format for the document."""
        if format_pattern:
            self._primary_format = format_pattern
        else:
            self._primary_format = random.choice(self.DATE_FORMATS)[0]

    def format_date(self, dt: date, allow_drift: bool = True) -> Tuple[str, bool]:
        """
        Format a date, possibly with format drift.
        Returns (formatted_date, did_drift).
        """
        if self._primary_format is None:
            self.set_primary_format()

        # Decide if this date drifts from primary format
        drifted = False
        if allow_drift and random.random() < self.config.date_drift_probability:
            format_pattern = random.choice(self.DATE_FORMATS)[0]
            drifted = True
        else:
            format_pattern = self._primary_format

        formatted = self._apply_format(dt, format_pattern)
        return formatted, drifted

    def _apply_format(self, dt: date, pattern: str) -> str:
        """Apply format pattern to date."""
        return pattern.format(
            d=dt.day,
            dd=f"{dt.day:02d}",
            m=dt.month,
            mm=f"{dt.month:02d}",
            y=dt.year % 100,
            yy=f"{dt.year % 100:02d}",
            yyyy=dt.year,
            mon=self.MONTHS_ABBR[dt.month - 1],
        )

    def generate_date_with_variations(self, dt: date) -> Dict[str, Any]:
        """Generate date with potential variations documented."""
        formatted, drifted = self.format_date(dt)

        return {"original": dt.isoformat(), "formatted": formatted, "format_drifted": drifted, "primary_format": self._primary_format}

    def generate_inconsistent_dates_for_document(
        self, invoice_date: date, include_due_date: bool = True, include_delivery_date: bool = False
    ) -> Dict[str, Dict[str, Any]]:
        """Generate multiple dates with potential format inconsistencies."""
        self.set_primary_format()

        result = {"invoice_date": self.generate_date_with_variations(invoice_date)}

        if include_due_date:
            due_date = invoice_date + timedelta(days=random.choice([7, 15, 30, 45, 60]))
            result["due_date"] = self.generate_date_with_variations(due_date)

        if include_delivery_date:
            delivery_date = invoice_date + timedelta(days=random.randint(1, 5))
            result["delivery_date"] = self.generate_date_with_variations(delivery_date)

        return result


class AmountCorrectionGenerator:
    """
    Generates amount corrections and overwrites:
    - Strikethroughs with new values
    - Whiteout corrections
    - Handwritten overwrites
    - Calculation corrections
    """

    @dataclass
    class CorrectionStyle:
        """Style of amount correction."""

        correction_type: str  # strikethrough, whiteout, overwrite
        old_value: float
        new_value: float
        reason: str

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()

    def should_apply_correction(self) -> bool:
        """Determine if an amount should have a correction."""
        return random.random() < self.config.amount_correction_probability

    def generate_correction(self, original_amount: float, correction_type: str = None) -> Dict[str, Any]:
        """Generate an amount correction."""
        if correction_type is None:
            correction_type = random.choice(["strikethrough", "whiteout", "overwrite", "margin_note"])

        # Generate realistic correction scenarios
        correction_scenario = random.choice(
            [
                "decimal_error",  # 1500 -> 15.00 or vice versa
                "digit_transposition",  # 1234 -> 1243
                "digit_error",  # 1234 -> 1254
                "calculation_fix",  # Tax recalculation
                "discount_adjustment",  # Price adjustment
            ]
        )

        new_amount = self._apply_correction_scenario(original_amount, correction_scenario)

        return {
            "original_amount": original_amount,
            "corrected_amount": new_amount,
            "correction_type": correction_type,
            "scenario": correction_scenario,
            "display_format": self._format_correction(original_amount, new_amount, correction_type),
        }

    def _apply_correction_scenario(self, amount: float, scenario: str) -> float:
        """Apply a correction scenario to generate new amount."""
        if scenario == "decimal_error":
            if random.random() < 0.5:
                return amount / 100  # Remove two decimal places
            else:
                return amount * 100  # Add two decimal places

        elif scenario == "digit_transposition":
            s = str(int(amount))
            if len(s) >= 2:
                i = random.randint(0, len(s) - 2)
                lst = list(s)
                lst[i], lst[i + 1] = lst[i + 1], lst[i]
                return float("".join(lst))
            return amount

        elif scenario == "digit_error":
            s = str(int(amount))
            if s:
                i = random.randint(0, len(s) - 1)
                old_digit = int(s[i])
                new_digit = (old_digit + random.choice([-2, -1, 1, 2])) % 10
                lst = list(s)
                lst[i] = str(new_digit)
                return float("".join(lst))
            return amount

        elif scenario == "calculation_fix":
            # Adjust by typical tax difference
            adjustment = amount * random.choice([0.05, 0.09, 0.12, 0.18]) / (1 + random.choice([0.05, 0.09, 0.12, 0.18]))
            return round(amount - adjustment, 2)

        elif scenario == "discount_adjustment":
            discount = random.choice([5, 10, 15, 20])
            return round(amount * (1 - discount / 100), 2)

        return amount

    def _format_correction(self, old: float, new: float, correction_type: str) -> Dict[str, str]:
        """Format the correction for display."""
        if correction_type == "strikethrough":
            return {"old_display": f"~~{old:,.2f}~~", "new_display": f"{new:,.2f}", "combined": f"~~{old:,.2f}~~ {new:,.2f}"}
        elif correction_type == "whiteout":
            return {"old_display": "[whiteout]", "new_display": f"{new:,.2f}", "combined": f"[corrected] {new:,.2f}"}
        elif correction_type == "overwrite":
            return {"old_display": f"({old:,.2f})", "new_display": f"{new:,.2f}", "combined": f"{new:,.2f} [over {old:,.2f}]"}
        else:  # margin_note
            return {"old_display": f"{old:,.2f}", "new_display": f"→ {new:,.2f}", "combined": f"{old:,.2f} → {new:,.2f}"}


class TypoCorrectionGenerator:
    """
    Generates typos and their corrections:
    - Character transpositions
    - Missing characters
    - Extra characters
    - Similar character substitutions
    - Spelling corrections with handwriting
    """

    SIMILAR_CHARS = {
        "a": ["e", "o"],
        "e": ["a", "i"],
        "i": ["e", "l", "1"],
        "o": ["0", "a", "u"],
        "u": ["v", "o"],
        "s": ["z", "5"],
        "c": ["k", "s"],
        "m": ["n", "nn"],
        "n": ["m", "u"],
        "l": ["1", "i"],
        "0": ["o", "O"],
        "1": ["l", "i"],
        "5": ["s", "S"],
    }

    COMMON_TYPOS = {
        "receipt": ["reciept", "recept", "recipt"],
        "invoice": ["invioce", "invocie", "invoise"],
        "quantity": ["quantiy", "quanity", "quntity"],
        "amount": ["ammount", "amout", "amont"],
        "total": ["totol", "toatl", "totla"],
        "payment": ["payemnt", "paymnet", "paymet"],
        "received": ["recieved", "recevied", "receved"],
        "discount": ["discout", "disount", "discont"],
        "description": ["descripion", "desription", "descriptin"],
        "customer": ["custmer", "customre", "customar"],
        "address": ["adress", "addres", "addrss"],
        "number": ["numbre", "numbr", "numer"],
    }

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()

    def should_apply_typo(self) -> bool:
        """Determine if a typo should be applied."""
        return random.random() < self.config.typo_probability

    def generate_typo(self, text: str, with_correction: bool = True) -> Dict[str, Any]:
        """Generate a typo for the given text."""
        text_lower = text.lower()

        # Check for common typos first
        if text_lower in self.COMMON_TYPOS:
            typo_text = random.choice(self.COMMON_TYPOS[text_lower])
            # Preserve original case
            if text[0].isupper():
                typo_text = typo_text.capitalize()
            typo_type = "common_misspelling"
        else:
            typo_text, typo_type = self._generate_random_typo(text)

        result = {"original": text, "typo": typo_text, "typo_type": typo_type, "has_correction": with_correction}

        if with_correction:
            correction_style = random.choice(["strikethrough_rewrite", "caret_insertion", "overwrite", "margin_correction"])
            result["correction_style"] = correction_style
            result["display"] = self._format_typo_correction(typo_text, text, correction_style)

        return result

    def _generate_random_typo(self, text: str) -> Tuple[str, str]:
        """Generate a random typo."""
        if len(text) < 2:
            return text, "none"

        typo_type = random.choice(["transposition", "missing_char", "extra_char", "similar_char", "double_char"])

        if typo_type == "transposition" and len(text) >= 2:
            i = random.randint(0, len(text) - 2)
            lst = list(text)
            lst[i], lst[i + 1] = lst[i + 1], lst[i]
            return "".join(lst), typo_type

        elif typo_type == "missing_char":
            i = random.randint(0, len(text) - 1)
            return text[:i] + text[i + 1 :], typo_type

        elif typo_type == "extra_char":
            i = random.randint(0, len(text) - 1)
            char = text[i]
            return text[:i] + char + text[i:], typo_type

        elif typo_type == "similar_char":
            for i, char in enumerate(text.lower()):
                if char in self.SIMILAR_CHARS:
                    replacement = random.choice(self.SIMILAR_CHARS[char])
                    if text[i].isupper():
                        replacement = replacement.upper()
                    return text[:i] + replacement + text[i + 1 :], typo_type
            return text, "none"

        elif typo_type == "double_char":
            i = random.randint(0, len(text) - 1)
            return text[:i] + text[i] + text[i:], typo_type

        return text, "none"

    def _format_typo_correction(self, typo: str, correct: str, style: str) -> str:
        """Format the typo correction for display."""
        if style == "strikethrough_rewrite":
            return f"~~{typo}~~ {correct}"
        elif style == "caret_insertion":
            return f"{typo} [^{correct}]"
        elif style == "overwrite":
            return f"{correct} [was: {typo}]"
        else:  # margin_correction
            return f"{typo}* (*={correct})"


class AlignmentVariationGenerator:
    """
    Generates alignment inconsistencies:
    - Horizontal shifts
    - Vertical baseline drift
    - Column misalignment
    - Tab stop inconsistencies
    """

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()

    def should_apply_shift(self) -> bool:
        """Determine if alignment shift should be applied."""
        return random.random() < self.config.alignment_shift_probability

    def generate_horizontal_shift(self) -> int:
        """Generate horizontal shift in pixels."""
        max_shift = self.config.max_alignment_shift_px
        return random.randint(-max_shift, max_shift)

    def generate_vertical_shift(self) -> int:
        """Generate vertical baseline shift in pixels."""
        max_shift = max(1, self.config.max_alignment_shift_px // 2)
        return random.randint(-max_shift, max_shift)

    def generate_column_variations(self, num_columns: int) -> List[Dict[str, int]]:
        """Generate alignment variations for table columns."""
        variations = []
        for i in range(num_columns):
            if self.should_apply_shift():
                variations.append({"column": i, "h_shift": self.generate_horizontal_shift(), "v_shift": self.generate_vertical_shift()})
            else:
                variations.append({"column": i, "h_shift": 0, "v_shift": 0})
        return variations

    def generate_row_variations(self, num_rows: int) -> List[Dict[str, Any]]:
        """Generate per-row alignment variations."""
        variations = []
        for i in range(num_rows):
            if self.should_apply_shift():
                variations.append({"row": i, "baseline_shift": self.generate_vertical_shift(), "left_margin_shift": self.generate_horizontal_shift()})
            else:
                variations.append({"row": i, "baseline_shift": 0, "left_margin_shift": 0})
        return variations


class PrintQualityVariationGenerator:
    """
    Generates print quality variations within a document:
    - Fading bands
    - Ink density variations
    - Toner streaks
    - Character quality degradation
    """

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()

    def should_vary_quality(self) -> bool:
        """Determine if quality should vary."""
        return random.random() < self.config.print_quality_variation

    def generate_quality_map(self, height: int, width: int, bands: int = 5) -> List[Dict[str, Any]]:
        """Generate quality variation map for document regions."""
        min_q, max_q = self.config.print_quality_range
        band_height = height // bands

        quality_map = []
        for i in range(bands):
            if self.should_vary_quality():
                quality = random.uniform(min_q, max_q)
            else:
                quality = 1.0

            quality_map.append(
                {
                    "y_start": i * band_height,
                    "y_end": (i + 1) * band_height,
                    "quality": quality,
                    "variation_type": self._determine_variation_type(quality),
                }
            )

        return quality_map

    def _determine_variation_type(self, quality: float) -> str:
        """Determine the type of quality variation."""
        if quality >= 0.95:
            return "none"
        elif quality >= 0.85:
            return "slight_fade"
        elif quality >= 0.75:
            return "noticeable_fade"
        else:
            return "significant_fade"

    def generate_character_quality(self, text: str, base_quality: float = 1.0) -> List[Dict[str, Any]]:
        """Generate per-character quality variations."""
        char_qualities = []
        for i, char in enumerate(text):
            if self.should_vary_quality():
                variation = random.uniform(-0.15, 0.05)
                quality = max(0.5, min(1.0, base_quality + variation))
            else:
                quality = base_quality

            char_qualities.append(
                {"char": char, "index": i, "quality": quality, "bold_variation": random.uniform(0.9, 1.1) if quality < 0.9 else 1.0}
            )

        return char_qualities


class UnitVariationGenerator:
    """
    Generates unit and measurement variations:
    - Abbreviation variations (kg, Kg, KG, Kgs, kgs)
    - Full form vs abbreviation mixing
    - Regional unit preferences
    """

    UNIT_VARIATIONS = {
        "kilogram": ["kg", "Kg", "KG", "Kgs", "kgs", "Kg.", "Kilo"],
        "gram": ["g", "gm", "gms", "G", "Gm", "Gms", "grm"],
        "liter": ["L", "l", "Lt", "Ltr", "ltr", "litre", "Lit"],
        "milliliter": ["ml", "mL", "ML", "Ml", "mls"],
        "piece": ["Pc", "pc", "Pcs", "pcs", "PC", "PCS", "Nos", "nos", "No.", "Nos."],
        "dozen": ["Dz", "dz", "Dzn", "dzn", "Doz", "doz"],
        "meter": ["m", "M", "mtr", "Mtr", "MTR"],
        "centimeter": ["cm", "CM", "Cm", "cms"],
        "square_feet": ["sq.ft", "Sq.ft", "SqFt", "sqft", "Sq Ft", "sq ft"],
        "running_feet": ["Rft", "rft", "RFT", "R.ft", "r.ft"],
        "pair": ["Pr", "pr", "Pair", "pair", "Prs", "prs"],
        "box": ["Bx", "bx", "Box", "box", "BX"],
        "packet": ["Pkt", "pkt", "PKT", "Packet", "packet"],
        "bundle": ["Bdl", "bdl", "Bundle", "bundle", "BDL"],
        "roll": ["Rl", "rl", "Roll", "roll", "RL"],
        "carton": ["Ctn", "ctn", "CTN", "Carton", "carton"],
        "set": ["Set", "set", "SET", "St"],
    }

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()
        self._document_preferences = {}

    def set_document_preference(self, unit_type: str, preferred_form: str = None):
        """Set preferred form for a unit type in this document."""
        if preferred_form:
            self._document_preferences[unit_type] = preferred_form
        elif unit_type in self.UNIT_VARIATIONS:
            self._document_preferences[unit_type] = random.choice(self.UNIT_VARIATIONS[unit_type])

    def get_unit_variation(self, unit_type: str, allow_variation: bool = True) -> str:
        """Get a unit representation, possibly with variation."""
        if unit_type not in self.UNIT_VARIATIONS:
            return unit_type

        # Set preference if not already set
        if unit_type not in self._document_preferences:
            self.set_document_preference(unit_type)

        preferred = self._document_preferences[unit_type]

        # Decide whether to vary from preference
        if allow_variation and random.random() < self.config.unit_variation_probability:
            variations = self.UNIT_VARIATIONS[unit_type]
            return random.choice(variations)

        return preferred

    def generate_quantity_with_unit(self, quantity: float, unit_type: str) -> Dict[str, Any]:
        """Generate quantity with unit, including variation info."""
        unit = self.get_unit_variation(unit_type)

        # Format quantity
        if quantity == int(quantity):
            qty_str = str(int(quantity))
        else:
            qty_str = f"{quantity:.2f}".rstrip("0").rstrip(".")

        return {
            "quantity": quantity,
            "unit_type": unit_type,
            "unit_display": unit,
            "formatted": f"{qty_str} {unit}",
            "is_preferred_form": unit == self._document_preferences.get(unit_type),
        }


class AbbreviationMixGenerator:
    """
    Generates abbreviation variations in text:
    - Company names (Pvt. Ltd., Private Limited, P Ltd)
    - Addresses (St., Street, Str.)
    - Titles (Mr., Mr, Shri, Sri)
    """

    ABBREVIATION_VARIANTS = {
        "private_limited": ["Pvt. Ltd.", "Pvt Ltd", "Pvt. Ltd", "Private Limited", "P. Ltd.", "Private Ltd.", "(P) Ltd."],
        "limited": ["Ltd.", "Ltd", "Limited", "LTD"],
        "company": ["Co.", "Co", "Company", "Comp."],
        "incorporated": ["Inc.", "Inc", "Incorporated"],
        "street": ["St.", "St", "Street", "Str."],
        "road": ["Rd.", "Rd", "Road"],
        "lane": ["Ln.", "Ln", "Lane"],
        "nagar": ["Ngr.", "Ngr", "Nagar"],
        "mister": ["Mr.", "Mr", "Shri", "Sri", "Sh."],
        "missus": ["Mrs.", "Mrs", "Smt.", "Smt"],
        "miss": ["Ms.", "Ms", "Miss", "Ku.", "Kumari"],
        "doctor": ["Dr.", "Dr", "Doctor"],
        "number": ["No.", "No", "#", "Num.", "Number"],
        "telephone": ["Tel.", "Tel", "Ph.", "Phone", "Mob."],
        "rupees": ["Rs.", "Rs", "₹", "INR", "Rupees"],
        "percent": ["%", "percent", "Percent", "pct", "p.c."],
        "and": ["&", "and", "And", "&amp;"],
        "floor": ["Flr.", "Flr", "Floor", "Fl."],
        "building": ["Bldg.", "Bldg", "Building", "Bld."],
    }

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()
        self._document_style = {}

    def set_document_style(self, abbrev_type: str, style: str = None):
        """Set preferred abbreviation style for document."""
        if style:
            self._document_style[abbrev_type] = style
        elif abbrev_type in self.ABBREVIATION_VARIANTS:
            self._document_style[abbrev_type] = random.choice(self.ABBREVIATION_VARIANTS[abbrev_type])

    def get_abbreviation(self, abbrev_type: str, allow_variation: bool = True) -> str:
        """Get abbreviation, possibly with variation."""
        if abbrev_type not in self.ABBREVIATION_VARIANTS:
            return abbrev_type

        if abbrev_type not in self._document_style:
            self.set_document_style(abbrev_type)

        preferred = self._document_style[abbrev_type]

        if allow_variation and random.random() < self.config.abbreviation_mix_probability:
            return random.choice(self.ABBREVIATION_VARIANTS[abbrev_type])

        return preferred


class FieldLevelVariationGenerator:
    """
    Main orchestrator for field-level variations.

    Combines all variation generators to create realistic
    field-level imperfections across a document.
    """

    def __init__(self, config: VariationConfig = None):
        self.config = config or VariationConfig()

        # Initialize sub-generators
        self.invoice_gen = InvoiceNumberVariationGenerator(self.config)
        self.date_gen = DateFormatVariationGenerator(self.config)
        self.amount_gen = AmountCorrectionGenerator(self.config)
        self.typo_gen = TypoCorrectionGenerator(self.config)
        self.alignment_gen = AlignmentVariationGenerator(self.config)
        self.quality_gen = PrintQualityVariationGenerator(self.config)
        self.unit_gen = UnitVariationGenerator(self.config)
        self.abbrev_gen = AbbreviationMixGenerator(self.config)

        # Track variations applied
        self._applied_variations: List[FieldVariation] = []

    def clear_variations(self):
        """Clear tracked variations for new document."""
        self._applied_variations = []
        self.date_gen._primary_format = None
        self.unit_gen._document_preferences = {}
        self.abbrev_gen._document_style = {}

    def get_applied_variations(self) -> List[FieldVariation]:
        """Get list of all variations applied."""
        return self._applied_variations

    def apply_to_invoice_number(self, invoice_number: str, sequence: int = None) -> Dict[str, Any]:
        """Apply variations to invoice number."""
        # Parse existing number or generate new one
        result = {"original": invoice_number, "displayed": invoice_number, "has_gap_before": False, "gap_reason": None}

        # Check for sequence gaps
        if sequence and random.random() < self.config.sequence_gap_probability:
            result["has_gap_before"] = True
            result["gap_reason"] = random.choice(["cancelled", "voided", "skipped"])
            self._applied_variations.append(
                FieldVariation(
                    variation_type=VariationType.SEQUENCE_GAP,
                    original_value=sequence,
                    varied_value=sequence,
                    field_name="invoice_number",
                    metadata={"gap_reason": result["gap_reason"]},
                )
            )

        return result

    def apply_to_date(self, dt: date, field_name: str = "date") -> Dict[str, Any]:
        """Apply variations to a date field."""
        formatted, drifted = self.date_gen.format_date(dt)

        if drifted:
            self._applied_variations.append(
                FieldVariation(variation_type=VariationType.DATE_FORMAT_DRIFT, original_value=dt, varied_value=formatted, field_name=field_name)
            )

        return {"date": dt, "formatted": formatted, "drifted": drifted}

    def apply_to_amount(self, amount: float, field_name: str = "amount") -> Dict[str, Any]:
        """Apply variations to an amount field."""
        if self.amount_gen.should_apply_correction():
            correction = self.amount_gen.generate_correction(amount)

            self._applied_variations.append(
                FieldVariation(
                    variation_type=VariationType.AMOUNT_CORRECTION,
                    original_value=amount,
                    varied_value=correction["corrected_amount"],
                    field_name=field_name,
                    metadata=correction,
                )
            )

            return correction

        return {"original_amount": amount, "corrected_amount": None, "has_correction": False}

    def apply_to_text(self, text: str, field_name: str = "text") -> Dict[str, Any]:
        """Apply variations to a text field."""
        if self.typo_gen.should_apply_typo():
            typo = self.typo_gen.generate_typo(text)

            self._applied_variations.append(
                FieldVariation(
                    variation_type=VariationType.TYPO_CORRECTION, original_value=text, varied_value=typo["typo"], field_name=field_name, metadata=typo
                )
            )

            return typo

        return {"original": text, "typo": None, "has_typo": False}

    def apply_to_quantity(self, quantity: float, unit_type: str, field_name: str = "quantity") -> Dict[str, Any]:
        """Apply variations to a quantity field."""
        result = self.unit_gen.generate_quantity_with_unit(quantity, unit_type)

        if not result["is_preferred_form"]:
            self._applied_variations.append(
                FieldVariation(
                    variation_type=VariationType.UNIT_VARIATION, original_value=unit_type, varied_value=result["unit_display"], field_name=field_name
                )
            )

        return result

    def generate_document_variations(self, num_items: int = 5) -> Dict[str, Any]:
        """Generate a complete set of document variations."""
        self.clear_variations()

        # Quality map for entire document
        quality_map = self.quality_gen.generate_quality_map(height=1000, width=800)

        # Column alignments
        column_variations = self.alignment_gen.generate_column_variations(5)

        # Row variations
        row_variations = self.alignment_gen.generate_row_variations(num_items + 5)

        return {
            "quality_map": quality_map,
            "column_alignments": column_variations,
            "row_alignments": row_variations,
            "variation_count": len(self._applied_variations),
        }


# Factory function
def create_variation_generator(**config_kwargs) -> FieldLevelVariationGenerator:
    """Factory function to create a variation generator."""
    config = VariationConfig(**config_kwargs)
    return FieldLevelVariationGenerator(config)


# Convenience functions
def apply_random_variations(document_data: Dict[str, Any], config: VariationConfig = None) -> Tuple[Dict[str, Any], List[FieldVariation]]:
    """Apply random variations to document data."""
    gen = FieldLevelVariationGenerator(config)

    varied_data = document_data.copy()

    # Apply to known field types
    if "invoice_number" in varied_data:
        varied_data["invoice_number_data"] = gen.apply_to_invoice_number(varied_data["invoice_number"])

    if "invoice_date" in varied_data:
        varied_data["invoice_date_data"] = gen.apply_to_date(varied_data["invoice_date"], "invoice_date")

    if "total_amount" in varied_data:
        varied_data["total_amount_data"] = gen.apply_to_amount(varied_data["total_amount"], "total_amount")

    return varied_data, gen.get_applied_variations()
