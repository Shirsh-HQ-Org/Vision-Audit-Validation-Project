"""
Time Period Authenticity Module

Generates era-specific document characteristics for Indian business documents.
Covers different periods with distinct formats, tax structures, and technology markers.

Eras covered:
- Pre-1990s: Manual/typewritten documents
- 1990s: Early computerization, DOS-era printing
- 2000s: Windows era, inkjet/laser printing
- Pre-GST (pre-2017): VAT/CST tax structure
- GST Transition (2017): Dual formats during transition
- E-invoicing Era (2020+): QR codes, IRN numbers, digital signatures
"""

import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class DocumentEra(Enum):
    """Document eras with distinct characteristics."""

    PRE_1990 = "pre_1990"
    EARLY_COMPUTER_1990S = "1990s"
    WINDOWS_ERA_2000S = "2000s"
    PRE_GST = "pre_gst"
    GST_TRANSITION = "gst_transition"
    GST_ERA = "gst_era"
    EINVOICE_ERA = "einvoice_era"


@dataclass
class EraCharacteristics:
    """Characteristics of a specific document era."""

    era: DocumentEra
    date_range: Tuple[date, date]

    # Tax structure
    tax_type: str  # "sales_tax", "vat_cst", "gst"
    tax_rates: List[float]
    tax_headers: List[str]

    # Document format
    typical_fonts: List[str]
    font_sizes: Tuple[int, int]  # min, max
    paper_quality: str  # "rough", "standard", "premium"
    color_palette: List[str]  # hex colors used

    # Technology markers
    print_tech: str  # "manual", "dot_matrix", "inkjet", "laser"
    has_logo: bool
    logo_quality: str  # "none", "low", "medium", "high"

    # Number formats
    invoice_format: str  # regex pattern
    phone_format: str

    # Language/terms
    currency_symbol: str
    amount_label: str
    tax_label: str

    # Special features
    has_qr_code: bool = False
    has_irn: bool = False
    has_digital_signature: bool = False
    has_barcode: bool = False


@dataclass
class TimePeriodConfig:
    """Configuration for time period authenticity."""

    target_era: Optional[DocumentEra] = None
    document_date: Optional[date] = None
    strict_authenticity: bool = True
    allow_anachronisms: bool = False
    regional_variation: str = "north"  # north, south, west, east


class TaxStructureGenerator:
    """Generates era-appropriate tax structures."""

    # Pre-GST tax rates by state (simplified)
    VAT_RATES = {
        "maharashtra": [0, 4, 5, 12.5, 20],
        "delhi": [0, 4, 5, 12.5],
        "karnataka": [0, 4, 5.5, 14.5],
        "tamil_nadu": [0, 5, 14.5],
        "gujarat": [0, 4, 5, 15],
    }

    CST_RATES = [2, 4]  # Central Sales Tax

    # GST rates
    GST_RATES = [0, 5, 12, 18, 28]
    GST_CESS_ITEMS = ["tobacco", "aerated_drinks", "luxury_car", "pan_masala"]

    def __init__(self, config: TimePeriodConfig = None):
        self.config = config or TimePeriodConfig()

    def generate_pre_gst_taxes(self, amount: float, state: str = "maharashtra", is_interstate: bool = False) -> Dict[str, Any]:
        """Generate pre-GST tax breakdown."""
        rates = self.VAT_RATES.get(state, [0, 4, 5, 12.5])
        vat_rate = random.choice(rates[1:]) if rates else 12.5

        result = {"taxable_amount": amount, "tax_type": "VAT/CST", "taxes": []}

        if is_interstate:
            cst_rate = random.choice(self.CST_RATES)
            cst_amount = amount * cst_rate / 100
            result["taxes"].append({"name": "CST", "rate": cst_rate, "amount": round(cst_amount, 2)})
            result["total_tax"] = round(cst_amount, 2)
        else:
            vat_amount = amount * vat_rate / 100
            result["taxes"].append({"name": "VAT", "rate": vat_rate, "amount": round(vat_amount, 2)})
            result["total_tax"] = round(vat_amount, 2)

        result["grand_total"] = round(amount + result["total_tax"], 2)
        return result

    def generate_gst_taxes(self, amount: float, is_interstate: bool = False, category: str = "goods") -> Dict[str, Any]:
        """Generate GST tax breakdown."""
        rate = random.choice(self.GST_RATES[1:])  # Exclude 0%
        tax_amount = amount * rate / 100

        result = {"taxable_amount": amount, "tax_type": "GST", "gst_rate": rate, "taxes": []}

        if is_interstate:
            result["taxes"].append({"name": "IGST", "rate": rate, "amount": round(tax_amount, 2)})
        else:
            half_rate = rate / 2
            half_amount = tax_amount / 2
            result["taxes"].extend(
                [
                    {"name": "CGST", "rate": half_rate, "amount": round(half_amount, 2)},
                    {"name": "SGST", "rate": half_rate, "amount": round(half_amount, 2)},
                ]
            )

        result["total_tax"] = round(tax_amount, 2)
        result["grand_total"] = round(amount + tax_amount, 2)
        return result

    def generate_transition_period_taxes(self, amount: float, state: str = "maharashtra") -> Dict[str, Any]:
        """Generate taxes during GST transition (mixed formats)."""
        if random.random() < 0.5:
            result = self.generate_pre_gst_taxes(amount, state)
            result["transition_note"] = "Invoice raised under VAT regime"
        else:
            result = self.generate_gst_taxes(amount)
            result["transition_note"] = "Invoice raised under GST regime w.e.f. 01.07.2017"
        return result


class DocumentNumberGenerator:
    """Generates era-appropriate document numbers."""

    def __init__(self, config: TimePeriodConfig = None):
        self.config = config or TimePeriodConfig()

    def generate_invoice_number(self, era: DocumentEra, sequence: int = None) -> str:
        """Generate era-appropriate invoice number."""
        seq = sequence or random.randint(1, 9999)

        if era == DocumentEra.PRE_1990:
            # Simple manual numbering
            return f"{seq:04d}"

        elif era == DocumentEra.EARLY_COMPUTER_1990S:
            # DOS-era: simple prefixes
            prefix = random.choice(["INV", "B", "S", ""])
            year = random.randint(90, 99)
            return f"{prefix}{year}/{seq:04d}"

        elif era == DocumentEra.WINDOWS_ERA_2000S:
            # More structured formats
            patterns = [
                f"INV/{random.randint(2000, 2016):04d}/{seq:05d}",
                f"{random.choice(['A', 'B', 'C'])}-{seq:06d}",
                f"SI-{random.randint(1, 12):02d}-{seq:04d}",
            ]
            return random.choice(patterns)

        elif era in [DocumentEra.PRE_GST, DocumentEra.GST_TRANSITION]:
            # VAT era formats
            fy_start = random.randint(2010, 2017)
            fy_end = (fy_start + 1) % 100
            patterns = [
                f"VAT/{fy_start}-{fy_end:02d}/{seq:05d}",
                f"INV-{fy_start % 100:02d}{fy_end:02d}-{seq:06d}",
                f"TAX/{seq:06d}",
            ]
            return random.choice(patterns)

        elif era == DocumentEra.GST_ERA:
            # GST format with structured numbering
            fy_start = random.randint(2017, 2020)
            fy_end = (fy_start + 1) % 100
            patterns = [
                f"GST/{fy_start}-{fy_end:02d}/{seq:06d}",
                f"INV-{random.choice(['A', 'B', 'MH'])}-{seq:08d}",
                f"SI/{fy_start % 100:02d}{fy_end:02d}/{seq:05d}",
            ]
            return random.choice(patterns)

        else:  # EINVOICE_ERA
            # E-invoice format with alphanumeric
            fy = random.randint(2020, 2024)
            return f"INV/{fy}/{random.choice(['A', 'B', 'C'])}{seq:08d}"

    def generate_gstin(self, state_code: str = "27") -> str:
        """Generate a valid format GSTIN."""
        # Format: 2-digit state + 10-char PAN + 1 entity + Z + checksum
        pan = self._generate_pan_format()
        entity = random.choice(["1", "2", "3", "Z"])
        return f"{state_code}{pan}{entity}Z{random.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')}"

    def _generate_pan_format(self) -> str:
        """Generate PAN-like format."""
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        return (
            "".join(random.choices(letters, k=3))
            + random.choice("PCHATBLJGF")
            + random.choice(letters)
            + "".join(random.choices("0123456789", k=4))
            + random.choice(letters)
        )

    def generate_irn(self) -> str:
        """Generate e-invoice IRN (Invoice Reference Number)."""
        # 64-character hash format
        chars = "0123456789abcdef"
        return "".join(random.choices(chars, k=64))

    def generate_tin(self, state_code: str = "27") -> str:
        """Generate pre-GST TIN (Tax Identification Number)."""
        return f"{state_code}{random.randint(100000000, 999999999)}"


class TypographyTimelineGenerator:
    """Generates era-appropriate typography settings."""

    ERA_FONTS = {
        DocumentEra.PRE_1990: {
            "primary": ["Courier", "Pica", "Elite"],
            "secondary": ["Courier"],
            "handwritten": True,
            "font_size_range": (10, 12),
            "line_spacing": 1.0,
            "alignment": "left",
        },
        DocumentEra.EARLY_COMPUTER_1990S: {
            "primary": ["Courier New", "Fixedsys", "Terminal"],
            "secondary": ["MS Sans Serif"],
            "handwritten": False,
            "font_size_range": (10, 14),
            "line_spacing": 1.0,
            "alignment": "left",
        },
        DocumentEra.WINDOWS_ERA_2000S: {
            "primary": ["Arial", "Times New Roman", "Verdana"],
            "secondary": ["Calibri", "Tahoma"],
            "handwritten": False,
            "font_size_range": (10, 14),
            "line_spacing": 1.15,
            "alignment": "left",
        },
        DocumentEra.PRE_GST: {
            "primary": ["Arial", "Times New Roman", "Calibri"],
            "secondary": ["Verdana", "Georgia"],
            "handwritten": False,
            "font_size_range": (9, 12),
            "line_spacing": 1.15,
            "alignment": "justified",
        },
        DocumentEra.GST_ERA: {
            "primary": ["Calibri", "Arial", "Roboto"],
            "secondary": ["Open Sans", "Segoe UI"],
            "handwritten": False,
            "font_size_range": (8, 11),
            "line_spacing": 1.2,
            "alignment": "justified",
        },
        DocumentEra.EINVOICE_ERA: {
            "primary": ["Roboto", "Inter", "SF Pro"],
            "secondary": ["Open Sans", "Noto Sans"],
            "handwritten": False,
            "font_size_range": (8, 11),
            "line_spacing": 1.25,
            "alignment": "justified",
        },
    }

    def get_typography_config(self, era: DocumentEra) -> Dict[str, Any]:
        """Get typography configuration for an era."""
        config = self.ERA_FONTS.get(era, self.ERA_FONTS[DocumentEra.GST_ERA])
        return {
            **config,
            "primary_font": random.choice(config["primary"]),
            "secondary_font": random.choice(config["secondary"]),
            "font_size": random.randint(*config["font_size_range"]),
        }


class DateFormatTimelineGenerator:
    """Generates era-appropriate date formats."""

    ERA_DATE_FORMATS = {
        DocumentEra.PRE_1990: ["{d}/{m}/{y}", "{d}-{m}-{y}", "{d}.{m}.{y}", "{day} {month_name} {year}"],
        DocumentEra.EARLY_COMPUTER_1990S: ["{d}/{m}/{yy}", "{dd}/{mm}/{yy}", "{dd}-{mm}-{yy}", "{d}-{month_abbr}-{yy}"],
        DocumentEra.WINDOWS_ERA_2000S: ["{dd}/{mm}/{yyyy}", "{dd}-{mm}-{yyyy}", "{d}-{month_abbr}-{yyyy}", "{month_abbr} {d}, {yyyy}"],
        DocumentEra.PRE_GST: ["{dd}/{mm}/{yyyy}", "{dd}-{mm}-{yyyy}", "{dd}.{mm}.{yyyy}"],
        DocumentEra.GST_ERA: ["{dd}/{mm}/{yyyy}", "{dd}-{mm}-{yyyy}", "{dd}-{month_abbr}-{yyyy}"],
        DocumentEra.EINVOICE_ERA: [
            "{dd}/{mm}/{yyyy}",
            "{yyyy}-{mm}-{dd}",  # ISO format becoming common
            "{dd}-{month_abbr}-{yyyy}",
        ],
    }

    MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

    MONTH_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    def format_date(self, dt: date, era: DocumentEra) -> str:
        """Format date according to era conventions."""
        formats = self.ERA_DATE_FORMATS.get(era, ["{dd}/{mm}/{yyyy}"])
        fmt = random.choice(formats)

        return fmt.format(
            d=dt.day,
            dd=f"{dt.day:02d}",
            m=dt.month,
            mm=f"{dt.month:02d}",
            y=dt.year % 100,
            yy=f"{dt.year % 100:02d}",
            year=dt.year,
            yyyy=dt.year,
            day=dt.day,
            month_name=self.MONTH_NAMES[dt.month - 1],
            month_abbr=self.MONTH_ABBR[dt.month - 1],
        )


class TerminologyTimelineGenerator:
    """Generates era-appropriate business terminology."""

    ERA_TERMINOLOGY = {
        DocumentEra.PRE_1990: {
            "invoice": ["Cash Memo", "Bill", "Sales Slip"],
            "customer": ["Party", "Buyer", "Customer"],
            "total": ["Grand Total", "Net Amount", "Total Rs."],
            "tax": ["Sales Tax", "S.Tax", "Tax"],
            "discount": ["Less:", "Discount", "Rebate"],
            "signature": ["For", "Sd/-", "Authorised Signatory"],
            "terms": ["E. & O.E.", "Subject to jurisdiction", "Goods once sold"],
        },
        DocumentEra.EARLY_COMPUTER_1990S: {
            "invoice": ["Tax Invoice", "Bill/Invoice", "Sales Invoice"],
            "customer": ["Party Name", "Customer", "M/s."],
            "total": ["Grand Total", "Net Payable", "Total Amount"],
            "tax": ["Sales Tax", "VAT", "Tax @"],
            "discount": ["Discount", "Less: Discount", "Trade Discount"],
            "signature": ["For", "Authorised Signatory", "E. & O.E."],
            "terms": ["E. & O.E.", "Terms & Conditions Apply"],
        },
        DocumentEra.PRE_GST: {
            "invoice": ["Tax Invoice", "VAT Invoice", "Retail Invoice"],
            "customer": ["Bill To", "Customer Details", "Buyer"],
            "total": ["Total", "Net Amount", "Grand Total"],
            "tax": ["VAT", "CST", "Service Tax", "VAT @"],
            "discount": ["Discount", "Cash Discount", "Trade Discount"],
            "signature": ["Authorised Signatory", "For", "Prop./Partner"],
            "terms": ["E. & O.E.", "Subject to Terms", "Payment Terms"],
        },
        DocumentEra.GST_ERA: {
            "invoice": ["Tax Invoice", "Invoice", "GST Invoice"],
            "customer": ["Bill To", "Details of Receiver", "Billed To"],
            "total": ["Total", "Invoice Total", "Grand Total"],
            "tax": ["CGST", "SGST", "IGST", "GST @"],
            "discount": ["Discount", "Trade Discount"],
            "signature": ["Authorised Signatory", "For", "Common Seal"],
            "terms": ["E. & O.E.", "This is a Computer Generated Invoice"],
        },
        DocumentEra.EINVOICE_ERA: {
            "invoice": ["e-Invoice", "Tax Invoice", "Electronic Invoice"],
            "customer": ["Bill To", "Buyer Details", "Ship To"],
            "total": ["Invoice Value", "Total", "Amount Payable"],
            "tax": ["CGST", "SGST", "IGST"],
            "discount": ["Discount"],
            "signature": ["Digitally Signed", "Authorised Signatory", "e-Sign"],
            "terms": ["This is a computer generated e-Invoice", "IRN Generated", "Digitally signed document"],
        },
    }

    def get_term(self, term_type: str, era: DocumentEra) -> str:
        """Get an era-appropriate term."""
        terms = self.ERA_TERMINOLOGY.get(era, self.ERA_TERMINOLOGY[DocumentEra.GST_ERA])
        options = terms.get(term_type, [term_type.title()])
        return random.choice(options)

    def get_all_terms(self, era: DocumentEra) -> Dict[str, str]:
        """Get all terms for an era."""
        terms = self.ERA_TERMINOLOGY.get(era, self.ERA_TERMINOLOGY[DocumentEra.GST_ERA])
        return {k: random.choice(v) for k, v in terms.items()}


class LayoutTimelineGenerator:
    """Generates era-appropriate document layouts."""

    ERA_LAYOUTS = {
        DocumentEra.PRE_1990: {
            "header_style": "simple",
            "has_letterhead": False,
            "logo_position": None,
            "column_layout": "single",
            "border_style": "ruled_lines",
            "table_style": "underlined",
            "margin_cm": (2.5, 2.5, 2.5, 2.5),  # top, right, bottom, left
            "paper_size": "legal",
        },
        DocumentEra.EARLY_COMPUTER_1990S: {
            "header_style": "dot_matrix_banner",
            "has_letterhead": True,
            "logo_position": "top_left_text",
            "column_layout": "single",
            "border_style": "box_drawing",
            "table_style": "ascii_table",
            "margin_cm": (2.0, 1.5, 2.0, 1.5),
            "paper_size": "a4",
        },
        DocumentEra.WINDOWS_ERA_2000S: {
            "header_style": "graphic",
            "has_letterhead": True,
            "logo_position": "top_center",
            "column_layout": "two_column",
            "border_style": "simple_box",
            "table_style": "bordered_table",
            "margin_cm": (2.0, 2.0, 2.0, 2.0),
            "paper_size": "a4",
        },
        DocumentEra.PRE_GST: {
            "header_style": "professional",
            "has_letterhead": True,
            "logo_position": "top_left",
            "column_layout": "multi_column",
            "border_style": "modern",
            "table_style": "alternating_rows",
            "margin_cm": (1.5, 1.5, 1.5, 1.5),
            "paper_size": "a4",
        },
        DocumentEra.GST_ERA: {
            "header_style": "compliant",
            "has_letterhead": True,
            "logo_position": "top_left",
            "column_layout": "gst_format",
            "border_style": "clean",
            "table_style": "gst_table",
            "margin_cm": (1.0, 1.0, 1.0, 1.0),
            "paper_size": "a4",
        },
        DocumentEra.EINVOICE_ERA: {
            "header_style": "minimal",
            "has_letterhead": True,
            "logo_position": "top_left",
            "column_layout": "einvoice_format",
            "border_style": "minimal",
            "table_style": "modern_table",
            "margin_cm": (1.0, 1.0, 1.5, 1.0),
            "paper_size": "a4",
            "qr_position": "top_right",
            "irn_position": "footer",
        },
    }

    def get_layout_config(self, era: DocumentEra) -> Dict[str, Any]:
        """Get layout configuration for an era."""
        return self.ERA_LAYOUTS.get(era, self.ERA_LAYOUTS[DocumentEra.GST_ERA])


class EInvoiceFeatureGenerator:
    """Generates e-invoice specific features."""

    def __init__(self):
        self.number_gen = DocumentNumberGenerator()

    def generate_einvoice_data(self) -> Dict[str, Any]:
        """Generate complete e-invoice metadata."""
        ack_date = datetime.now()

        return {
            "irn": self.number_gen.generate_irn(),
            "ack_no": f"1{random.randint(10000000000, 99999999999)}",
            "ack_date": ack_date.strftime("%d/%m/%Y %H:%M:%S"),
            "signed_invoice": self._generate_signed_invoice_hash(),
            "signed_qr_code": self._generate_qr_payload(),
            "valid": True,
            "portal": "https://einvoice1.gst.gov.in",
        }

    def _generate_signed_invoice_hash(self) -> str:
        """Generate a mock signed invoice hash."""
        import base64

        random_bytes = bytes([random.randint(0, 255) for _ in range(256)])
        return base64.b64encode(random_bytes).decode()[:256]

    def _generate_qr_payload(self) -> Dict[str, str]:
        """Generate QR code payload for e-invoice."""
        return {
            "sellerGstin": self.number_gen.generate_gstin(),
            "buyerGstin": self.number_gen.generate_gstin("29"),
            "docNo": f"INV/{datetime.now().year}/{random.randint(1, 99999):05d}",
            "docTyp": "INV",
            "docDt": datetime.now().strftime("%d/%m/%Y"),
            "totInvVal": round(random.uniform(10000, 500000), 2),
            "itemCnt": random.randint(1, 50),
            "mainHsnCode": f"{random.randint(1, 99):02d}{random.randint(0, 99):02d}",
            "irn": self.number_gen.generate_irn(),
        }


class TimePeriodAuthenticityGenerator:
    """
    Main class for generating time-period authentic documents.

    Combines all era-specific generators to produce consistent,
    historically accurate document characteristics.
    """

    def __init__(self, config: TimePeriodConfig = None):
        self.config = config or TimePeriodConfig()

        # Initialize sub-generators
        self.tax_gen = TaxStructureGenerator(self.config)
        self.number_gen = DocumentNumberGenerator(self.config)
        self.typography_gen = TypographyTimelineGenerator()
        self.date_gen = DateFormatTimelineGenerator()
        self.term_gen = TerminologyTimelineGenerator()
        self.layout_gen = LayoutTimelineGenerator()
        self.einvoice_gen = EInvoiceFeatureGenerator()

    def determine_era(self, document_date: date = None) -> DocumentEra:
        """Determine the appropriate era for a given date."""
        if self.config.target_era:
            return self.config.target_era

        dt = document_date or self.config.document_date or date.today()

        if dt.year < 1990:
            return DocumentEra.PRE_1990
        elif dt.year < 2000:
            return DocumentEra.EARLY_COMPUTER_1990S
        elif dt.year < 2017:
            if dt.year < 2010:
                return DocumentEra.WINDOWS_ERA_2000S
            return DocumentEra.PRE_GST
        elif dt.year == 2017 and dt.month <= 9:
            return DocumentEra.GST_TRANSITION
        elif dt.year < 2020 or (dt.year == 2020 and dt.month < 10):
            return DocumentEra.GST_ERA
        else:
            return DocumentEra.EINVOICE_ERA

    def generate_authentic_document_config(self, document_date: date = None) -> Dict[str, Any]:
        """Generate complete era-authentic document configuration."""
        era = self.determine_era(document_date)
        dt = document_date or date.today()

        config = {
            "era": era.value,
            "document_date": dt.isoformat(),
            "formatted_date": self.date_gen.format_date(dt, era),
            # Typography
            "typography": self.typography_gen.get_typography_config(era),
            # Layout
            "layout": self.layout_gen.get_layout_config(era),
            # Terminology
            "terms": self.term_gen.get_all_terms(era),
            # Document numbers
            "invoice_number": self.number_gen.generate_invoice_number(era),
            # Era-specific features
            "features": self._get_era_features(era),
        }

        # Add tax registration numbers
        if era in [DocumentEra.GST_ERA, DocumentEra.EINVOICE_ERA, DocumentEra.GST_TRANSITION]:
            config["seller_gstin"] = self.number_gen.generate_gstin()
            config["buyer_gstin"] = self.number_gen.generate_gstin("29")
        else:
            config["seller_tin"] = self.number_gen.generate_tin()

        # Add e-invoice data for that era
        if era == DocumentEra.EINVOICE_ERA:
            config["einvoice"] = self.einvoice_gen.generate_einvoice_data()

        return config

    def _get_era_features(self, era: DocumentEra) -> Dict[str, bool]:
        """Get available features for an era."""
        return {
            "has_qr_code": era in [DocumentEra.EINVOICE_ERA, DocumentEra.GST_ERA],
            "has_irn": era == DocumentEra.EINVOICE_ERA,
            "has_digital_signature": era == DocumentEra.EINVOICE_ERA,
            "has_barcode": era in [DocumentEra.WINDOWS_ERA_2000S, DocumentEra.PRE_GST, DocumentEra.GST_ERA, DocumentEra.EINVOICE_ERA],
            "has_gstin": era in [DocumentEra.GST_ERA, DocumentEra.EINVOICE_ERA, DocumentEra.GST_TRANSITION],
            "has_tin": era in [DocumentEra.PRE_GST, DocumentEra.WINDOWS_ERA_2000S],
            "has_hsn_sac": era in [DocumentEra.GST_ERA, DocumentEra.EINVOICE_ERA],
            "color_printing": era not in [DocumentEra.PRE_1990, DocumentEra.EARLY_COMPUTER_1990S],
            "computer_generated": era != DocumentEra.PRE_1990,
        }

    def generate_tax_breakdown(self, amount: float, document_date: date = None, is_interstate: bool = False) -> Dict[str, Any]:
        """Generate era-appropriate tax breakdown."""
        era = self.determine_era(document_date)

        if era in [DocumentEra.PRE_1990, DocumentEra.EARLY_COMPUTER_1990S]:
            # Simple sales tax
            rate = random.choice([4, 8, 10, 12])
            tax = amount * rate / 100
            return {
                "taxable_amount": amount,
                "tax_type": "Sales Tax",
                "taxes": [{"name": "Sales Tax", "rate": rate, "amount": round(tax, 2)}],
                "total_tax": round(tax, 2),
                "grand_total": round(amount + tax, 2),
            }

        elif era in [DocumentEra.WINDOWS_ERA_2000S, DocumentEra.PRE_GST]:
            return self.tax_gen.generate_pre_gst_taxes(amount, is_interstate=is_interstate)

        elif era == DocumentEra.GST_TRANSITION:
            return self.tax_gen.generate_transition_period_taxes(amount)

        else:  # GST_ERA, EINVOICE_ERA
            return self.tax_gen.generate_gst_taxes(amount, is_interstate)

    def validate_authenticity(self, document_config: Dict[str, Any], document_date: date = None) -> List[str]:
        """Validate document config for anachronisms."""
        warnings = []
        era = self.determine_era(document_date)
        features = self._get_era_features(era)

        # Check for anachronistic features
        if document_config.get("has_qr_code") and not features["has_qr_code"]:
            warnings.append(f"QR codes are anachronistic for {era.value}")

        if document_config.get("gstin") and not features["has_gstin"]:
            warnings.append(f"GSTIN format is anachronistic for {era.value}")

        if document_config.get("irn") and not features["has_irn"]:
            warnings.append(f"e-Invoice IRN is anachronistic for {era.value}")

        return warnings


# Factory function
def create_time_period_generator(target_era: DocumentEra = None, document_date: date = None, **kwargs) -> TimePeriodAuthenticityGenerator:
    """Factory function to create a time period generator."""
    config = TimePeriodConfig(target_era=target_era, document_date=document_date, **kwargs)
    return TimePeriodAuthenticityGenerator(config)


# Convenience functions
def get_era_for_date(dt: date) -> DocumentEra:
    """Quick helper to determine era for a date."""
    gen = TimePeriodAuthenticityGenerator()
    return gen.determine_era(dt)


def generate_authentic_config(dt: date = None) -> Dict[str, Any]:
    """Quick helper to generate authentic config for a date."""
    gen = TimePeriodAuthenticityGenerator()
    return gen.generate_authentic_document_config(dt)
