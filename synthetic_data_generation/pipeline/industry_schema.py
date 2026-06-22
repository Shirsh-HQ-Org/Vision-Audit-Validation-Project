"""
industry_schema.py
------------------
Industry-specific document schemas and calculation engines.

Handles:
- Construction: Running account bills, retention money, defect liability
- Pharma: Batch expiry, cold chain, drug schedules
- Agriculture: Moisture deduction, grade premium, mandi cess
- Complex calculations: Multi-currency forex, RCM, ITC eligibility, TDS/TCS chains
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Tuple

# ── Industry Schema Definitions ───────────────────────────────────────────────

INDUSTRY_SCHEMAS = {
    "construction": {
        "document_types": ["running_account_bill", "work_order", "completion_certificate"],
        "specific_fields": {
            "running_account_bill_number": {"type": "string", "pattern": "RAB-{seq:04d}"},
            "ra_bill_percentage": {"type": "decimal", "range": [5, 100], "step": 5},
            "cumulative_billed": {"type": "decimal"},
            "previous_billed": {"type": "decimal"},
            "current_bill_value": {"type": "decimal"},
            "retention_money_percentage": {"type": "decimal", "default": 5.0},
            "retention_amount": {"type": "decimal"},
            "mobilization_advance": {"type": "decimal"},
            "advance_recovery": {"type": "decimal"},
            "defect_liability_period_months": {"type": "integer", "default": 12},
            "dlp_end_date": {"type": "date"},
            "performance_guarantee_percentage": {"type": "decimal", "default": 10.0},
            "labour_cess": {"type": "decimal", "rate": 1.0},
            "material_at_site": {"type": "decimal"},
            "work_completion_percentage": {"type": "decimal"},
        },
        "calculations": [
            "retention_money",
            "advance_recovery",
            "labour_cess",
            "net_payable_construction",
        ],
    },
    "pharma": {
        "document_types": ["pharma_invoice", "drug_memo", "cold_chain_challan"],
        "specific_fields": {
            "batch_number": {"type": "string", "pattern": "B{year}{month:02d}-{seq:04d}"},
            "manufacturing_date": {"type": "date"},
            "expiry_date": {"type": "date"},
            "shelf_life_months": {"type": "integer", "range": [6, 60]},
            "remaining_shelf_life_percentage": {"type": "decimal"},
            "drug_schedule": {"type": "enum", "values": ["H", "H1", "X", "G", "OTC"]},
            "cold_chain_required": {"type": "boolean"},
            "storage_temperature_min": {"type": "decimal"},
            "storage_temperature_max": {"type": "decimal"},
            "temperature_excursion_flag": {"type": "boolean"},
            "drug_license_number": {"type": "string"},
            "gst_rate_pharma": {"type": "decimal", "values": [0, 5, 12, 18]},
            "mrp": {"type": "decimal"},
            "ptr": {"type": "decimal"},  # Price to Retailer
            "pts": {"type": "decimal"},  # Price to Stockist
            "margin_percentage": {"type": "decimal"},
        },
        "calculations": [
            "shelf_life_validity",
            "margin_calculation",
            "cold_chain_compliance",
        ],
    },
    "agriculture": {
        "document_types": ["mandi_bill", "apmc_receipt", "agri_input_invoice"],
        "specific_fields": {
            "mandi_name": {"type": "string"},
            "mandi_license_number": {"type": "string"},
            "lot_number": {"type": "string", "pattern": "LOT-{date}-{seq:03d}"},
            "commodity_code": {"type": "string"},
            "commodity_grade": {"type": "enum", "values": ["FAQ", "A", "B", "C", "Reject"]},
            "moisture_content_percentage": {"type": "decimal", "range": [8, 20]},
            "standard_moisture_percentage": {"type": "decimal", "default": 12.0},
            "moisture_deduction_percentage": {"type": "decimal"},
            "foreign_matter_percentage": {"type": "decimal", "range": [0, 5]},
            "foreign_matter_deduction": {"type": "decimal"},
            "grade_premium_percentage": {"type": "decimal", "range": [-10, 15]},
            "mandi_cess_percentage": {"type": "decimal", "default": 1.0},
            "market_fee_percentage": {"type": "decimal", "default": 1.5},
            "rural_development_cess": {"type": "decimal", "default": 0.5},
            "commission_agent_percentage": {"type": "decimal", "default": 2.5},
            "weighment_charges": {"type": "decimal"},
            "loading_unloading_charges": {"type": "decimal"},
            "msp_applicable": {"type": "boolean"},
            "msp_rate": {"type": "decimal"},
            "regional_unit": {"type": "string"},
            "regional_quantity": {"type": "decimal"},
        },
        "calculations": [
            "moisture_deduction",
            "grade_adjustment",
            "mandi_cess_calculation",
            "net_payable_agriculture",
        ],
    },
    "healthcare": {
        "document_types": ["hospital_bill", "pharmacy_invoice", "diagnostic_report_invoice"],
        "specific_fields": {
            "patient_id": {"type": "string"},
            "admission_date": {"type": "date"},
            "discharge_date": {"type": "date"},
            "room_category": {"type": "enum", "values": ["General", "Semi-Private", "Private", "ICU", "NICU"]},
            "room_rent_per_day": {"type": "decimal"},
            "doctor_fees": {"type": "decimal"},
            "surgery_charges": {"type": "decimal"},
            "anesthesia_charges": {"type": "decimal"},
            "ot_charges": {"type": "decimal"},
            "medicine_charges": {"type": "decimal"},
            "consumables": {"type": "decimal"},
            "diagnostic_charges": {"type": "decimal"},
            "nursing_charges": {"type": "decimal"},
            "insurance_claim_number": {"type": "string"},
            "insurance_approved_amount": {"type": "decimal"},
            "co_payment_percentage": {"type": "decimal"},
            "patient_payable": {"type": "decimal"},
            "tpa_name": {"type": "string"},
        },
        "calculations": [
            "total_hospital_charges",
            "insurance_settlement",
            "patient_payable",
        ],
    },
    "logistics": {
        "document_types": ["freight_invoice", "lorry_receipt", "pod"],
        "specific_fields": {
            "lr_number": {"type": "string", "pattern": "LR-{year}-{seq:06d}"},
            "vehicle_number": {"type": "string"},
            "driver_name": {"type": "string"},
            "driver_license": {"type": "string"},
            "origin_city": {"type": "string"},
            "destination_city": {"type": "string"},
            "distance_km": {"type": "decimal"},
            "freight_rate_per_km": {"type": "decimal"},
            "freight_rate_per_ton": {"type": "decimal"},
            "weight_charged_kg": {"type": "decimal"},
            "volumetric_weight_kg": {"type": "decimal"},
            "chargeable_weight_kg": {"type": "decimal"},
            "loading_charges": {"type": "decimal"},
            "unloading_charges": {"type": "decimal"},
            "detention_charges": {"type": "decimal"},
            "detention_hours": {"type": "decimal"},
            "insurance_charges": {"type": "decimal"},
            "declared_value": {"type": "decimal"},
            "cod_amount": {"type": "decimal"},
            "cod_charges": {"type": "decimal"},
            "fuel_surcharge_percentage": {"type": "decimal"},
            "toll_charges": {"type": "decimal"},
            "eway_bill_number": {"type": "string"},
            "pod_received": {"type": "boolean"},
            "pod_date": {"type": "date"},
            "delivery_status": {"type": "enum", "values": ["In Transit", "Delivered", "Returned", "Damaged"]},
        },
        "calculations": [
            "freight_calculation",
            "detention_charges",
            "cod_calculation",
        ],
    },
}

# Tax deduction and collection rates
TDS_TCS_RATES = {
    "tds_194c_individual": 1.0,  # Contractor (individual)
    "tds_194c_other": 2.0,  # Contractor (other than individual)
    "tds_194j": 10.0,  # Professional fees
    "tds_194i_rent_land": 10.0,  # Rent (land/building)
    "tds_194i_rent_machinery": 2.0,  # Rent (machinery)
    "tds_194q": 0.1,  # Purchase of goods (>50L)
    "tcs_206c_scrap": 1.0,  # Sale of scrap
    "tcs_206c_minerals": 1.0,  # Sale of minerals
    "tcs_206c_goods": 0.1,  # Sale of goods (>50L)
}

# Forex conversion data
FOREX_RATES = {
    "USD": {"INR": 83.50, "name": "US Dollar"},
    "EUR": {"INR": 90.25, "name": "Euro"},
    "GBP": {"INR": 105.80, "name": "British Pound"},
    "JPY": {"INR": 0.55, "name": "Japanese Yen"},
    "AED": {"INR": 22.75, "name": "UAE Dirham"},
    "SGD": {"INR": 62.30, "name": "Singapore Dollar"},
    "CHF": {"INR": 94.50, "name": "Swiss Franc"},
}


@dataclass
class IndustryContext:
    """Context for industry-specific generation."""

    industry: str
    document_type: str
    specific_fields: Dict[str, Any] = field(default_factory=dict)
    calculations_applied: List[str] = field(default_factory=list)


@dataclass
class IndustrySchemaConfig:
    """Configuration for industry schema generation."""

    construction_enabled: bool = True
    pharma_enabled: bool = True
    agriculture_enabled: bool = True
    healthcare_enabled: bool = True
    logistics_enabled: bool = True
    complex_calculations_enabled: bool = True
    seed: int = 0


@dataclass
class ForexConversion:
    """Foreign exchange conversion details."""

    source_currency: str
    target_currency: str
    source_amount: Decimal
    exchange_rate: Decimal
    converted_amount: Decimal
    rate_date: date
    rate_source: str = "RBI Reference Rate"


@dataclass
class TaxDeduction:
    """Tax deduction/collection details."""

    section: str
    rate_percentage: Decimal
    base_amount: Decimal
    deduction_amount: Decimal
    is_tcs: bool = False
    threshold_amount: Decimal = Decimal("0")


class IndustrySchemaGenerator:
    """
    Generates industry-specific document fields and calculations.
    """

    def __init__(self, cfg: Any, seed: int = 0):
        if isinstance(cfg, dict):
            self.cfg = cfg.get("industry_schema", cfg)
        elif hasattr(cfg, "__dict__"):
            self.cfg = cfg.__dict__
        else:
            self.cfg = {}
        self.rng = random.Random(seed)

    # ── Schema Generation ─────────────────────────────────────────────────────

    def generate_industry_fields(self, industry: str, doc_type: str, base_fields: Dict[str, Any]) -> Tuple[Dict[str, Any], IndustryContext]:
        """
        Generate industry-specific fields for a document.

        Returns:
            Tuple of (fields dict with industry additions, context)
        """
        fields = dict(base_fields)
        schema = INDUSTRY_SCHEMAS.get(industry, {})

        if industry == "construction":
            fields, calcs = self._generate_construction_fields(fields, doc_type)
        elif industry == "pharma":
            fields, calcs = self._generate_pharma_fields(fields, doc_type)
        elif industry == "agriculture":
            fields, calcs = self._generate_agriculture_fields(fields, doc_type)
        elif industry == "healthcare":
            fields, calcs = self._generate_healthcare_fields(fields, doc_type)
        elif industry == "logistics":
            fields, calcs = self._generate_logistics_fields(fields, doc_type)
        else:
            calcs = []

        context = IndustryContext(
            industry=industry,
            document_type=doc_type,
            specific_fields={k: v for k, v in fields.items() if k not in base_fields},
            calculations_applied=calcs,
        )

        return fields, context

    def _generate_construction_fields(self, fields: Dict[str, Any], doc_type: str) -> Tuple[Dict[str, Any], List[str]]:
        """Generate construction industry fields."""
        calculations = []

        # Running Account Bill
        if doc_type in ["running_account_bill", "tax_invoice"]:
            contract_value = self.rng.uniform(1000000, 50000000)
            ra_percentage = self.rng.choice([10, 20, 25, 30, 40, 50, 60, 75, 90, 100])
            cumulative = contract_value * (ra_percentage / 100)
            previous_percentage = max(0, ra_percentage - self.rng.choice([10, 15, 20, 25]))
            previous = contract_value * (previous_percentage / 100)

            fields["contract_value"] = round(contract_value, 2)
            fields["ra_bill_percentage"] = ra_percentage
            fields["cumulative_billed"] = round(cumulative, 2)
            fields["previous_billed"] = round(previous, 2)
            fields["current_bill_value"] = round(cumulative - previous, 2)

            # Retention money
            retention_pct = self.rng.choice([5.0, 7.5, 10.0])
            retention = (cumulative - previous) * (retention_pct / 100)
            fields["retention_money_percentage"] = retention_pct
            fields["retention_amount"] = round(retention, 2)
            calculations.append("retention_money")

            # Advance recovery
            if ra_percentage <= 50 and self.rng.random() < 0.5:
                mobilization = contract_value * 0.10
                recovery = mobilization * (ra_percentage / 50)
                fields["mobilization_advance"] = round(mobilization, 2)
                fields["advance_recovery"] = round(recovery, 2)
                calculations.append("advance_recovery")

            # Labour cess (1% on construction value)
            labour_cess = (cumulative - previous) * 0.01
            fields["labour_cess"] = round(labour_cess, 2)
            calculations.append("labour_cess")

            # DLP
            fields["defect_liability_period_months"] = self.rng.choice([6, 12, 18, 24])

            # Net payable
            net = fields["current_bill_value"] - fields["retention_amount"] - fields.get("advance_recovery", 0) - fields["labour_cess"]
            fields["net_payable_construction"] = round(net, 2)
            calculations.append("net_payable_construction")

        return fields, calculations

    def _generate_pharma_fields(self, fields: Dict[str, Any], doc_type: str) -> Tuple[Dict[str, Any], List[str]]:
        """Generate pharmaceutical industry fields."""
        calculations = []

        # Generate for each line item
        if fields.get("line_items"):
            for item in fields["line_items"]:
                # Batch and expiry
                mfg_date = date.today() - timedelta(days=self.rng.randint(30, 365))
                shelf_life = self.rng.choice([12, 24, 36, 48, 60])
                expiry_date = mfg_date + timedelta(days=shelf_life * 30)

                item["batch_number"] = f"B{mfg_date.year}{mfg_date.month:02d}-{self.rng.randint(1, 9999):04d}"
                item["manufacturing_date"] = mfg_date.isoformat()
                item["expiry_date"] = expiry_date.isoformat()
                item["shelf_life_months"] = shelf_life

                # Remaining shelf life
                remaining_days = (expiry_date - date.today()).days
                remaining_pct = (remaining_days / (shelf_life * 30)) * 100
                item["remaining_shelf_life_percentage"] = round(max(0, remaining_pct), 1)

                # Drug schedule
                item["drug_schedule"] = self.rng.choice(["H", "H1", "OTC", "G"])

                # Cold chain
                if self.rng.random() < 0.3:
                    item["cold_chain_required"] = True
                    item["storage_temperature_min"] = 2
                    item["storage_temperature_max"] = 8

                # Pricing
                mrp = float(item.get("unit_price", 100)) * self.rng.uniform(1.2, 2.0)
                item["mrp"] = round(mrp, 2)
                item["ptr"] = round(mrp * 0.9, 2)
                item["pts"] = round(mrp * 0.8, 2)

            calculations.extend(["shelf_life_validity", "margin_calculation"])

        # Drug license
        fields["drug_license_number"] = f"DL-{self.rng.randint(10, 99)}-{self.rng.randint(1000, 9999)}"

        return fields, calculations

    def _generate_agriculture_fields(self, fields: Dict[str, Any], doc_type: str) -> Tuple[Dict[str, Any], List[str]]:
        """Generate agriculture/mandi fields."""
        calculations = []

        fields["mandi_name"] = self.rng.choice(
            [
                "Azadpur Mandi",
                "Vashi APMC",
                "Yeshwanthpur APMC",
                "Koyambedu Market",
                "Gultekdi Market",
                "Bowenpally",
            ]
        )
        fields["mandi_license_number"] = f"ML-{self.rng.randint(1000, 9999)}"
        fields["lot_number"] = f"LOT-{date.today().strftime('%Y%m%d')}-{self.rng.randint(1, 999):03d}"

        # Commodity details
        commodities = [
            ("wheat", "1001", 12.0),
            ("rice", "1006", 14.0),
            ("cotton", "5201", 8.0),
            ("soybean", "1201", 10.0),
            ("groundnut", "1202", 7.0),
        ]
        commodity, code, std_moisture = self.rng.choice(commodities)
        fields["commodity_code"] = code
        fields["commodity_name"] = commodity

        # Moisture and grade
        actual_moisture = std_moisture + self.rng.uniform(-3, 5)
        fields["moisture_content_percentage"] = round(actual_moisture, 1)
        fields["standard_moisture_percentage"] = std_moisture

        # Moisture deduction
        if actual_moisture > std_moisture:
            excess_moisture = actual_moisture - std_moisture
            deduction_pct = excess_moisture * 0.7  # Typically 0.7% deduction per 1% excess
            fields["moisture_deduction_percentage"] = round(deduction_pct, 2)
            calculations.append("moisture_deduction")

        # Grade
        grade = self.rng.choices(
            ["FAQ", "A", "B", "C"],
            weights=[0.4, 0.3, 0.2, 0.1],
        )[0]
        fields["commodity_grade"] = grade

        # Grade premium/discount
        grade_adjustments = {"FAQ": 5, "A": 2, "B": 0, "C": -5}
        fields["grade_premium_percentage"] = grade_adjustments[grade]
        calculations.append("grade_adjustment")

        # Mandi charges
        base_value = float(fields.get("subtotal", 100000))
        fields["mandi_cess_percentage"] = 1.0
        fields["mandi_cess"] = round(base_value * 0.01, 2)
        fields["market_fee_percentage"] = 1.5
        fields["market_fee"] = round(base_value * 0.015, 2)
        fields["commission_agent_percentage"] = 2.5
        fields["commission"] = round(base_value * 0.025, 2)
        calculations.append("mandi_cess_calculation")

        # Net payable
        deductions = fields.get("mandi_cess", 0) + fields.get("market_fee", 0) + fields.get("commission", 0)
        moisture_deduction_value = base_value * fields.get("moisture_deduction_percentage", 0) / 100
        fields["net_payable_agriculture"] = round(base_value - deductions - moisture_deduction_value, 2)
        calculations.append("net_payable_agriculture")

        return fields, calculations

    def _generate_healthcare_fields(self, fields: Dict[str, Any], doc_type: str) -> Tuple[Dict[str, Any], List[str]]:
        """Generate healthcare industry fields."""
        calculations = []

        fields["patient_id"] = f"PAT-{self.rng.randint(100000, 999999)}"

        # Admission details
        admission = date.today() - timedelta(days=self.rng.randint(1, 30))
        stay_days = self.rng.randint(1, 15)
        discharge = admission + timedelta(days=stay_days)

        fields["admission_date"] = admission.isoformat()
        fields["discharge_date"] = discharge.isoformat()

        # Room
        room_categories = {
            "General": 1500,
            "Semi-Private": 4000,
            "Private": 8000,
            "ICU": 15000,
        }
        room = self.rng.choice(list(room_categories.keys()))
        fields["room_category"] = room
        fields["room_rent_per_day"] = room_categories[room]
        fields["room_charges"] = room_categories[room] * stay_days

        # Other charges
        fields["doctor_fees"] = self.rng.randint(2000, 20000)
        fields["medicine_charges"] = self.rng.randint(5000, 50000)
        fields["diagnostic_charges"] = self.rng.randint(2000, 15000)
        fields["nursing_charges"] = self.rng.randint(1000, 10000)

        # Total
        total = sum(
            [
                fields["room_charges"],
                fields["doctor_fees"],
                fields["medicine_charges"],
                fields["diagnostic_charges"],
                fields["nursing_charges"],
            ]
        )
        fields["total_hospital_charges"] = total
        calculations.append("total_hospital_charges")

        # Insurance
        if self.rng.random() < 0.6:
            fields["insurance_claim_number"] = f"CLM-{self.rng.randint(10000000, 99999999)}"
            approved_pct = self.rng.uniform(0.6, 0.95)
            fields["insurance_approved_amount"] = round(total * approved_pct, 2)
            fields["co_payment_percentage"] = self.rng.choice([0, 10, 20])
            co_pay = total * (fields["co_payment_percentage"] / 100)
            fields["patient_payable"] = round(total - fields["insurance_approved_amount"] + co_pay, 2)
            calculations.extend(["insurance_settlement", "patient_payable"])
        else:
            fields["patient_payable"] = total

        return fields, calculations

    def _generate_logistics_fields(self, fields: Dict[str, Any], doc_type: str) -> Tuple[Dict[str, Any], List[str]]:
        """Generate logistics industry fields."""
        calculations = []

        fields["lr_number"] = f"LR-{date.today().year}-{self.rng.randint(1, 999999):06d}"
        fields["vehicle_number"] = (
            f"{self.rng.choice(['MH', 'DL', 'KA', 'TN', 'GJ'])}{self.rng.randint(1, 99):02d}{self.rng.choice(['AB', 'CD', 'EF', 'GH'])}{self.rng.randint(1000, 9999)}"
        )

        # Route
        cities = ["Mumbai", "Delhi", "Bangalore", "Chennai", "Kolkata", "Hyderabad", "Ahmedabad", "Pune"]
        origin = self.rng.choice(cities)
        destination = self.rng.choice([c for c in cities if c != origin])
        fields["origin_city"] = origin
        fields["destination_city"] = destination

        # Distance and freight
        distance = self.rng.randint(200, 2500)
        fields["distance_km"] = distance

        # Weight
        weight = self.rng.randint(500, 20000)
        fields["weight_charged_kg"] = weight
        fields["chargeable_weight_kg"] = weight

        # Freight calculation
        if weight > 5000:
            rate = self.rng.uniform(1.5, 3.0)
            freight = weight * rate
            fields["freight_rate_per_kg"] = round(rate, 2)
        else:
            rate = self.rng.uniform(15, 35)
            freight = distance * rate
            fields["freight_rate_per_km"] = round(rate, 2)

        fields["basic_freight"] = round(freight, 2)
        calculations.append("freight_calculation")

        # Additional charges
        fields["loading_charges"] = self.rng.randint(500, 3000)
        fields["unloading_charges"] = self.rng.randint(500, 3000)

        # Detention
        if self.rng.random() < 0.3:
            hours = self.rng.randint(4, 24)
            fields["detention_hours"] = hours
            fields["detention_charges"] = hours * 200
            calculations.append("detention_charges")

        # Insurance
        if self.rng.random() < 0.5:
            declared_value = self.rng.randint(50000, 500000)
            fields["declared_value"] = declared_value
            fields["insurance_charges"] = round(declared_value * 0.002, 2)

        # Fuel surcharge
        fields["fuel_surcharge_percentage"] = self.rng.choice([5, 8, 10, 12])
        fields["fuel_surcharge"] = round(freight * fields["fuel_surcharge_percentage"] / 100, 2)

        # E-way bill
        fields["eway_bill_number"] = f"EWB{self.rng.randint(100000000000, 999999999999)}"

        # Total
        total = sum(
            [
                fields["basic_freight"],
                fields["loading_charges"],
                fields["unloading_charges"],
                fields.get("detention_charges", 0),
                fields.get("insurance_charges", 0),
                fields["fuel_surcharge"],
            ]
        )
        fields["total_freight"] = round(total, 2)

        return fields, calculations

    # ── Complex Calculations ──────────────────────────────────────────────────

    def calculate_forex_conversion(
        self,
        amount: Decimal,
        source_currency: str,
        target_currency: str = "INR",
        rate_variation: float = 0.02,
    ) -> ForexConversion:
        """
        Calculate foreign exchange conversion.

        Args:
            amount: Amount in source currency
            source_currency: Source currency code (USD, EUR, etc.)
            target_currency: Target currency code (default INR)
            rate_variation: Random variation in rate (+/- percentage)
        """
        base_rate = FOREX_RATES.get(source_currency, {}).get(target_currency, 1.0)

        # Add realistic variation
        variation = 1 + self.rng.uniform(-rate_variation, rate_variation)
        rate = Decimal(str(base_rate * variation)).quantize(Decimal("0.01"))

        converted = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        return ForexConversion(
            source_currency=source_currency,
            target_currency=target_currency,
            source_amount=amount,
            exchange_rate=rate,
            converted_amount=converted,
            rate_date=date.today() - timedelta(days=self.rng.randint(0, 5)),
        )

    def calculate_rcm(
        self,
        base_amount: Decimal,
        gst_rate: Decimal,
        is_rcm_applicable: bool = True,
    ) -> Dict[str, Any]:
        """
        Calculate Reverse Charge Mechanism (RCM) details.

        In RCM, the recipient pays GST directly to the government
        instead of the supplier.
        """
        if not is_rcm_applicable:
            return {"rcm_applicable": False}

        gst_amount = (base_amount * gst_rate / 100).quantize(Decimal("0.01"))

        # For intra-state, split into CGST and SGST
        cgst = (gst_amount / 2).quantize(Decimal("0.01"))
        sgst = gst_amount - cgst

        return {
            "rcm_applicable": True,
            "rcm_base_amount": base_amount,
            "rcm_gst_rate": gst_rate,
            "rcm_gst_amount": gst_amount,
            "rcm_cgst": cgst,
            "rcm_sgst": sgst,
            "rcm_igst": Decimal("0"),  # For inter-state, use IGST instead
            "rcm_note": "GST payable under Reverse Charge as per Section 9(3)/9(4) of CGST Act",
            "recipient_liability": gst_amount,
        }

    def calculate_itc_eligibility(
        self,
        invoice_fields: Dict[str, Any],
        business_type: str = "regular",
    ) -> Dict[str, Any]:
        """
        Calculate Input Tax Credit (ITC) eligibility.

        ITC eligibility depends on:
        - Nature of goods/services
        - Business type (regular, composition, exempt)
        - Document validity (GSTIN, invoice format)
        """
        total_gst = Decimal(str(invoice_fields.get("total_cgst", 0) + invoice_fields.get("total_sgst", 0) + invoice_fields.get("total_igst", 0)))

        # Blocked credits (Section 17(5))
        blocked_items = ["motor_vehicle", "food_beverages", "club_membership", "personal_use"]
        blocked_amount = Decimal("0")

        for item in invoice_fields.get("line_items", []):
            hsn = str(item.get("hsn_code", ""))
            if hsn.startswith("87"):  # Motor vehicles
                blocked_amount += Decimal(str(item.get("gst_amount", 0)))

        eligible_itc = total_gst - blocked_amount

        # Composition scheme gets no ITC
        if business_type == "composition":
            eligible_itc = Decimal("0")

        return {
            "total_gst_paid": total_gst,
            "blocked_credit": blocked_amount,
            "eligible_itc": eligible_itc,
            "itc_percentage": round(float(eligible_itc / total_gst * 100), 2) if total_gst > 0 else 0,
            "blocked_reason": "Motor vehicle related" if blocked_amount > 0 else None,
            "itc_note": f"ITC eligible: ₹{eligible_itc} out of ₹{total_gst} GST paid",
        }

    def calculate_tds_tcs(
        self,
        base_amount: Decimal,
        transaction_type: str,
        is_individual: bool = False,
        pan_available: bool = True,
    ) -> TaxDeduction:
        """
        Calculate TDS/TCS deduction.

        Args:
            base_amount: Transaction amount
            transaction_type: Type (contractor, professional, rent, goods, etc.)
            is_individual: Whether payee is individual
            pan_available: Whether PAN is available
        """
        # Determine applicable rate
        if transaction_type == "contractor":
            section = "194C"
            rate = TDS_TCS_RATES["tds_194c_individual" if is_individual else "tds_194c_other"]
            threshold = Decimal("30000")
            annual_threshold = Decimal("100000")
        elif transaction_type == "professional":
            section = "194J"
            rate = TDS_TCS_RATES["tds_194j"]
            threshold = Decimal("30000")
            annual_threshold = Decimal("30000")
        elif transaction_type == "rent_building":
            section = "194I"
            rate = TDS_TCS_RATES["tds_194i_rent_land"]
            threshold = Decimal("240000")
            annual_threshold = Decimal("240000")
        elif transaction_type == "purchase_goods":
            section = "194Q"
            rate = TDS_TCS_RATES["tds_194q"]
            threshold = Decimal("5000000")  # 50 lakhs
            annual_threshold = threshold
        elif transaction_type == "sale_goods":
            section = "206C(1H)"
            rate = TDS_TCS_RATES["tcs_206c_goods"]
            threshold = Decimal("5000000")
            annual_threshold = threshold
            is_tcs = True
        else:
            section = "194C"
            rate = 2.0
            threshold = Decimal("30000")
            annual_threshold = Decimal("100000")

        is_tcs = "206C" in section

        # Double rate if PAN not available
        if not pan_available:
            rate = min(rate * 2, 20.0)

        rate_decimal = Decimal(str(rate))
        deduction = (base_amount * rate_decimal / 100).quantize(Decimal("0.01"))

        return TaxDeduction(
            section=section,
            rate_percentage=rate_decimal,
            base_amount=base_amount,
            deduction_amount=deduction,
            is_tcs=is_tcs,
            threshold_amount=threshold,
        )

    def apply_tds_chain(
        self,
        invoice_fields: Dict[str, Any],
        deductions: List[TaxDeduction],
    ) -> Dict[str, Any]:
        """
        Apply TDS/TCS chain to calculate net payable.

        Creates the chain: Gross → TDS → Advance → Net Payable
        """
        gross = Decimal(str(invoice_fields.get("grand_total", 0)))

        tds_total = sum(d.deduction_amount for d in deductions if not d.is_tcs)
        tcs_total = sum(d.deduction_amount for d in deductions if d.is_tcs)

        advance = Decimal(str(invoice_fields.get("advance_paid", 0)))

        net_payable = gross - tds_total - advance + tcs_total

        return {
            "gross_amount": gross,
            "tds_deductions": [
                {
                    "section": d.section,
                    "rate": d.rate_percentage,
                    "amount": d.deduction_amount,
                }
                for d in deductions
                if not d.is_tcs
            ],
            "tcs_collections": [
                {
                    "section": d.section,
                    "rate": d.rate_percentage,
                    "amount": d.deduction_amount,
                }
                for d in deductions
                if d.is_tcs
            ],
            "total_tds": tds_total,
            "total_tcs": tcs_total,
            "advance_adjusted": advance,
            "net_payable": net_payable,
        }
