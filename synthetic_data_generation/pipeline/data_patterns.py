"""
Realistic Data Patterns Module - Generates consistent business data patterns.

Provides:
- Recurring vendor patterns (consistent quirks across invoices)
- Price evolution (gradual price changes over time)
- Seasonal quantities (bulk orders before festivals)
- Payment patterns (payment cycles, delays)
- Address corrections (old struck, new stamped)
- GST transition artifacts (TIN→GSTIN)
- Credit-debit chains (CN referencing invoices)

Tools: Faker, Jinja, datetime, NumPy
"""

import hashlib
import json
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple, Union


class PatternType(Enum):
    """Types of data patterns."""

    RECURRING_VENDOR = "recurring_vendor"
    PRICE_EVOLUTION = "price_evolution"
    SEASONAL_QUANTITY = "seasonal_quantity"
    PAYMENT_CYCLE = "payment_cycle"
    ADDRESS_CORRECTION = "address_correction"
    GST_TRANSITION = "gst_transition"
    CREDIT_DEBIT_CHAIN = "credit_debit_chain"
    INVOICE_SERIES = "invoice_series"
    CUSTOMER_HISTORY = "customer_history"


class Season(Enum):
    """Indian business seasons."""

    DIWALI = "diwali"  # Oct-Nov
    HOLI = "holi"  # Feb-Mar
    NEW_YEAR = "new_year"  # Dec-Jan
    MONSOON = "monsoon"  # Jul-Sep
    SUMMER = "summer"  # Apr-Jun
    REGULAR = "regular"


@dataclass
class DataPatternConfig:
    """Configuration for data pattern generation."""

    vendor_consistency: float = 0.9
    price_drift_rate: float = 0.02
    seasonal_boost_factor: float = 1.5
    payment_delay_probability: float = 0.3
    address_change_probability: float = 0.05
    gst_transition_probability: float = 0.05

    base_year: int = 2024
    fiscal_year_start_month: int = 4

    seed: Optional[int] = None


@dataclass
class VendorFingerprint:
    """Unique characteristics of a vendor that persist across documents."""

    vendor_id: str
    trade_name: str
    gstin: str

    invoice_prefix: str
    invoice_number_format: str
    date_format: str

    address_style: str
    phone_format: str

    typical_discount_rate: float
    typical_payment_terms: int

    quirks: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PriceHistory:
    """Price history for a product."""

    product_id: str
    base_price: float
    price_changes: List[Tuple[datetime, float]] = field(default_factory=list)
    seasonal_adjustments: Dict[str, float] = field(default_factory=dict)


class VendorPatternGenerator:
    """
    Generates consistent vendor patterns across documents.

    Ensures the same vendor has consistent:
    - Invoice numbering style
    - Date format preferences
    - Address formatting
    - Discount patterns
    - Payment terms
    """

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

        self._vendor_cache: Dict[str, VendorFingerprint] = {}

        self._invoice_prefixes = ["INV", "BILL", "TAX", "GST", "SI", "TI", "SAL", "RET", "", "INV/", "BILL/", "SI-", "TI-"]

        self._number_formats = [
            "{prefix}{year:04d}{month:02d}{seq:04d}",
            "{prefix}/{year:04d}-{month:02d}/{seq:04d}",
            "{prefix}-{year:02d}{month:02d}-{seq:05d}",
            "{prefix}{seq:06d}",
            "{prefix}/{fyear}/{seq:05d}",
            "{seq:08d}",
        ]

        self._date_formats = [
            "%d/%m/%Y",
            "%d-%m-%Y",
            "%d.%m.%Y",
            "%Y-%m-%d",
            "%d %b %Y",
            "%d-%b-%Y",
            "%d/%m/%y",
        ]

        self._address_styles = [
            "full",
            "abbreviated",
            "minimal",
            "formal",
        ]

    def get_vendor_fingerprint(self, vendor_id: str, vendor_info: Dict[str, Any]) -> VendorFingerprint:
        """Get or create a consistent vendor fingerprint."""
        if vendor_id in self._vendor_cache:
            return self._vendor_cache[vendor_id]

        hash_seed = int(hashlib.md5(vendor_id.encode()).hexdigest()[:8], 16)
        rng = random.Random(hash_seed)

        fingerprint = VendorFingerprint(
            vendor_id=vendor_id,
            trade_name=vendor_info.get("trade_name", f"Vendor {vendor_id}"),
            gstin=vendor_info.get("gstin", ""),
            invoice_prefix=rng.choice(self._invoice_prefixes),
            invoice_number_format=rng.choice(self._number_formats),
            date_format=rng.choice(self._date_formats),
            address_style=rng.choice(self._address_styles),
            phone_format=rng.choice(
                [
                    "{code}-{number}",
                    "+91 {code} {number}",
                    "{code}{number}",
                    "({code}) {number}",
                ]
            ),
            typical_discount_rate=rng.choice([0, 0, 2, 5, 10, 15]) / 100,
            typical_payment_terms=rng.choice([7, 15, 30, 45, 60, 90]),
            quirks={
                "always_round_amounts": rng.random() < 0.3,
                "prefers_credit_note": rng.random() < 0.2,
                "includes_transport": rng.random() < 0.4,
                "manual_invoice_style": rng.random() < 0.1,
                "uses_abbreviations": rng.random() < 0.5,
                "includes_bank_details": rng.random() < 0.7,
            },
        )

        self._vendor_cache[vendor_id] = fingerprint
        return fingerprint

    def generate_invoice_number(self, fingerprint: VendorFingerprint, date: datetime, sequence: int) -> str:
        """Generate invoice number using vendor's consistent format."""
        year = date.year
        month = date.month
        fyear = f"{year % 100}-{(year + 1) % 100}" if month >= 4 else f"{(year - 1) % 100}-{year % 100}"

        try:
            invoice_num = fingerprint.invoice_number_format.format(
                prefix=fingerprint.invoice_prefix, year=year, month=month, seq=sequence, fyear=fyear
            )
        except (KeyError, ValueError):
            invoice_num = f"{fingerprint.invoice_prefix}{sequence:06d}"

        return invoice_num

    def format_date(self, fingerprint: VendorFingerprint, date: datetime) -> str:
        """Format date using vendor's preferred format."""
        return date.strftime(fingerprint.date_format)

    def apply_vendor_quirks(self, fingerprint: VendorFingerprint, document_data: Dict[str, Any]) -> Dict[str, Any]:
        """Apply vendor-specific quirks to document data."""
        result = document_data.copy()

        if fingerprint.quirks.get("always_round_amounts"):
            if "total_amount" in result:
                result["total_amount"] = round(result["total_amount"])
            if "line_items" in result:
                for item in result["line_items"]:
                    if "amount" in item:
                        item["amount"] = round(item["amount"])

        if fingerprint.quirks.get("uses_abbreviations"):
            if "address" in result:
                result["address"] = self._abbreviate_address(result["address"])

        if fingerprint.typical_discount_rate > 0:
            if "discount_rate" not in result or result["discount_rate"] == 0:
                result["discount_rate"] = fingerprint.typical_discount_rate

        return result

    def _abbreviate_address(self, address: str) -> str:
        """Apply common abbreviations to address."""
        abbreviations = {
            "Road": "Rd",
            "Street": "St",
            "Nagar": "Ngr",
            "Market": "Mkt",
            "Building": "Bldg",
            "Floor": "Flr",
            "Complex": "Cmplx",
            "Industrial": "Ind",
            "Estate": "Est",
        }

        for full, abbr in abbreviations.items():
            address = address.replace(full, abbr)

        return address


class PriceEvolutionGenerator:
    """
    Generates realistic price evolution over time.

    Features:
    - Gradual price drift
    - Seasonal adjustments
    - Inflation modeling
    - Bulk discount patterns
    """

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

        self._price_histories: Dict[str, PriceHistory] = {}

    def get_price_at_date(self, product_id: str, base_price: float, date: datetime, quantity: int = 1) -> Tuple[float, Dict[str, Any]]:
        """Get product price at a specific date."""
        if product_id not in self._price_histories:
            self._price_histories[product_id] = PriceHistory(
                product_id=product_id,
                base_price=base_price,
            )

        history = self._price_histories[product_id]

        months_since_base = (date.year - self.config.base_year) * 12 + date.month
        drift = 1 + (self.config.price_drift_rate * months_since_base / 12)

        seasonal_factor = self._get_seasonal_factor(product_id, date)

        random.seed(hash(f"{product_id}_{date.year}_{date.month}"))
        monthly_variance = random.uniform(0.98, 1.02)

        price = base_price * drift * seasonal_factor * monthly_variance

        bulk_discount = 0
        if quantity >= 100:
            bulk_discount = 0.10
        elif quantity >= 50:
            bulk_discount = 0.05
        elif quantity >= 20:
            bulk_discount = 0.02

        final_price = price * (1 - bulk_discount)

        return round(final_price, 2), {
            "base_price": base_price,
            "drift_factor": drift,
            "seasonal_factor": seasonal_factor,
            "bulk_discount": bulk_discount,
            "final_price": final_price,
        }

    def _get_seasonal_factor(self, product_id: str, date: datetime) -> float:
        """Get seasonal price adjustment factor."""
        month = date.month

        hash_seed = hash(product_id) % 1000
        is_seasonal_product = hash_seed < 300

        if not is_seasonal_product:
            return 1.0

        if month in [10, 11]:
            return 1.15
        elif month == 12:
            return 1.10
        elif month in [7, 8, 9]:
            return 0.95
        elif month in [4, 5]:
            return 1.05

        return 1.0


class SeasonalQuantityGenerator:
    """
    Generates seasonal quantity patterns.

    Features:
    - Festival bulk orders
    - Monsoon slowdown
    - Year-end inventory buildup
    - Quarter-end patterns
    """

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

    def get_current_season(self, date: datetime) -> Season:
        """Determine current business season."""
        month = date.month
        day = date.day

        if month == 10 and day >= 15 or month == 11 and day <= 15:
            return Season.DIWALI
        elif month == 3 and day >= 1 and day <= 20:
            return Season.HOLI
        elif month == 12 and day >= 20 or month == 1 and day <= 10:
            return Season.NEW_YEAR
        elif month in [7, 8, 9]:
            return Season.MONSOON
        elif month in [4, 5, 6]:
            return Season.SUMMER

        return Season.REGULAR

    def adjust_quantity(self, base_quantity: int, date: datetime, product_category: str) -> Tuple[int, Dict[str, Any]]:
        """Adjust quantity based on season and product category."""
        season = self.get_current_season(date)

        seasonal_products = {
            "gift_items": {Season.DIWALI: 3.0, Season.HOLI: 1.5, Season.NEW_YEAR: 2.0},
            "sweets": {Season.DIWALI: 4.0, Season.HOLI: 2.0},
            "colors": {Season.HOLI: 5.0},
            "electronics": {Season.DIWALI: 2.0, Season.NEW_YEAR: 1.5},
            "textiles": {Season.DIWALI: 2.5, Season.NEW_YEAR: 1.3},
            "construction": {Season.MONSOON: 0.6, Season.SUMMER: 0.8},
            "agriculture": {Season.MONSOON: 1.5},
        }

        category_factors = seasonal_products.get(product_category, {})
        factor = category_factors.get(season, 1.0)

        if season == Season.MONSOON and product_category not in ["agriculture", "umbrellas"]:
            factor = factor * 0.85

        day = date.day
        month = date.month

        if day >= 25:
            factor *= 1.2
        if month in [3, 6, 9, 12] and day >= 20:
            factor *= 1.3

        adjusted_quantity = int(base_quantity * factor)

        variance = random.uniform(0.9, 1.1)
        adjusted_quantity = int(adjusted_quantity * variance)

        return max(1, adjusted_quantity), {
            "season": season.value,
            "base_quantity": base_quantity,
            "seasonal_factor": factor,
            "adjusted_quantity": adjusted_quantity,
        }


class PaymentPatternGenerator:
    """
    Generates realistic payment patterns.

    Features:
    - Payment cycles
    - Delay patterns
    - Partial payments
    - Credit utilization
    """

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

        self._customer_payment_profiles: Dict[str, Dict] = {}

    def get_customer_payment_profile(self, customer_id: str) -> Dict[str, Any]:
        """Get or create customer payment profile."""
        if customer_id in self._customer_payment_profiles:
            return self._customer_payment_profiles[customer_id]

        hash_seed = int(hashlib.md5(customer_id.encode()).hexdigest()[:8], 16)
        rng = random.Random(hash_seed)

        profile = {
            "typical_payment_terms": rng.choice([7, 15, 30, 45, 60, 90]),
            "average_delay_days": rng.choice([0, 0, 0, 5, 10, 15, 30]),
            "partial_payment_probability": rng.uniform(0, 0.2),
            "payment_mode_preference": rng.choice(["bank_transfer", "cheque", "upi", "cash", "demand_draft"]),
            "credit_utilization": rng.uniform(0.3, 0.9),
        }

        self._customer_payment_profiles[customer_id] = profile
        return profile

    def generate_payment_date(self, invoice_date: datetime, customer_id: str, amount: float) -> Tuple[datetime, Dict[str, Any]]:
        """Generate expected payment date for customer."""
        profile = self.get_customer_payment_profile(customer_id)

        base_due_date = invoice_date + timedelta(days=profile["typical_payment_terms"])

        delay_days = 0
        if random.random() < self.config.payment_delay_probability:
            delay_days = int(random.gauss(profile["average_delay_days"], profile["average_delay_days"] / 2))
            delay_days = max(0, delay_days)

        payment_date = base_due_date + timedelta(days=delay_days)

        is_partial = random.random() < profile["partial_payment_probability"]
        payment_amount = amount * random.uniform(0.3, 0.7) if is_partial else amount

        return payment_date, {
            "due_date": base_due_date,
            "payment_date": payment_date,
            "delay_days": delay_days,
            "is_partial": is_partial,
            "payment_amount": round(payment_amount, 2),
            "payment_mode": profile["payment_mode_preference"],
        }


class GSTTransitionGenerator:
    """
    Generates GST transition artifacts.

    Features:
    - Pre-GST formats (VAT, CST, Service Tax)
    - Transition period (Jul 2017)
    - GSTIN provisional to permanent
    """

    GST_IMPLEMENTATION_DATE = datetime(2017, 7, 1)

    TAX_REGIMES = {
        "pre_gst": {
            "start": datetime(2010, 1, 1),
            "end": datetime(2017, 6, 30),
            "tax_types": ["VAT", "CST", "Excise", "Service Tax"],
            "id_field": "TIN",
        },
        "gst_transition": {
            "start": datetime(2017, 7, 1),
            "end": datetime(2017, 12, 31),
            "tax_types": ["CGST", "SGST", "IGST"],
            "id_field": "GSTIN (Provisional)",
        },
        "gst_stable": {
            "start": datetime(2018, 1, 1),
            "end": None,
            "tax_types": ["CGST", "SGST", "IGST", "Cess"],
            "id_field": "GSTIN",
        },
    }

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()

    def get_tax_regime(self, date: datetime) -> Dict[str, Any]:
        """Get applicable tax regime for date."""
        if date < self.GST_IMPLEMENTATION_DATE:
            return {
                "regime": "pre_gst",
                **self.TAX_REGIMES["pre_gst"],
            }
        elif date <= datetime(2017, 12, 31):
            return {
                "regime": "gst_transition",
                **self.TAX_REGIMES["gst_transition"],
            }
        else:
            return {
                "regime": "gst_stable",
                **self.TAX_REGIMES["gst_stable"],
            }

    def generate_tax_id(self, date: datetime, state_code: str) -> Tuple[str, str]:
        """Generate appropriate tax ID for the era."""
        regime = self.get_tax_regime(date)

        if regime["regime"] == "pre_gst":
            tin = f"{state_code}{random.randint(10000000000, 99999999999)}"
            return "TIN", tin

        elif regime["regime"] == "gst_transition":
            gstin = self._generate_gstin(state_code, provisional=True)
            return "GSTIN (Provisional)", gstin

        else:
            gstin = self._generate_gstin(state_code, provisional=False)
            return "GSTIN", gstin

    def _generate_gstin(self, state_code: str, provisional: bool = False) -> str:
        """Generate GSTIN format."""
        pan_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        pan = "".join(random.choices(pan_chars, k=5)) + f"{random.randint(1000, 9999)}" + random.choice(pan_chars)

        entity_code = "1" if not provisional else "Z"
        gstin_base = f"{state_code}{pan}{entity_code}Z"

        checksum = self._calculate_gstin_checksum(gstin_base)
        return gstin_base + checksum

    def _calculate_gstin_checksum(self, gstin_14: str) -> str:
        """Calculate GSTIN checksum."""
        chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        factor = 1
        total = 0

        for char in gstin_14:
            digit = chars.index(char)
            digit = (factor * digit) % 36
            factor = 1 if factor == 2 else 2
            digit = (digit // 36) + (digit % 36)
            total += digit

        remainder = total % 36
        check_digit = (36 - remainder) % 36
        return chars[check_digit]

    def apply_transition_artifacts(self, document_data: Dict[str, Any], date: datetime) -> Dict[str, Any]:
        """Apply era-appropriate artifacts to document."""
        result = document_data.copy()
        regime = self.get_tax_regime(date)

        result["tax_regime"] = regime["regime"]

        if regime["regime"] == "pre_gst":
            result["tax_types"] = ["VAT", "CST"]
            if "gstin" in result:
                result["tin"] = result.pop("gstin")[:13]

        elif regime["regime"] == "gst_transition":
            result["tax_types"] = ["CGST", "SGST", "IGST"]
            result["transition_note"] = "GST applicable from 01-07-2017"

            if random.random() < 0.3:
                result["legacy_tin"] = f"TIN: {random.randint(10000000000, 99999999999)}"

        return result


class CreditDebitChainGenerator:
    """
    Generates credit-debit document chains.

    Features:
    - Credit notes referencing invoices
    - Debit notes for additional charges
    - Amendment documents
    - Payment receipts linked to invoices
    """

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()
        if self.config.seed is not None:
            random.seed(self.config.seed)

        self._document_chains: Dict[str, List[Dict]] = {}

    def create_invoice_chain(self, invoice_number: str, invoice_date: datetime, invoice_amount: float, vendor_id: str) -> str:
        """Create a new document chain starting with an invoice."""
        chain_id = f"CHAIN_{vendor_id}_{invoice_number}"

        self._document_chains[chain_id] = [
            {
                "doc_type": "invoice",
                "doc_number": invoice_number,
                "date": invoice_date,
                "amount": invoice_amount,
                "running_balance": invoice_amount,
            }
        ]

        return chain_id

    def generate_credit_note(self, chain_id: str, reason: str, amount: float, date: datetime) -> Dict[str, Any]:
        """Generate credit note linked to invoice chain."""
        if chain_id not in self._document_chains:
            raise ValueError(f"Chain {chain_id} not found")

        chain = self._document_chains[chain_id]
        invoice = chain[0]

        cn_number = f"CN-{invoice['doc_number']}-{len(chain)}"

        running_balance = chain[-1]["running_balance"] - amount

        cn_doc = {
            "doc_type": "credit_note",
            "doc_number": cn_number,
            "date": date,
            "amount": amount,
            "running_balance": running_balance,
            "reference_invoice": invoice["doc_number"],
            "reference_date": invoice["date"],
            "reason": reason,
        }

        chain.append(cn_doc)

        return cn_doc

    def generate_debit_note(self, chain_id: str, reason: str, amount: float, date: datetime) -> Dict[str, Any]:
        """Generate debit note linked to invoice chain."""
        if chain_id not in self._document_chains:
            raise ValueError(f"Chain {chain_id} not found")

        chain = self._document_chains[chain_id]
        invoice = chain[0]

        dn_number = f"DN-{invoice['doc_number']}-{len(chain)}"

        running_balance = chain[-1]["running_balance"] + amount

        dn_doc = {
            "doc_type": "debit_note",
            "doc_number": dn_number,
            "date": date,
            "amount": amount,
            "running_balance": running_balance,
            "reference_invoice": invoice["doc_number"],
            "reference_date": invoice["date"],
            "reason": reason,
        }

        chain.append(dn_doc)

        return dn_doc

    def generate_payment_receipt(self, chain_id: str, amount: float, date: datetime, payment_mode: str = "bank_transfer") -> Dict[str, Any]:
        """Generate payment receipt linked to chain."""
        if chain_id not in self._document_chains:
            raise ValueError(f"Chain {chain_id} not found")

        chain = self._document_chains[chain_id]
        invoice = chain[0]

        receipt_number = f"REC-{invoice['doc_number']}-{len(chain)}"

        running_balance = max(0, chain[-1]["running_balance"] - amount)

        receipt_doc = {
            "doc_type": "payment_receipt",
            "doc_number": receipt_number,
            "date": date,
            "amount": amount,
            "running_balance": running_balance,
            "reference_invoice": invoice["doc_number"],
            "payment_mode": payment_mode,
        }

        chain.append(receipt_doc)

        return receipt_doc

    def get_chain_summary(self, chain_id: str) -> Dict[str, Any]:
        """Get summary of document chain."""
        if chain_id not in self._document_chains:
            return {}

        chain = self._document_chains[chain_id]

        return {
            "chain_id": chain_id,
            "original_invoice": chain[0]["doc_number"],
            "original_amount": chain[0]["amount"],
            "current_balance": chain[-1]["running_balance"],
            "num_documents": len(chain),
            "documents": [{"type": d["doc_type"], "number": d["doc_number"], "amount": d["amount"]} for d in chain],
        }


class DataPatternOrchestrator:
    """
    Orchestrates all data pattern generators.

    Provides unified interface for generating consistent business data.
    """

    def __init__(self, config: Optional[DataPatternConfig] = None):
        self.config = config or DataPatternConfig()

        self.vendor_patterns = VendorPatternGenerator(config)
        self.price_evolution = PriceEvolutionGenerator(config)
        self.seasonal_quantity = SeasonalQuantityGenerator(config)
        self.payment_patterns = PaymentPatternGenerator(config)
        self.gst_transition = GSTTransitionGenerator(config)
        self.credit_debit_chains = CreditDebitChainGenerator(config)

    def generate_invoice_with_patterns(
        self, vendor_id: str, vendor_info: Dict[str, Any], customer_id: str, products: List[Dict[str, Any]], date: datetime
    ) -> Dict[str, Any]:
        """Generate invoice with all applicable patterns."""
        fingerprint = self.vendor_patterns.get_vendor_fingerprint(vendor_id, vendor_info)

        sequence = random.randint(1, 99999)
        invoice_number = self.vendor_patterns.generate_invoice_number(fingerprint, date, sequence)

        line_items = []
        for product in products:
            base_qty = product.get("quantity", 1)
            adjusted_qty, qty_meta = self.seasonal_quantity.adjust_quantity(base_qty, date, product.get("category", "general"))

            base_price = product.get("price", 100)
            adjusted_price, price_meta = self.price_evolution.get_price_at_date(product.get("product_id", ""), base_price, date, adjusted_qty)

            line_items.append(
                {
                    **product,
                    "quantity": adjusted_qty,
                    "unit_price": adjusted_price,
                    "amount": adjusted_qty * adjusted_price,
                    "quantity_metadata": qty_meta,
                    "price_metadata": price_meta,
                }
            )

        total_amount = sum(item["amount"] for item in line_items)

        invoice_data = {
            "invoice_number": invoice_number,
            "invoice_date": self.vendor_patterns.format_date(fingerprint, date),
            "vendor": vendor_info,
            "customer_id": customer_id,
            "line_items": line_items,
            "total_amount": total_amount,
            "payment_terms": fingerprint.typical_payment_terms,
            "discount_rate": fingerprint.typical_discount_rate,
        }

        invoice_data = self.vendor_patterns.apply_vendor_quirks(fingerprint, invoice_data)

        invoice_data = self.gst_transition.apply_transition_artifacts(invoice_data, date)

        payment_date, payment_meta = self.payment_patterns.generate_payment_date(date, customer_id, total_amount)
        invoice_data["payment_metadata"] = payment_meta

        chain_id = self.credit_debit_chains.create_invoice_chain(invoice_number, date, total_amount, vendor_id)
        invoice_data["chain_id"] = chain_id

        return invoice_data
