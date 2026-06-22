"""
validation_engine.py
--------------------
Deterministic audit validation rules for synthetic ground truth.

The content generator may deliberately inject failures. This module recomputes
business-rule labels from the generated document, database links, and line
items, then returns reason-coded PASS/FAIL/WARN labels.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from pipeline.content_generator import ContentPackage, amount_in_words

# GSTIN character to digit mapping (alphanumeric 0-35)
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# Valid Indian state codes for GSTIN (01-38)
_VALID_STATE_CODES = {
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "09",
    "10",
    "11",
    "12",
    "13",
    "14",
    "15",
    "16",
    "17",
    "18",
    "19",
    "20",
    "21",
    "22",
    "23",
    "24",
    "25",
    "26",
    "27",
    "28",
    "29",
    "30",
    "31",
    "32",
    "33",
    "34",
    "35",
    "36",
    "37",
    "38",
}


def _gstin_checksum_char(gstin_14: str) -> str:
    """
    Compute GSTIN check character using MOD 36 algorithm.

    The algorithm:
    1. For each of the 14 characters, get its value (0-9 for digits, 10-35 for A-Z)
    2. For even positions (2,4,6...), multiply by 2
    3. If result >= 36, take quotient + remainder (floor div and mod by 36)
    4. Sum all values
    5. Checksum = (36 - (sum % 36)) % 36
    6. Convert to alphanumeric character
    """
    total = 0
    for i, char in enumerate(gstin_14):
        val = _GSTIN_CHARS.index(char.upper())
        # Position is 1-indexed in spec: pos 1,3,5... = factor 1; pos 2,4,6... = factor 2
        factor = 2 if ((i + 1) % 2 == 0) else 1
        product = val * factor
        # Carry operation
        total += (product // 36) + (product % 36)

    check_val = (36 - (total % 36)) % 36
    return _GSTIN_CHARS[check_val]


def validate_gstin_checksum(gstin: str) -> bool:
    """
    Validate GSTIN format and checksum.

    GSTIN format: 2-digit state code + 10-char PAN + 1-digit entity + 1-char (Z default) + 1 checksum
    Total: 15 characters.

    This validates:
    1. Length is exactly 15 characters
    2. Format matches the expected pattern
    3. State code is valid (01-38)
    4. Checksum character is correct

    For synthetic data generation, we prioritize format validation over strict checksum
    to allow deliberate error injection.
    """
    if not gstin or len(gstin) != 15:
        return False

    gstin = gstin.upper().strip()

    # Basic format check: 2 digits + 5 alpha + 4 digits + 1 alpha + 1 alnum + 1 alnum + 1 checksum
    # Total: 15 characters
    if not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z][A-Z][0-9A-Z]$", gstin):
        return False

    # Validate state code
    state_code = gstin[:2]
    if state_code not in _VALID_STATE_CODES:
        return False

    # Compute expected checksum
    expected_check = _gstin_checksum_char(gstin[:14])

    return gstin[14] == expected_check


@dataclass
class ValidationResult:
    status: str
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ValidationEngine:
    """Rule-based validation for audit-relevant document fields."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg.get("validation", {})
        self.tolerance_pct = float(self.cfg.get("amount_tolerance_pct", 0.02))

    def validate(self, pkg: ContentPackage) -> ValidationResult:
        reasons: list[str] = []
        warnings: list[str] = []
        checks: dict[str, Any] = {}

        self._check_required_fields(pkg, reasons, checks)
        self._check_amounts(pkg, reasons, warnings, checks)
        if self.cfg.get("date_logic_checks", True):
            self._check_dates(pkg, reasons, checks)
        self._check_vendor_and_links(pkg, reasons, warnings, checks)
        self._check_tax_structure(pkg, reasons, checks)
        self._check_multi_rate_tax(pkg, reasons, warnings, checks)
        self._check_three_way_match(pkg, reasons, warnings, checks)
        self._check_policy_rules(pkg, reasons, warnings, checks)
        self._check_po_amount_limit(pkg, reasons, warnings, checks)
        self._check_status_semantics(pkg, warnings, checks)
        if self.cfg.get("gstin_checksum", True):
            self._check_gstin_checksum(pkg, reasons, warnings, checks)
        self._check_header_footer_conflict(pkg, reasons, warnings, checks)

        for reason in pkg.validation_reasons:
            if reason.startswith("FAIL:") and reason not in reasons:
                reasons.append(reason)

        status = "FAIL" if any(r.startswith("FAIL:") for r in reasons) else "PASS"
        pkg.validation_status = status
        pkg.validation_reasons = sorted(reasons)
        result = ValidationResult(
            status=status,
            reasons=sorted(reasons),
            warnings=sorted(warnings),
            checks=checks,
        )
        return result

    def _check_required_fields(self, pkg: ContentPackage, reasons: list[str], checks: dict[str, Any]) -> None:
        required = {
            "tax_invoice": [
                "invoice_number",
                "invoice_date",
                "vendor_gstin",
                "grand_total",
            ],
            "self_billing_invoice": [
                "invoice_number",
                "invoice_date",
                "supplier_gstin",
                "grand_total",
            ],
            "proforma_invoice": [
                "invoice_number",
                "invoice_date",
                "vendor_name",
                "grand_total",
            ],
            "credit_note": [
                "invoice_number",
                "invoice_date",
                "original_invoice_ref",
                "grand_total",
            ],
            "debit_note": [
                "invoice_number",
                "invoice_date",
                "original_invoice_ref",
                "grand_total",
            ],
            "recurring_invoice": [
                "invoice_number",
                "invoice_date",
                "billing_period",
                "grand_total",
            ],
            "receipt_pos": ["receipt_number", "receipt_date", "grand_total"],
            "payment_ack_receipt": [
                "receipt_number",
                "receipt_date",
                "utr_number",
                "grand_total",
            ],
            "receipt_ecommerce": ["order_number", "order_date", "grand_total"],
            "petty_cash_voucher": ["voucher_number", "employee_id", "total_amount"],
            "purchase_order": ["po_number", "po_date", "vendor_name", "grand_total"],
            "blanket_po": ["po_number", "po_date", "release_limit", "remaining_value"],
            "amended_po": ["po_number", "po_date", "amendment_version", "grand_total"],
            "grn": ["grn_number", "grn_date", "po_reference", "vendor_name"],
            "delivery_challan": ["challan_number", "vehicle_number", "vendor_name"],
            "e_way_bill": ["eway_bill_number", "vehicle_number", "valid_until"],
            "airway_bill": ["awb_number", "origin", "destination"],
            "bill_of_lading": ["awb_number", "origin", "destination"],
            "bank_statement": ["account_number", "statement_period", "closing_balance"],
            "expense_claim": ["employee_id", "claim_period", "total_amount"],
            "salary_slip": ["employee_id", "month_year", "net_salary"],
            "contract": [
                "contract_number",
                "start_date",
                "end_date",
                "total_contract_value",
            ],
            "insurance_policy": [
                "policy_number",
                "coverage_period",
                "sum_insured",
                "grand_total",
            ],
        }.get(pkg.doc_type, [])
        missing = [k for k in required if self._is_missing(pkg.doc_fields.get(k))]
        checks["required_fields"] = {"required": required, "missing": missing}
        if missing:
            reasons.append("FAIL:MISSING_FIELD")
            for key in missing:
                pkg.confidence_grades[key] = "ABSENT"

    def _check_amounts(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        f = pkg.doc_fields
        expected: float | None = None
        observed: float | None = None

        if pkg.doc_type in {
            "tax_invoice",
            "self_billing_invoice",
            "proforma_invoice",
            "credit_note",
            "debit_note",
            "recurring_invoice",
            "purchase_order",
            "blanket_po",
            "amended_po",
        }:
            subtotal = self._num(f.get("subtotal"))
            tax = self._num(f.get("total_tax"))
            if tax == 0:
                tax = self._num(f.get("total_cgst")) + self._num(f.get("total_sgst")) + self._num(f.get("total_igst"))
            expected = round(subtotal + tax + self._num(f.get("round_off")), 2)
            observed = self._num(f.get("grand_total"))

            if "net_payable" in f:
                net_expected = round(
                    observed - self._num(f.get("tds_amount")) - self._num(f.get("advance_paid")),
                    2,
                )
                net_delta = abs(net_expected - self._num(f.get("net_payable")))
                checks["net_payable"] = {
                    "expected": net_expected,
                    "observed": f.get("net_payable"),
                    "delta": net_delta,
                }
                if net_delta > self._amount_tolerance(max(abs(net_expected), 1.0)):
                    reasons.append("FAIL:AMOUNT_MISMATCH")

            words = f.get("amount_in_words")
            if words and "grand_total" in f and words != amount_in_words(observed):
                warnings.append("WARN:AMOUNT_WORDS_DIVERGE")

        elif pkg.doc_type in {"receipt_pos", "receipt_ecommerce"}:
            expected = self._num(f.get("subtotal")) - self._num(f.get("discount")) + self._num(f.get("delivery_charge")) + self._num(f.get("tax"))
            observed = self._num(f.get("grand_total"))

        elif pkg.doc_type == "payment_ack_receipt":
            expected = self._num(pkg.line_items[0].get("total")) if pkg.line_items else self._num(f.get("grand_total"))
            observed = self._num(f.get("grand_total"))

        elif pkg.doc_type == "expense_claim":
            expected = round(sum(self._num(i.get("amount")) for i in pkg.line_items), 2)
            observed = self._num(f.get("total_amount"))

        elif pkg.doc_type == "salary_slip":
            gross_expected = self._num(f.get("basic")) + self._num(f.get("hra")) + self._num(f.get("da")) + self._num(f.get("special_allowance"))
            net_expected = gross_expected - self._num(f.get("pf")) - self._num(f.get("esi")) - self._num(f.get("tds"))
            checks["salary_arithmetic"] = {
                "gross_expected": round(gross_expected, 2),
                "gross_observed": f.get("gross_salary"),
                "net_expected": round(net_expected, 2),
                "net_observed": f.get("net_salary"),
            }
            if not self._close(gross_expected, self._num(f.get("gross_salary"))) or not self._close(net_expected, self._num(f.get("net_salary"))):
                reasons.append("FAIL:AMOUNT_MISMATCH")

        elif pkg.doc_type == "bank_statement":
            expected = self._num(f.get("opening_balance")) + self._num(f.get("total_credits")) - self._num(f.get("total_debits"))
            observed = self._num(f.get("closing_balance"))

        elif pkg.doc_type == "contract":
            expected = round(sum(self._num(i.get("amount")) for i in pkg.line_items), 2)
            observed = self._num(f.get("total_contract_value"))

        elif pkg.doc_type == "insurance_policy":
            expected = self._num(f.get("premium")) + self._num(f.get("gst"))
            observed = self._num(f.get("grand_total"))

        if expected is not None and observed is not None:
            delta = round(abs(expected - observed), 2)
            checks["amount_arithmetic"] = {
                "expected": round(expected, 2),
                "observed": observed,
                "delta": delta,
            }
            if delta > self._amount_tolerance(max(abs(expected), 1.0)):
                reasons.append("FAIL:AMOUNT_MISMATCH")

    def _check_dates(self, pkg: ContentPackage, reasons: list[str], checks: dict[str, Any]) -> None:
        f = pkg.doc_fields
        date_checks: dict[str, Any] = {}
        inv = self._date(f.get("invoice_date"))
        po_date = self._date(pkg.po_record.get("po_date") if pkg.po_record else None)
        due = self._date(f.get("due_date"))
        supply = self._date(f.get("supply_date"))

        if inv and po_date:
            date_checks["invoice_after_po"] = inv >= po_date
            if inv < po_date:
                reasons.append("FAIL:DATE_LOGIC")
        if inv and due:
            date_checks["invoice_before_due"] = inv <= due
            if inv > due:
                reasons.append("FAIL:DATE_LOGIC")
        if inv and supply:
            date_checks["supply_not_after_invoice"] = supply <= inv
            if supply > inv:
                reasons.append("FAIL:DATE_LOGIC")

        start = self._date(f.get("start_date"))
        end = self._date(f.get("end_date"))
        if start and end:
            date_checks["contract_end_after_start"] = end > start
            if end <= start:
                reasons.append("FAIL:DATE_LOGIC")
        checks["date_logic"] = date_checks

    def _check_vendor_and_links(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        # Link confidence uses standardized labels:
        # - CERTAIN_LINK: Direct match with visible reference on document
        # - PROBABLE_LINK: Reference exists but not visible on document face
        # - AMBIGUOUS: Multiple possible matches or unclear reference
        # - NO_LINK: No database record link established
        link = {
            "vendor_id": pkg.vendor_id,
            "po_id": pkg.po_id,
            "grn_id": pkg.grn_id,
            "link_confidence": "NO_LINK",
        }
        if pkg.vendor_id and pkg.vendor_record:
            link["link_confidence"] = "CERTAIN_LINK"
        if (
            pkg.po_id
            and not pkg.doc_fields.get("po_reference")
            and pkg.doc_type in {"tax_invoice", "proforma_invoice", "credit_note", "recurring_invoice"}
        ):
            link["link_confidence"] = "PROBABLE_LINK"
            warnings.append("WARN:PO_REFERENCE_NOT_VISIBLE")
        if pkg.po_record and pkg.vendor_id and pkg.po_record.get("vendor_id") != pkg.vendor_id:
            reasons.append("FAIL:LINK_MISMATCH")
        if pkg.vendor_record and pkg.doc_fields.get("vendor_gstin"):
            link["vendor_gstin_matches_db"] = pkg.doc_fields["vendor_gstin"] == pkg.vendor_record.get("gstin")
            if not link["vendor_gstin_matches_db"]:
                reasons.append("FAIL:LINK_MISMATCH")
        checks["linking"] = link

    def _check_tax_structure(self, pkg: ContentPackage, reasons: list[str], checks: dict[str, Any]) -> None:
        if pkg.doc_type not in {
            "tax_invoice",
            "self_billing_invoice",
            "proforma_invoice",
            "credit_note",
            "debit_note",
            "recurring_invoice",
        }:
            return
        f = pkg.doc_fields
        interstate = bool(f.get("is_interstate"))
        cgst = abs(self._num(f.get("total_cgst")))
        sgst = abs(self._num(f.get("total_sgst")))
        igst = abs(self._num(f.get("total_igst")))
        tax_ok = (igst > 0 and cgst == 0 and sgst == 0) if interstate else (igst == 0)
        checks["gst_structure"] = {"interstate": interstate, "ok": tax_ok}
        if not tax_ok:
            reasons.append("FAIL:TAX_CALCULATION")

    def _check_three_way_match(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        tags = set(pkg.diversity_profile.get("all_tags", []))
        if "validation_three_way_match" not in tags and pkg.doc_type not in {
            "tax_invoice",
            "self_billing_invoice",
            "delivery_challan",
            "e_way_bill",
        }:
            return
        result = {"checked": bool(pkg.po_record), "qty_mismatches": []}
        if pkg.po_record and pkg.line_items:
            po_by_line = {line.get("line_no"): line for line in pkg.po_record.get("line_items", [])}
            grn_by_line = {}
            if pkg.grn_record:
                grn_by_line = {line.get("line_no"): line for line in pkg.grn_record.get("received_items", [])}
            for item in pkg.line_items:
                line_no = item.get("line_no")
                po_line = po_by_line.get(line_no)
                if not po_line:
                    continue
                invoice_qty = self._num(item.get("qty", item.get("received_qty")))
                limit_qty = self._num(grn_by_line.get(line_no, {}).get("received_qty", po_line.get("qty")))
                if invoice_qty and limit_qty and invoice_qty > limit_qty * 1.02:
                    result["qty_mismatches"].append(
                        {
                            "line_no": line_no,
                            "invoice_qty": invoice_qty,
                            "allowed_qty": limit_qty,
                        }
                    )
        if result["qty_mismatches"]:
            reasons.append("FAIL:THREE_WAY_MATCH")
        checks["three_way_match"] = result

    def _check_policy_rules(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        tags = set(pkg.diversity_profile.get("all_tags", []))
        policy = {"checked": "validation_policy_rule" in tags}
        amount = self._num(
            pkg.doc_fields.get(
                "grand_total",
                pkg.doc_fields.get("total_amount", pkg.doc_fields.get("total_contract_value")),
            )
        )
        if "validation_policy_rule" in tags:
            if amount > 100000 and not pkg.doc_fields.get("approved_by") and not pkg.doc_fields.get("manager_approval"):
                reasons.append("FAIL:POLICY_RULE")
                policy["dual_approval_missing"] = True
            if pkg.vendor_record and pkg.vendor_record.get("is_msme") and str(pkg.doc_fields.get("payment_terms", "")).startswith("Net 90"):
                warnings.append("WARN:MSME_PAYMENT_TERM_LONG")
                policy["msme_payment_term_warning"] = True
        checks["policy_rules"] = policy

    def _check_status_semantics(self, pkg: ContentPackage, warnings: list[str], checks: dict[str, Any]) -> None:
        status = str(pkg.doc_fields.get("doc_status", "")).upper()
        flags = []
        for token in ("DUPLICATE", "TRIPLICATE", "DRAFT", "PROFORMA", "CANCELLED"):
            if token in status:
                flags.append(token)
        if flags:
            warnings.append("WARN:DOCUMENT_STATUS_" + "_".join(flags))
        checks["document_status"] = {"raw": status, "flags": flags}

    def _check_gstin_checksum(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        """Validate GSTIN format and checksum for vendor and buyer."""
        gstin_fields = ["vendor_gstin", "buyer_gstin", "supplier_gstin", "consignee_gstin"]
        result = {"checked": [], "valid": [], "invalid": []}

        for field_name in gstin_fields:
            gstin = pkg.doc_fields.get(field_name)
            if gstin and isinstance(gstin, str) and len(gstin) == 15:
                result["checked"].append(field_name)
                if validate_gstin_checksum(gstin):
                    result["valid"].append(field_name)
                else:
                    result["invalid"].append(field_name)
                    reasons.append(f"FAIL:GSTIN_CHECKSUM_{field_name.upper()}")
                    pkg.confidence_grades[field_name] = "CORRUPT"

        checks["gstin_checksum"] = result

    def _check_multi_rate_tax(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        """
        Validate multi-rate GST calculation when line items have different tax rates.
        Ensures per-rate subtotals sum correctly to total tax.
        """
        if pkg.doc_type not in {
            "tax_invoice",
            "self_billing_invoice",
            "proforma_invoice",
            "credit_note",
            "debit_note",
            "recurring_invoice",
        }:
            return

        if not pkg.line_items:
            return

        # Group line items by tax rate
        rate_groups: dict[float, list[dict]] = {}
        for item in pkg.line_items:
            rate = self._num(item.get("gst_rate", item.get("tax_rate", 0)))
            if rate not in rate_groups:
                rate_groups[rate] = []
            rate_groups[rate].append(item)

        if len(rate_groups) <= 1:
            checks["multi_rate_tax"] = {"single_rate": True, "checked": False}
            return

        # Calculate expected tax per rate
        result = {"single_rate": False, "checked": True, "rate_details": []}
        total_computed_tax = 0.0

        for rate, items in rate_groups.items():
            rate_subtotal = sum(self._num(i.get("amount", i.get("taxable_value", 0))) for i in items)
            expected_tax = round(rate_subtotal * rate / 100, 2)
            total_computed_tax += expected_tax
            result["rate_details"].append(
                {
                    "rate": rate,
                    "subtotal": round(rate_subtotal, 2),
                    "expected_tax": expected_tax,
                }
            )

        # Compare with document total tax
        f = pkg.doc_fields
        doc_total_tax = self._num(f.get("total_tax"))
        if doc_total_tax == 0:
            doc_total_tax = self._num(f.get("total_cgst")) + self._num(f.get("total_sgst")) + self._num(f.get("total_igst"))

        result["computed_total_tax"] = round(total_computed_tax, 2)
        result["document_total_tax"] = doc_total_tax
        delta = abs(total_computed_tax - doc_total_tax)
        result["delta"] = round(delta, 2)

        if delta > self._amount_tolerance(max(abs(total_computed_tax), 1.0)):
            reasons.append("FAIL:MULTI_RATE_TAX_MISMATCH")

        checks["multi_rate_tax"] = result

    def _check_po_amount_limit(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        """
        Validate invoice amount against PO authorized limit.
        For blanket POs, check remaining value; for regular POs, check total.
        """
        if not pkg.po_record:
            checks["po_amount_limit"] = {"checked": False}
            return

        result = {"checked": True}
        invoice_amount = self._num(pkg.doc_fields.get("grand_total", pkg.doc_fields.get("net_payable")))

        po_type = pkg.po_record.get("po_type", "standard")

        if po_type == "blanket":
            # For blanket PO, check against remaining value
            remaining = self._num(pkg.po_record.get("remaining_value"))
            result["po_type"] = "blanket"
            result["remaining_value"] = remaining
            result["invoice_amount"] = invoice_amount

            if invoice_amount > remaining:
                reasons.append("FAIL:PO_AMOUNT_LIMIT_EXCEEDED")
                result["exceeded"] = True
            else:
                result["exceeded"] = False
        else:
            # For standard PO, check against total PO value
            po_total = self._num(pkg.po_record.get("grand_total", pkg.po_record.get("po_value")))
            result["po_type"] = "standard"
            result["po_total"] = po_total
            result["invoice_amount"] = invoice_amount

            # Allow 2% tolerance for rounding
            if invoice_amount > po_total * 1.02:
                reasons.append("FAIL:PO_AMOUNT_LIMIT_EXCEEDED")
                result["exceeded"] = True
            else:
                result["exceeded"] = False

        checks["po_amount_limit"] = result

    def _check_header_footer_conflict(
        self,
        pkg: ContentPackage,
        reasons: list[str],
        warnings: list[str],
        checks: dict[str, Any],
    ) -> None:
        """
        Check for header vs footer total conflicts.
        Some documents may have totals in both header and footer that should match.
        """
        f = pkg.doc_fields
        result = {"checked": False, "conflict": False}

        # Check for header_total vs grand_total (footer)
        header_total = f.get("header_total", f.get("summary_total"))
        footer_total = f.get("grand_total", f.get("footer_total"))

        if header_total is not None and footer_total is not None:
            result["checked"] = True
            header_val = self._num(header_total)
            footer_val = self._num(footer_total)
            result["header_total"] = header_val
            result["footer_total"] = footer_val

            delta = abs(header_val - footer_val)
            if delta > self._amount_tolerance(max(abs(header_val), 1.0)):
                result["conflict"] = True
                result["delta"] = round(delta, 2)
                reasons.append("FAIL:HEADER_FOOTER_CONFLICT")

        # Also check for line items sum vs totals
        if pkg.line_items:
            line_sum = sum(self._num(i.get("total", i.get("amount", 0))) for i in pkg.line_items)
            subtotal = self._num(f.get("subtotal"))

            if subtotal > 0 and line_sum > 0:
                result["line_items_sum"] = round(line_sum, 2)
                result["subtotal"] = subtotal
                delta = abs(line_sum - subtotal)
                if delta > self._amount_tolerance(max(abs(line_sum), 1.0)):
                    result["line_subtotal_conflict"] = True
                    warnings.append("WARN:LINE_ITEMS_SUBTOTAL_MISMATCH")

        checks["header_footer_conflict"] = result

    def _amount_tolerance(self, base: float) -> float:
        fraction = self.tolerance_pct if self.tolerance_pct <= 1 else self.tolerance_pct / 100.0
        return max(0.5, abs(base) * fraction)

    def _close(self, expected: float, observed: float) -> bool:
        return abs(expected - observed) <= self._amount_tolerance(max(abs(expected), 1.0))

    @staticmethod
    def _is_missing(value: Any) -> bool:
        return value is None or value == "" or value == []

    @staticmethod
    def _num(value: Any) -> float:
        if value is None or value == "":
            return 0.0
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _date(value: Any) -> date | None:
        if not value:
            return None
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            return None
