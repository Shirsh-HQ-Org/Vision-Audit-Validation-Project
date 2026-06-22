"""
temporal_regional.py
--------------------
Temporal and regional variations for document generation.

Handles:
- Era-based document formats (pre-GST, GST transition, e-invoicing)
- Fiscal year boundary edge cases
- Seasonal variations (Diwali, monsoon damage)
- State-specific formats (Kerala, Gujarat, etc.)
- Regional weight units (maund, seer, etc.)
- Alternate calendar systems (Vikram Samvat, Hijri)
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

# ── Era Definitions ───────────────────────────────────────────────────────────

DOCUMENT_ERAS = {
    "pre_gst": {
        "start": date(2000, 1, 1),
        "end": date(2017, 6, 30),
        "tax_system": "vat_service_tax",
        "terminology": {
            "tax_label": "VAT/Service Tax",
            "tax_id_label": "TIN/Service Tax No.",
            "invoice_label": "Tax Invoice / Bill of Supply",
        },
        "required_fields": ["tin_number", "vat_amount", "service_tax"],
        "excluded_fields": ["gstin", "irn", "e_way_bill"],
        "format_style": "legacy",
    },
    "gst_transition": {
        "start": date(2017, 7, 1),
        "end": date(2019, 12, 31),
        "tax_system": "gst_early",
        "terminology": {
            "tax_label": "GST",
            "tax_id_label": "GSTIN",
            "invoice_label": "Tax Invoice",
        },
        "required_fields": ["gstin", "hsn_code", "cgst", "sgst", "igst"],
        "excluded_fields": ["irn"],  # IRN came later
        "format_style": "transitional",
    },
    "e_invoicing": {
        "start": date(2020, 1, 1),
        "end": date(2030, 12, 31),
        "tax_system": "gst_modern",
        "terminology": {
            "tax_label": "GST",
            "tax_id_label": "GSTIN",
            "invoice_label": "e-Invoice",
        },
        "required_fields": ["gstin", "hsn_code", "irn", "qr_code"],
        "excluded_fields": [],
        "format_style": "modern",
    },
}

# Fiscal year rules
INDIAN_FISCAL_YEAR = {
    "start_month": 4,  # April
    "end_month": 3,  # March
    "cutoff_day": 31,
    "special_dates": {
        "year_end": (3, 31),
        "quarter_ends": [(6, 30), (9, 30), (12, 31), (3, 31)],
        "gst_return_due": 20,  # Monthly due date
    },
}

# Seasonal events affecting documents
SEASONAL_EVENTS = {
    "diwali": {
        "months": [10, 11],  # October/November (varies)
        "effects": ["festive_discount", "gift_voucher", "bonus_mention"],
        "damage_probability": 0.05,  # Firecrackers, cleaning
    },
    "holi": {
        "months": [2, 3],
        "effects": ["color_stain_risk", "water_damage_risk"],
        "damage_probability": 0.08,
    },
    "monsoon": {
        "months": [6, 7, 8, 9],
        "effects": ["water_damage", "mold_risk", "humidity_warp"],
        "damage_probability": 0.15,
    },
    "summer": {
        "months": [4, 5, 6],
        "effects": ["heat_warp", "faded_print", "yellowing"],
        "damage_probability": 0.10,
    },
    "year_end_rush": {
        "months": [3],
        "effects": ["rushed_processing", "incomplete_data", "backdating"],
        "damage_probability": 0.05,
    },
}

# State-specific formats
STATE_FORMATS = {
    "kerala": {
        "code": "32",
        "languages": ["malayalam", "english"],
        "special_taxes": ["flood_cess"],
        "invoice_terms": ["within_state_supply", "consignment_sale"],
        "typical_industries": ["tourism", "healthcare", "agriculture"],
    },
    "gujarat": {
        "code": "24",
        "languages": ["gujarati", "english"],
        "special_industries": ["textiles", "chemicals", "diamonds"],
        "formats": ["textile_invoice", "diamond_memo"],
        "typical_industries": ["manufacturing", "retail", "logistics"],
    },
    "maharashtra": {
        "code": "27",
        "languages": ["marathi", "english", "hindi"],
        "zones": ["mumbai", "pune", "nagpur"],
        "typical_industries": ["it_services", "manufacturing", "agriculture"],
    },
    "tamil_nadu": {
        "code": "33",
        "languages": ["tamil", "english"],
        "special_formats": ["silk_invoice", "jewellery_invoice"],
        "typical_industries": ["manufacturing", "healthcare", "it_services"],
    },
    "karnataka": {
        "code": "29",
        "languages": ["kannada", "english"],
        "special_formats": ["it_services_invoice", "coffee_invoice"],
        "typical_industries": ["it_services", "agriculture", "manufacturing"],
    },
    "delhi": {
        "code": "07",
        "languages": ["hindi", "english"],
        "zones": ["central", "north", "south"],
        "typical_industries": ["retail", "it_services", "government"],
    },
    "west_bengal": {
        "code": "19",
        "languages": ["bengali", "english", "hindi"],
        "special_formats": ["tea_invoice", "jute_invoice"],
        "typical_industries": ["agriculture", "manufacturing", "logistics"],
    },
    "uttar_pradesh": {
        "code": "09",
        "languages": ["hindi", "english"],
        "special_formats": ["sugar_invoice", "textile_invoice"],
        "typical_industries": ["agriculture", "manufacturing", "retail"],
    },
    "rajasthan": {
        "code": "08",
        "languages": ["hindi", "english"],
        "special_formats": ["marble_invoice", "textile_invoice"],
        "typical_industries": ["construction", "manufacturing", "tourism"],
    },
    "punjab": {
        "code": "03",
        "languages": ["punjabi", "hindi", "english"],
        "special_formats": ["agri_mandi_bill"],
        "typical_industries": ["agriculture", "manufacturing", "logistics"],
    },
}

# Regional weight units
REGIONAL_UNITS = {
    "maund": {
        "kg_equivalent": 37.3242,
        "regions": ["punjab", "uttar_pradesh", "bihar"],
        "products": ["grain", "cotton", "sugar"],
    },
    "seer": {
        "kg_equivalent": 0.9331,
        "regions": ["punjab", "rajasthan"],
        "products": ["grain", "spices"],
    },
    "tola": {
        "grams_equivalent": 11.66,
        "regions": ["all"],
        "products": ["gold", "silver", "jewelry"],
    },
    "rattee": {
        "grams_equivalent": 0.1215,
        "regions": ["all"],
        "products": ["precious_stones", "gold"],
    },
    "quintal": {
        "kg_equivalent": 100,
        "regions": ["all"],
        "products": ["agricultural_produce"],
    },
    "candy": {
        "kg_equivalent": 254,
        "regions": ["karnataka", "maharashtra"],
        "products": ["cotton", "jute"],
    },
}

# Alternate calendars
ALTERNATE_CALENDARS = {
    "vikram_samvat": {
        "offset_years": 57,  # VS year = Gregorian + 57 (approximately)
        "new_year_month": 3,  # Chaitra (March/April)
        "regions": ["hindi_speaking"],
        "format": "VS {year}",
    },
    "shaka_samvat": {
        "offset_years": -78,  # Shaka year = Gregorian - 78
        "new_year_month": 3,
        "regions": ["maharashtra", "karnataka", "andhra_pradesh"],
        "format": "Shaka {year}",
    },
    "hijri": {
        "type": "lunar",
        "regions": ["urdu_speaking", "kerala_malabar"],
        "format": "{day} {month_name} {year} AH",
    },
    "bengali_calendar": {
        "offset_years": -593,
        "new_year_month": 4,  # Boishakh (April)
        "regions": ["west_bengal", "bangladesh"],
        "format": "{day} {month_name} {year} BS",
    },
    "tamil_calendar": {
        "offset_years": 0,  # Uses same year numbering
        "new_year_month": 4,  # Chithirai (April)
        "regions": ["tamil_nadu"],
        "format": "{day} {month_name}",
    },
}


@dataclass
class TemporalContext:
    """Context for temporal document generation."""

    document_date: date
    era: str
    fiscal_year: str
    quarter: int
    is_year_end: bool
    is_quarter_end: bool
    season: str
    seasonal_effects: List[str]
    damage_probability: float


@dataclass
class RegionalContext:
    """Context for regional document generation."""

    state: str
    state_code: str
    languages: List[str]
    special_formats: List[str]
    typical_industry: str
    weight_units: Dict[str, float]
    alternate_calendar: Optional[str]
    calendar_date: Optional[str]


@dataclass
class TemporalRegionalConfig:
    """Configuration for temporal and regional document generation."""

    era_probabilities: Optional[Dict[str, float]] = None
    fiscal_year_edge_cases: bool = True
    seasonal_enabled: bool = True
    alternate_calendar_prob: float = 0.15
    seed: int = 0


class TemporalRegionalGenerator:
    """
    Generates temporal and regional context for documents.
    """

    def __init__(self, cfg: Any, seed: int = 0):
        if isinstance(cfg, dict):
            self.cfg = cfg.get("temporal_regional", cfg)
        elif hasattr(cfg, "__dict__"):
            self.cfg = cfg.__dict__
        else:
            self.cfg = {}
        self.rng = random.Random(seed)

    # ── Era Detection ─────────────────────────────────────────────────────────

    def get_era(self, doc_date: date) -> str:
        """Determine document era based on date."""
        for era_name, era_config in DOCUMENT_ERAS.items():
            if era_config["start"] <= doc_date <= era_config["end"]:
                return era_name
        return "e_invoicing"  # Default to modern

    def get_era_config(self, era: str) -> Dict[str, Any]:
        """Get configuration for an era."""
        return DOCUMENT_ERAS.get(era, DOCUMENT_ERAS["e_invoicing"])

    # ── Temporal Context ──────────────────────────────────────────────────────

    def generate_temporal_context(self, doc_date: Optional[date] = None) -> TemporalContext:
        """Generate complete temporal context for a document."""
        if doc_date is None:
            # Generate random date within configured range
            doc_date = self._random_date()

        era = self.get_era(doc_date)
        fiscal_year = self._get_fiscal_year(doc_date)
        quarter = self._get_quarter(doc_date)
        is_year_end = self._is_year_end(doc_date)
        is_quarter_end = self._is_quarter_end(doc_date)
        season, effects, damage_prob = self._get_seasonal_info(doc_date)

        return TemporalContext(
            document_date=doc_date,
            era=era,
            fiscal_year=fiscal_year,
            quarter=quarter,
            is_year_end=is_year_end,
            is_quarter_end=is_quarter_end,
            season=season,
            seasonal_effects=effects,
            damage_probability=damage_prob,
        )

    def _random_date(self) -> date:
        """Generate a random document date."""
        # Weight towards recent dates
        era_weights = self.cfg.get(
            "era_weights",
            {
                "pre_gst": 0.05,
                "gst_transition": 0.15,
                "e_invoicing": 0.80,
            },
        )

        era = self.rng.choices(
            list(era_weights.keys()),
            weights=list(era_weights.values()),
        )[0]

        era_config = DOCUMENT_ERAS[era]
        days_range = (era_config["end"] - era_config["start"]).days
        random_days = self.rng.randint(0, days_range)

        return era_config["start"] + timedelta(days=random_days)

    def _get_fiscal_year(self, doc_date: date) -> str:
        """Get fiscal year string (e.g., 'FY 2023-24')."""
        if doc_date.month >= 4:
            start_year = doc_date.year
        else:
            start_year = doc_date.year - 1

        return f"FY {start_year}-{str(start_year + 1)[-2:]}"

    def _get_quarter(self, doc_date: date) -> int:
        """Get fiscal quarter (1-4)."""
        month = doc_date.month
        if month in [4, 5, 6]:
            return 1
        elif month in [7, 8, 9]:
            return 2
        elif month in [10, 11, 12]:
            return 3
        else:
            return 4

    def _is_year_end(self, doc_date: date) -> bool:
        """Check if date is near fiscal year end."""
        return doc_date.month == 3 and doc_date.day >= 25

    def _is_quarter_end(self, doc_date: date) -> bool:
        """Check if date is near quarter end."""
        quarter_end_dates = [(6, 30), (9, 30), (12, 31), (3, 31)]
        for month, day in quarter_end_dates:
            if doc_date.month == month and doc_date.day >= day - 5:
                return True
        return False

    def _get_seasonal_info(self, doc_date: date) -> Tuple[str, List[str], float]:
        """Get seasonal information and effects."""
        month = doc_date.month

        for season_name, season_config in SEASONAL_EVENTS.items():
            if month in season_config["months"]:
                return (
                    season_name,
                    season_config["effects"],
                    season_config["damage_probability"],
                )

        return "normal", [], 0.02

    # ── Regional Context ──────────────────────────────────────────────────────

    def generate_regional_context(
        self,
        state: Optional[str] = None,
        industry: Optional[str] = None,
    ) -> RegionalContext:
        """Generate complete regional context for a document."""
        if state is None:
            state = self.rng.choice(list(STATE_FORMATS.keys()))

        state_config = STATE_FORMATS.get(state, STATE_FORMATS["maharashtra"])

        if industry is None:
            industry = self.rng.choice(state_config.get("typical_industries", ["retail"]))

        # Get applicable weight units
        weight_units = self._get_weight_units(state, industry)

        # Get alternate calendar
        alt_calendar = self._get_alternate_calendar(state)
        calendar_date = None
        if alt_calendar:
            calendar_date = self._format_alternate_calendar(date.today(), alt_calendar)

        return RegionalContext(
            state=state,
            state_code=state_config["code"],
            languages=state_config.get("languages", ["english"]),
            special_formats=state_config.get("special_formats", []),
            typical_industry=industry,
            weight_units=weight_units,
            alternate_calendar=alt_calendar,
            calendar_date=calendar_date,
        )

    def _get_weight_units(self, state: str, industry: str) -> Dict[str, float]:
        """Get applicable weight units for state/industry."""
        units = {}

        for unit_name, unit_config in REGIONAL_UNITS.items():
            if state in unit_config["regions"] or "all" in unit_config["regions"]:
                # Map unit to kg/g equivalent
                if "kg_equivalent" in unit_config:
                    units[unit_name] = unit_config["kg_equivalent"]
                elif "grams_equivalent" in unit_config:
                    units[unit_name] = unit_config["grams_equivalent"] / 1000

        return units

    def _get_alternate_calendar(self, state: str) -> Optional[str]:
        """Get alternate calendar for state (if applicable)."""
        if self.rng.random() < self.cfg.get("alternate_calendar_prob", 0.15):
            state_lower = state.lower()

            for cal_name, cal_config in ALTERNATE_CALENDARS.items():
                regions = cal_config["regions"]
                if state_lower in regions or any(r in state_lower for r in regions):
                    return cal_name

            # Default based on language
            if state in ["uttar_pradesh", "madhya_pradesh", "rajasthan", "bihar"]:
                return "vikram_samvat"

        return None

    def _format_alternate_calendar(self, doc_date: date, calendar: str) -> str:
        """Format date in alternate calendar."""
        cal_config = ALTERNATE_CALENDARS.get(calendar)
        if not cal_config:
            return ""

        if calendar == "vikram_samvat":
            vs_year = doc_date.year + 57
            return f"विक्रम संवत् {vs_year}"

        elif calendar == "shaka_samvat":
            shaka_year = doc_date.year - 78
            return f"शक संवत {shaka_year}"

        elif calendar == "hijri":
            # Simplified Hijri approximation
            hijri_year = int((doc_date.year - 622) * 33 / 32)
            return f"{hijri_year} AH"

        elif calendar == "bengali_calendar":
            bs_year = doc_date.year - 593
            months = ["বৈশাখ", "জ্যৈষ্ঠ", "আষাঢ়", "শ্রাবণ", "ভাদ্র", "আশ্বিন", "কার্তিক", "অগ্রহায়ণ", "পৌষ", "মাঘ", "ফাল্গুন", "চৈত্র"]
            month_idx = (doc_date.month + 8) % 12
            return f"{doc_date.day} {months[month_idx]} {bs_year}"

        elif calendar == "tamil_calendar":
            months = ["சித்திரை", "வைகாசி", "ஆனி", "ஆடி", "ஆவணி", "புரட்டாசி", "ஐப்பசி", "கார்த்திகை", "மார்கழி", "தை", "மாசி", "பங்குனி"]
            month_idx = (doc_date.month + 8) % 12
            return f"{doc_date.day} {months[month_idx]}"

        return ""

    # ── Era-Specific Field Generation ─────────────────────────────────────────

    def get_era_fields(self, era: str, doc_type: str) -> Dict[str, Any]:
        """Get era-specific fields for document."""
        era_config = self.get_era_config(era)
        fields = {}

        if era == "pre_gst":
            fields["tax_type"] = "VAT/Service Tax"
            fields["tin_number"] = self._generate_tin()
            if doc_type in ["tax_invoice", "proforma_invoice"]:
                fields["vat_rate"] = self.rng.choice([5, 12.5, 14.5])
                fields["service_tax_rate"] = 15.0

        elif era == "gst_transition":
            fields["tax_type"] = "GST"
            fields["note"] = "Goods and Services Tax as per GST Act 2017"
            # No IRN in transition period

        elif era == "e_invoicing":
            fields["tax_type"] = "GST"
            if self.rng.random() < 0.7:  # Not all invoices have IRN
                fields["irn"] = self._generate_irn()
                fields["qr_code"] = True

        return fields

    def _generate_tin(self) -> str:
        """Generate TIN number (pre-GST era)."""
        state_code = self.rng.randint(1, 35)
        return f"{state_code:02d}{self.rng.randint(100000000, 999999999)}"

    def _generate_irn(self) -> str:
        """Generate IRN (Invoice Reference Number)."""
        import hashlib

        random_str = f"{self.rng.randint(100000, 999999)}{datetime.now().isoformat()}"
        return hashlib.sha256(random_str.encode()).hexdigest()[:64]

    # ── Fiscal Year Edge Cases ────────────────────────────────────────────────

    def generate_fiscal_year_edge_case(self) -> Tuple[date, str]:
        """
        Generate a document date that represents a fiscal year edge case.

        Returns:
            Tuple of (date, edge_case_type)
        """
        edge_cases = [
            ("year_end_rush", date(2024, 3, 31)),
            ("year_end_rush", date(2024, 3, 30)),
            ("year_end_rush", date(2024, 3, 29)),
            ("new_year_start", date(2024, 4, 1)),
            ("q1_end", date(2024, 6, 30)),
            ("q2_end", date(2024, 9, 30)),
            ("q3_end", date(2024, 12, 31)),
            ("gst_return_due", date(2024, 3, 20)),
            ("advance_tax_due", date(2024, 3, 15)),
        ]

        edge_type, base_date = self.rng.choice(edge_cases)

        # Vary the year
        year_offset = self.rng.randint(-2, 1)
        actual_date = base_date.replace(year=base_date.year + year_offset)

        return actual_date, edge_type

    # ── Seasonal Damage Effects ───────────────────────────────────────────────

    def get_seasonal_damage_tags(self, season: str, base_damage_prob: float) -> List[str]:
        """Get seasonal damage tags to apply."""
        damage_tags = []

        if self.rng.random() >= base_damage_prob:
            return damage_tags

        if season == "monsoon":
            damage_tags.extend(
                self.rng.sample(
                    ["water_mould_damage", "humidity_warp", "ink_bleeding", "stained"],
                    k=self.rng.randint(1, 2),
                )
            )
        elif season == "summer":
            damage_tags.extend(
                self.rng.sample(
                    ["yellowed_old_paper", "thermal_fade", "curled_document"],
                    k=self.rng.randint(1, 2),
                )
            )
        elif season == "diwali":
            if self.rng.random() < 0.3:
                damage_tags.append("stained")  # Celebration stains
        elif season == "holi":
            if self.rng.random() < 0.5:
                damage_tags.extend(["stained", "water_mould_damage"])

        return damage_tags

    # ── State-Specific Formats ────────────────────────────────────────────────

    def get_state_specific_fields(self, state: str, doc_type: str) -> Dict[str, Any]:
        """Get state-specific fields."""
        state_config = STATE_FORMATS.get(state, {})
        fields = {}

        # Kerala flood cess
        if state == "kerala":
            if self.rng.random() < 0.3:
                fields["flood_cess"] = True
                fields["flood_cess_rate"] = 1.0  # 1% flood cess

        # Gujarat textile-specific
        if state == "gujarat" and doc_type == "tax_invoice":
            if self.rng.random() < 0.2:
                fields["textile_committee_cess"] = 0.5

        return fields

    # ── Regional Unit Conversion ──────────────────────────────────────────────

    def convert_to_regional_unit(
        self,
        qty_kg: float,
        unit: str,
        state: str,
    ) -> Tuple[float, str]:
        """
        Convert quantity to regional unit.

        Returns:
            Tuple of (converted quantity, unit name in regional language)
        """
        units = self._get_weight_units(state, "agriculture")

        if unit in units:
            kg_per_unit = units[unit]
            converted = qty_kg / kg_per_unit
            return round(converted, 2), unit

        # Default to kg
        return qty_kg, "kg"

    def get_regional_unit_label(self, unit: str, language: str) -> str:
        """Get unit label in regional language."""
        labels = {
            "maund": {
                "hindi": "मन",
                "punjabi": "ਮਣ",
                "english": "Maund",
            },
            "seer": {
                "hindi": "सेर",
                "punjabi": "ਸੇਰ",
                "english": "Seer",
            },
            "tola": {
                "hindi": "तोला",
                "tamil": "தோலா",
                "english": "Tola",
            },
            "quintal": {
                "hindi": "क्विंटल",
                "tamil": "குவிண்டால்",
                "english": "Quintal",
            },
        }

        return labels.get(unit, {}).get(language, unit.capitalize())
