"""
anomaly_injector.py
-------------------
Deliberate anomaly and fraud pattern injection for training anomaly detection.

Handles:
- Fraud patterns (duplicate invoices, round-trip billing, shell companies)
- Partial/incomplete documents (missing pages, truncated content)
- Inter-document inconsistencies (PO vs GRN vs Invoice mismatches)
- Manipulation artifacts (altered amounts, tampered dates)
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

# ── Fraud Pattern Definitions ─────────────────────────────────────────────────

FRAUD_PATTERNS = {
    "duplicate_invoice": {
        "description": "Same invoice number used across different vendors",
        "severity": "high",
        "detection_cues": ["invoice_number_collision", "date_proximity"],
    },
    "round_trip_billing": {
        "description": "Circular transactions between related parties",
        "severity": "critical",
        "detection_cues": ["vendor_buyer_same_group", "matching_amounts", "timing"],
    },
    "shell_company": {
        "description": "Invoices from non-existent or paper companies",
        "severity": "critical",
        "detection_cues": ["no_physical_address", "gstin_invalid", "new_vendor"],
    },
    "inflated_pricing": {
        "description": "Unit prices significantly above market rate",
        "severity": "medium",
        "detection_cues": ["price_variance", "historical_comparison"],
    },
    "fictitious_goods": {
        "description": "Billing for goods/services never delivered",
        "severity": "critical",
        "detection_cues": ["no_grn", "no_delivery_proof", "service_undefined"],
    },
    "split_invoice": {
        "description": "Large purchase split to avoid approval thresholds",
        "severity": "medium",
        "detection_cues": ["multiple_invoices_same_day", "same_vendor", "cumulative_amount"],
    },
    "backdated_invoice": {
        "description": "Invoice dated before actual transaction",
        "severity": "medium",
        "detection_cues": ["date_before_po", "fiscal_year_manipulation"],
    },
    "altered_amount": {
        "description": "Document amount manually altered after generation",
        "severity": "high",
        "detection_cues": ["visual_tampering", "digit_inconsistency", "checksum_fail"],
    },
    "kickback_indicator": {
        "description": "Unusual payment terms or round amounts suggesting kickback",
        "severity": "high",
        "detection_cues": ["round_amounts", "unusual_payment_split", "third_party_payment"],
    },
}

# Inconsistency types
INCONSISTENCY_TYPES = {
    "quantity_mismatch": {
        "description": "Quantity differs between PO, GRN, and Invoice",
        "fields": ["qty", "received_qty", "billed_qty"],
        "tolerance_pct": 0.02,
    },
    "price_mismatch": {
        "description": "Unit price differs from PO or contract",
        "fields": ["unit_price", "po_price"],
        "tolerance_pct": 0.05,
    },
    "date_sequence_violation": {
        "description": "Document dates in impossible sequence",
        "fields": ["po_date", "grn_date", "invoice_date"],
        "rule": "po <= grn <= invoice",
    },
    "tax_calculation_error": {
        "description": "Tax amounts don't match line items",
        "fields": ["cgst", "sgst", "igst", "total_tax"],
        "tolerance_pct": 0.01,
    },
    "vendor_mismatch": {
        "description": "Vendor details differ between linked documents",
        "fields": ["vendor_name", "gstin", "address"],
    },
    "total_mismatch": {
        "description": "Grand total doesn't match sum of line items",
        "fields": ["subtotal", "tax", "grand_total"],
        "tolerance_pct": 0.01,
    },
}


@dataclass
class AnomalySpec:
    """Specification for an anomaly to inject."""

    anomaly_type: str
    severity: str = "medium"
    subtle: bool = True  # Whether anomaly should be hard to detect
    ground_truth_label: str = ""  # Label for training
    affected_fields: List[str] = field(default_factory=list)
    detection_hints: List[str] = field(default_factory=list)


@dataclass
class InconsistencySpec:
    """Specification for inter-document inconsistency."""

    inconsistency_type: str
    document_pair: Tuple[str, str]  # e.g., ("po", "invoice")
    field_name: str
    original_value: Any
    modified_value: Any
    modification_reason: str = ""


@dataclass
class PartialDocumentSpec:
    """Specification for partial/incomplete document."""

    missing_type: str  # "page", "section", "field", "truncated"
    missing_items: List[str]
    reason: str = ""  # "scan_error", "damage", "intentional"


@dataclass
class AnomalyConfig:
    """Configuration for anomaly injection."""

    fraud_enabled: bool = True
    fraud_probability: float = 0.08
    inconsistency_enabled: bool = True
    inconsistency_probability: float = 0.10
    partial_doc_enabled: bool = True
    partial_doc_probability: float = 0.05
    seed: int = 0


class AnomalyInjector:
    """
    Injects anomalies and fraud patterns into documents.
    """

    def __init__(self, cfg: Any, seed: int = 0):
        if isinstance(cfg, dict):
            self.cfg = cfg.get("anomaly_injection", cfg)
        elif hasattr(cfg, "__dict__"):
            self.cfg = cfg.__dict__
        else:
            self.cfg = {}
        self.rng = random.Random(seed)

        # Track generated anomalies for pattern detection
        self.generated_invoice_numbers: Dict[str, List[str]] = {}
        self.vendor_transaction_history: Dict[str, List[Dict]] = {}

    # ── Fraud Pattern Injection ───────────────────────────────────────────────

    def inject_fraud_pattern(
        self,
        doc_fields: Dict[str, Any],
        fraud_type: str,
    ) -> Tuple[Dict[str, Any], AnomalySpec]:
        """
        Inject a fraud pattern into document fields.

        Returns:
            Tuple of (modified fields, anomaly specification)
        """
        doc_fields = dict(doc_fields)
        pattern_config = FRAUD_PATTERNS.get(fraud_type, {})

        if fraud_type == "duplicate_invoice":
            doc_fields, spec = self._inject_duplicate_invoice(doc_fields)

        elif fraud_type == "round_trip_billing":
            doc_fields, spec = self._inject_round_trip(doc_fields)

        elif fraud_type == "shell_company":
            doc_fields, spec = self._inject_shell_company(doc_fields)

        elif fraud_type == "inflated_pricing":
            doc_fields, spec = self._inject_inflated_pricing(doc_fields)

        elif fraud_type == "split_invoice":
            doc_fields, spec = self._inject_split_invoice(doc_fields)

        elif fraud_type == "backdated_invoice":
            doc_fields, spec = self._inject_backdated_invoice(doc_fields)

        elif fraud_type == "altered_amount":
            doc_fields, spec = self._inject_altered_amount(doc_fields)

        elif fraud_type == "kickback_indicator":
            doc_fields, spec = self._inject_kickback_indicator(doc_fields)

        else:
            spec = AnomalySpec(
                anomaly_type=fraud_type,
                severity=pattern_config.get("severity", "medium"),
                ground_truth_label=f"FRAUD:{fraud_type.upper()}",
            )

        return doc_fields, spec

    def _inject_duplicate_invoice(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject duplicate invoice number pattern."""
        invoice_number = fields.get("invoice_number", "INV-001")

        # Track for future collision detection
        vendor_id = fields.get("vendor_id", "unknown")
        if vendor_id not in self.generated_invoice_numbers:
            self.generated_invoice_numbers[vendor_id] = []

        # Either use existing number or create new collision
        if self.rng.random() < 0.5 and self.generated_invoice_numbers[vendor_id]:
            # Reuse existing number (duplicate)
            invoice_number = self.rng.choice(self.generated_invoice_numbers[vendor_id])
            fields["invoice_number"] = invoice_number
            is_duplicate = True
        else:
            self.generated_invoice_numbers[vendor_id].append(invoice_number)
            is_duplicate = False

        return fields, AnomalySpec(
            anomaly_type="duplicate_invoice",
            severity="high",
            subtle=not is_duplicate,  # Actual duplicates are not subtle
            ground_truth_label="FRAUD:DUPLICATE_INVOICE" if is_duplicate else "NORMAL",
            affected_fields=["invoice_number"],
            detection_hints=["check_invoice_number_uniqueness", "cross_vendor_check"],
        )

    def _inject_round_trip(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject round-trip billing pattern."""
        # Create circular relationship indicators
        fields["vendor_group_code"] = fields.get("buyer_group_code", "GRP-001")
        fields["related_party_flag"] = True

        # Make amounts suspiciously matching
        if "grand_total" in fields:
            # Round to nice number
            total = float(fields["grand_total"])
            fields["grand_total"] = round(total / 10000) * 10000

        return fields, AnomalySpec(
            anomaly_type="round_trip_billing",
            severity="critical",
            subtle=True,
            ground_truth_label="FRAUD:ROUND_TRIP",
            affected_fields=["vendor_group_code", "grand_total", "related_party_flag"],
            detection_hints=["check_related_parties", "circular_transaction_detection"],
        )

    def _inject_shell_company(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject shell company indicators."""
        # Suspicious address
        fields["vendor_address"] = self.rng.choice(
            [
                "Office No. 123, XYZ Complex, Mumbai",
                "Plot 99, Industrial Area, Phase II",
                "C/O ABC Associates, Delhi",
            ]
        )

        # Recently incorporated (no history)
        fields["vendor_incorporation_date"] = (date.today() - timedelta(days=self.rng.randint(30, 180))).isoformat()

        # Minimal contact info
        fields["vendor_phone"] = ""
        fields["vendor_email"] = f"contact{self.rng.randint(100, 999)}@gmail.com"

        return fields, AnomalySpec(
            anomaly_type="shell_company",
            severity="critical",
            subtle=True,
            ground_truth_label="FRAUD:SHELL_COMPANY",
            affected_fields=["vendor_address", "vendor_incorporation_date", "vendor_phone"],
            detection_hints=["verify_vendor_existence", "check_gstin_validity", "address_verification"],
        )

    def _inject_inflated_pricing(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject inflated pricing pattern."""
        # Inflate prices by 30-100%
        inflation_factor = self.rng.uniform(1.3, 2.0)

        if "line_items" in fields and fields["line_items"]:
            for item in fields["line_items"]:
                if "unit_price" in item:
                    item["unit_price"] = round(float(item["unit_price"]) * inflation_factor, 2)
                if "total" in item:
                    item["total"] = round(float(item["total"]) * inflation_factor, 2)

        # Recalculate totals
        if "subtotal" in fields:
            fields["subtotal"] = round(float(fields["subtotal"]) * inflation_factor, 2)
        if "grand_total" in fields:
            fields["grand_total"] = round(float(fields["grand_total"]) * inflation_factor, 2)

        return fields, AnomalySpec(
            anomaly_type="inflated_pricing",
            severity="medium",
            subtle=False,
            ground_truth_label="FRAUD:INFLATED_PRICING",
            affected_fields=["unit_price", "subtotal", "grand_total"],
            detection_hints=["compare_market_price", "historical_price_analysis"],
        )

    def _inject_split_invoice(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject split invoice pattern (to avoid approval thresholds)."""
        # Reduce amount to just below threshold
        thresholds = [50000, 100000, 200000, 500000]
        threshold = self.rng.choice(thresholds)

        if "grand_total" in fields:
            # Set to just below threshold
            fields["grand_total"] = threshold - self.rng.randint(500, 5000)

        # Add indicator of related invoices
        base_inv = fields.get("invoice_number", "INV-001")
        fields["invoice_number"] = f"{base_inv}-A"
        fields["split_indicator"] = True
        fields["related_invoices"] = [f"{base_inv}-B", f"{base_inv}-C"]

        return fields, AnomalySpec(
            anomaly_type="split_invoice",
            severity="medium",
            subtle=True,
            ground_truth_label="FRAUD:SPLIT_INVOICE",
            affected_fields=["grand_total", "invoice_number"],
            detection_hints=["check_threshold_proximity", "related_invoice_detection"],
        )

    def _inject_backdated_invoice(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject backdated invoice pattern."""
        # Set invoice date before PO date
        if "po_date" in fields:
            po_date = date.fromisoformat(str(fields["po_date"])[:10])
            backdate = po_date - timedelta(days=self.rng.randint(5, 30))
            fields["invoice_date"] = backdate.isoformat()

        # Or backdate to previous fiscal year
        elif "invoice_date" in fields:
            current_date = date.fromisoformat(str(fields["invoice_date"])[:10])
            if current_date.month >= 4:  # After April
                # Backdate to previous March
                fields["invoice_date"] = date(current_date.year, 3, 31).isoformat()
            else:
                # Backdate to March of previous year
                fields["invoice_date"] = date(current_date.year - 1, 3, 31).isoformat()

        fields["backdated_flag"] = True

        return fields, AnomalySpec(
            anomaly_type="backdated_invoice",
            severity="medium",
            subtle=True,
            ground_truth_label="FRAUD:BACKDATED",
            affected_fields=["invoice_date"],
            detection_hints=["date_sequence_validation", "fiscal_year_check"],
        )

    def _inject_altered_amount(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject altered amount pattern (document tampering)."""
        if "grand_total" in fields:
            original = float(fields["grand_total"])

            # Alter specific digits
            altered_str = str(int(original))
            if len(altered_str) > 2:
                # Change a middle digit
                pos = len(altered_str) // 2
                new_digit = str((int(altered_str[pos]) + self.rng.randint(1, 5)) % 10)
                altered_str = altered_str[:pos] + new_digit + altered_str[pos + 1 :]
                fields["grand_total"] = int(altered_str)

            # Mark for visual tampering simulation
            fields["visual_tampering"] = {
                "field": "grand_total",
                "original": original,
                "altered": fields["grand_total"],
                "method": "digit_overwrite",
            }

        # Also alter amount in words to not match
        if "amount_in_words" in fields:
            fields["amount_in_words"] = fields["amount_in_words"].replace("One", "Two")

        return fields, AnomalySpec(
            anomaly_type="altered_amount",
            severity="high",
            subtle=False,
            ground_truth_label="FRAUD:TAMPERED",
            affected_fields=["grand_total", "amount_in_words"],
            detection_hints=["visual_inspection", "amount_words_mismatch", "checksum_validation"],
        )

    def _inject_kickback_indicator(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], AnomalySpec]:
        """Inject kickback indicator pattern."""
        # Round amounts (common in kickback schemes)
        if "grand_total" in fields:
            total = float(fields["grand_total"])
            fields["grand_total"] = round(total / 50000) * 50000

        # Unusual payment split
        fields["payment_split"] = {
            "vendor_account": 0.85,
            "third_party_account": 0.15,
        }

        # Cash component
        if self.rng.random() < 0.5:
            fields["cash_component"] = round(float(fields.get("grand_total", 100000)) * 0.1, 2)

        return fields, AnomalySpec(
            anomaly_type="kickback_indicator",
            severity="high",
            subtle=True,
            ground_truth_label="FRAUD:KICKBACK_RISK",
            affected_fields=["grand_total", "payment_split", "cash_component"],
            detection_hints=["round_amount_detection", "third_party_payment_check"],
        )

    # ── Inter-Document Inconsistencies ────────────────────────────────────────

    def inject_inconsistency(
        self,
        primary_doc: Dict[str, Any],
        linked_docs: Dict[str, Dict[str, Any]],
        inconsistency_type: str,
    ) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """
        Inject inconsistency between linked documents.

        Args:
            primary_doc: The main document (invoice)
            linked_docs: Related documents (po, grn, etc.)
            inconsistency_type: Type of inconsistency to inject

        Returns:
            Tuple of (modified primary doc, inconsistency spec)
        """
        primary_doc = dict(primary_doc)
        config = INCONSISTENCY_TYPES.get(inconsistency_type, {})

        if inconsistency_type == "quantity_mismatch":
            primary_doc, spec = self._inject_quantity_mismatch(primary_doc, linked_docs)

        elif inconsistency_type == "price_mismatch":
            primary_doc, spec = self._inject_price_mismatch(primary_doc, linked_docs)

        elif inconsistency_type == "date_sequence_violation":
            primary_doc, spec = self._inject_date_violation(primary_doc, linked_docs)

        elif inconsistency_type == "tax_calculation_error":
            primary_doc, spec = self._inject_tax_error(primary_doc)

        elif inconsistency_type == "vendor_mismatch":
            primary_doc, spec = self._inject_vendor_mismatch(primary_doc, linked_docs)

        elif inconsistency_type == "total_mismatch":
            primary_doc, spec = self._inject_total_mismatch(primary_doc)

        else:
            spec = InconsistencySpec(
                inconsistency_type=inconsistency_type,
                document_pair=("primary", "linked"),
                field_name="unknown",
                original_value=None,
                modified_value=None,
            )

        return primary_doc, spec

    def _inject_quantity_mismatch(
        self,
        primary: Dict[str, Any],
        linked: Dict[str, Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """Inject quantity mismatch between PO/GRN/Invoice."""
        po = linked.get("po", {})
        grn = linked.get("grn", {})

        # Get original quantity from PO
        original_qty = None
        if po.get("line_items"):
            original_qty = po["line_items"][0].get("qty", 100)

        # Modify invoice quantity
        if primary.get("line_items"):
            for item in primary["line_items"]:
                if "qty" in item:
                    original = item["qty"]
                    # Increase quantity beyond what was received
                    item["qty"] = int(float(original) * self.rng.uniform(1.05, 1.20))
                    modified = item["qty"]
                    break

        return primary, InconsistencySpec(
            inconsistency_type="quantity_mismatch",
            document_pair=("po", "invoice"),
            field_name="qty",
            original_value=original_qty,
            modified_value=modified if primary.get("line_items") else None,
            modification_reason="OVERBILLING",
        )

    def _inject_price_mismatch(
        self,
        primary: Dict[str, Any],
        linked: Dict[str, Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """Inject price mismatch from PO."""
        po = linked.get("po", {})

        original_price = None
        modified_price = None

        if primary.get("line_items"):
            for item in primary["line_items"]:
                if "unit_price" in item:
                    original_price = item["unit_price"]
                    # Increase price
                    item["unit_price"] = round(float(original_price) * self.rng.uniform(1.08, 1.25), 2)
                    modified_price = item["unit_price"]
                    break

        return primary, InconsistencySpec(
            inconsistency_type="price_mismatch",
            document_pair=("po", "invoice"),
            field_name="unit_price",
            original_value=original_price,
            modified_value=modified_price,
            modification_reason="PRICE_ESCALATION",
        )

    def _inject_date_violation(
        self,
        primary: Dict[str, Any],
        linked: Dict[str, Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """Inject date sequence violation."""
        po = linked.get("po", {})

        original_date = primary.get("invoice_date")
        po_date = po.get("po_date")

        if po_date:
            # Set invoice date before PO date
            po_date_obj = date.fromisoformat(str(po_date)[:10])
            bad_date = po_date_obj - timedelta(days=self.rng.randint(1, 10))
            primary["invoice_date"] = bad_date.isoformat()

        return primary, InconsistencySpec(
            inconsistency_type="date_sequence_violation",
            document_pair=("po", "invoice"),
            field_name="invoice_date",
            original_value=original_date,
            modified_value=primary.get("invoice_date"),
            modification_reason="DATE_BEFORE_PO",
        )

    def _inject_tax_error(self, primary: Dict[str, Any]) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """Inject tax calculation error."""
        original_tax = primary.get("total_tax") or primary.get("total_cgst", 0)

        # Increase tax slightly
        if "total_cgst" in primary:
            primary["total_cgst"] = round(float(primary["total_cgst"]) * 1.08, 2)
        if "total_sgst" in primary:
            primary["total_sgst"] = round(float(primary["total_sgst"]) * 1.08, 2)

        return primary, InconsistencySpec(
            inconsistency_type="tax_calculation_error",
            document_pair=("line_items", "totals"),
            field_name="total_cgst",
            original_value=original_tax,
            modified_value=primary.get("total_cgst"),
            modification_reason="OVERCLAIMED_TAX",
        )

    def _inject_vendor_mismatch(
        self,
        primary: Dict[str, Any],
        linked: Dict[str, Dict[str, Any]],
    ) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """Inject vendor detail mismatch."""
        po = linked.get("po", {})

        original_gstin = primary.get("vendor_gstin")

        # Slightly modify GSTIN (last character)
        if original_gstin and len(original_gstin) == 15:
            chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            new_char = self.rng.choice(chars)
            primary["vendor_gstin"] = original_gstin[:-1] + new_char

        return primary, InconsistencySpec(
            inconsistency_type="vendor_mismatch",
            document_pair=("po", "invoice"),
            field_name="vendor_gstin",
            original_value=original_gstin,
            modified_value=primary.get("vendor_gstin"),
            modification_reason="GSTIN_DISCREPANCY",
        )

    def _inject_total_mismatch(self, primary: Dict[str, Any]) -> Tuple[Dict[str, Any], InconsistencySpec]:
        """Inject total calculation mismatch."""
        original_total = primary.get("grand_total")

        # Add hidden amount
        if original_total:
            hidden_amount = self.rng.randint(500, 5000)
            primary["grand_total"] = float(original_total) + hidden_amount

        return primary, InconsistencySpec(
            inconsistency_type="total_mismatch",
            document_pair=("line_items", "grand_total"),
            field_name="grand_total",
            original_value=original_total,
            modified_value=primary.get("grand_total"),
            modification_reason="INFLATED_TOTAL",
        )

    # ── Partial Document Generation ───────────────────────────────────────────

    def create_partial_document(
        self,
        doc_fields: Dict[str, Any],
        partial_type: str,
    ) -> Tuple[Dict[str, Any], PartialDocumentSpec]:
        """
        Create a partial/incomplete document.

        Args:
            doc_fields: Original document fields
            partial_type: Type of partial document

        Returns:
            Tuple of (modified fields, partial spec)
        """
        doc_fields = dict(doc_fields)

        if partial_type == "missing_page":
            doc_fields, spec = self._create_missing_page(doc_fields)

        elif partial_type == "truncated":
            doc_fields, spec = self._create_truncated(doc_fields)

        elif partial_type == "missing_fields":
            doc_fields, spec = self._create_missing_fields(doc_fields)

        elif partial_type == "corrupted_section":
            doc_fields, spec = self._create_corrupted_section(doc_fields)

        else:
            spec = PartialDocumentSpec(
                missing_type=partial_type,
                missing_items=[],
            )

        return doc_fields, spec

    def _create_missing_page(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], PartialDocumentSpec]:
        """Simulate missing page (e.g., page 2 of 3)."""
        # Keep only partial line items
        if fields.get("line_items") and len(fields["line_items"]) > 3:
            original_count = len(fields["line_items"])
            keep_count = max(2, original_count // 2)
            fields["line_items"] = fields["line_items"][:keep_count]

            # Add continuation indicator
            fields["page_info"] = "Page 1 of 2"
            fields["continued_on_next"] = True

        # Remove totals (they're on page 2)
        removed = []
        for key in ["subtotal", "total_tax", "grand_total", "amount_in_words"]:
            if key in fields:
                del fields[key]
                removed.append(key)

        return fields, PartialDocumentSpec(
            missing_type="page",
            missing_items=removed,
            reason="scan_error",
        )

    def _create_truncated(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], PartialDocumentSpec]:
        """Create truncated document (cut off at bottom)."""
        # Truncate long text fields
        truncated = []
        for key in ["vendor_address", "ship_to", "terms_and_conditions"]:
            if key in fields and isinstance(fields[key], str):
                original = fields[key]
                if len(original) > 30:
                    fields[key] = original[:30] + "..."
                    truncated.append(key)

        # Remove footer fields
        footer_fields = ["bank_details", "signature", "authorised_signatory"]
        for key in footer_fields:
            if key in fields:
                del fields[key]
                truncated.append(key)

        return fields, PartialDocumentSpec(
            missing_type="truncated",
            missing_items=truncated,
            reason="capture_cutoff",
        )

    def _create_missing_fields(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], PartialDocumentSpec]:
        """Remove random required fields."""
        removable = ["po_reference", "irn", "supply_date", "due_date", "vehicle_number"]
        removed = []

        for key in removable:
            if key in fields and self.rng.random() < 0.5:
                del fields[key]
                removed.append(key)

        return fields, PartialDocumentSpec(
            missing_type="field",
            missing_items=removed,
            reason="incomplete_data",
        )

    def _create_corrupted_section(self, fields: Dict[str, Any]) -> Tuple[Dict[str, Any], PartialDocumentSpec]:
        """Mark section as corrupted/unreadable."""
        corrupted = []

        # Corrupt some line items
        if fields.get("line_items"):
            for i, item in enumerate(fields["line_items"]):
                if self.rng.random() < 0.3:
                    item["description"] = "[UNREADABLE]"
                    item["corrupted"] = True
                    corrupted.append(f"line_item_{i}")

        # Corrupt some fields
        for key in ["vendor_address", "ship_to"]:
            if key in fields and self.rng.random() < 0.4:
                fields[key] = "[DAMAGED/UNREADABLE]"
                corrupted.append(key)

        return fields, PartialDocumentSpec(
            missing_type="corrupted",
            missing_items=corrupted,
            reason="physical_damage",
        )

    # ── Random Anomaly Selection ──────────────────────────────────────────────

    def inject_random_anomaly(
        self,
        doc_fields: Dict[str, Any],
        anomaly_probs: Dict[str, float],
    ) -> Tuple[Dict[str, Any], Optional[AnomalySpec]]:
        """
        Inject a random anomaly based on probabilities.

        Returns:
            Tuple of (modified fields, anomaly spec or None)
        """
        for fraud_type, prob in anomaly_probs.items():
            if self.rng.random() < prob:
                return self.inject_fraud_pattern(doc_fields, fraud_type)

        return doc_fields, None

    def generate_anomaly_context(self) -> Dict[str, Any]:
        """
        Generate a lightweight anomaly context based on configured probabilities.

        Returns a dict with possible keys: `fraud_pattern`, `inconsistency`, `partial_document`.
        Each key is either None or a serializable dict describing the anomaly.
        """
        ctx: Dict[str, Any] = {}

        # Fraud pattern
        if self.cfg.get("fraud_enabled", True) and self.rng.random() < float(self.cfg.get("fraud_probability", 0.08)):
            fraud_type = self.rng.choice(list(FRAUD_PATTERNS.keys()))
            _, spec = self.inject_fraud_pattern({}, fraud_type)
            ctx["fraud_pattern"] = {
                "type": spec.anomaly_type,
                "severity": spec.severity,
                "ground_truth_label": spec.ground_truth_label,
                "affected_fields": spec.affected_fields,
            }
        else:
            ctx["fraud_pattern"] = None

        # Inconsistency
        if self.cfg.get("inconsistency_enabled", True) and self.rng.random() < float(self.cfg.get("inconsistency_probability", 0.10)):
            # pick a random inconsistency type
            inc_type = self.rng.choice(list(INCONSISTENCY_TYPES.keys()))
            inc_def = INCONSISTENCY_TYPES.get(inc_type, {})
            ctx["inconsistency"] = {
                "type": inc_type,
                "fields": inc_def.get("fields", []),
            }
        else:
            ctx["inconsistency"] = None

        # Partial document
        if self.cfg.get("partial_doc_enabled", True) and self.rng.random() < float(self.cfg.get("partial_doc_probability", 0.05)):
            # simple partial doc description
            ctx["partial_document"] = {"missing_type": "page", "missing_items": ["page_2"]}
        else:
            ctx["partial_document"] = None

        return ctx
