"""
content_generator.py
────────────────────
Generates the *logical content* of each document sample:
  • document type + industry + locale selection
  • structured field values (amounts, dates, identifiers, line items)
  • cross-document linkages (invoice ↔ PO ↔ GRN)
  • controlled error injection (typos, mismatches, missing fields)
  • ground-truth validation labels

Returns a ContentPackage dict consumed by all downstream modules.
"""

from __future__ import annotations

import hashlib
import random
import string
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any

from faker import Faker
from pipeline.database_simulator import HSN_CODES, DatabaseSimulator, _gstin_from_pan, _random_date_between, _random_pan

# ── Locale → Faker locale map ─────────────────────────────────────────────────
LOCALE_MAP = {
    "english_only": "en_IN",
    "hindi_mixed": "hi_IN",
    "kannada_mixed": "en_IN",
    "tamil_mixed": "en_IN",
    "telugu_mixed": "en_IN",
    "marathi_mixed": "mr_IN",
    "gujarati_mixed": "en_IN",
    "punjabi_mixed": "en_IN",
    "urdu_mixed": "en_IN",
}

# Vernacular labels for fields per locale
FIELD_LABELS: dict[str, dict[str, str]] = {
    "english_only": {
        "invoice_no": "Invoice No.",
        "date": "Date",
        "total": "Total Amount",
        "vendor": "Vendor",
        "bill_to": "Bill To",
        "ship_to": "Ship To",
        "gst": "GST",
        "taxable": "Taxable Amount",
        "grand_total": "Grand Total",
    },
    "hindi_mixed": {
        "invoice_no": "चालान सं.",
        "date": "तारीख",
        "total": "कुल राशि",
        "vendor": "विक्रेता",
        "bill_to": "बिलिंग पता",
        "ship_to": "शिपिंग पता",
        "gst": "जीएसटी",
        "taxable": "कर योग्य राशि",
        "grand_total": "सकल कुल",
    },
    "kannada_mixed": {
        "invoice_no": "ಇನ್‌ವಾಯ್ಸ್ ಸಂ.",
        "date": "ದಿನಾಂಕ",
        "total": "ಒಟ್ಟು ಮೊತ್ತ",
        "vendor": "ಮಾರಾಟಗಾರ",
        "bill_to": "ಬಿಲ್ ಟು",
        "ship_to": "ಶಿಪ್ ಟು",
        "gst": "ಜಿಎಸ್‌ಟಿ",
        "taxable": "ತೆರಿಗೆ ಮೊತ್ತ",
        "grand_total": "ಒಟ್ಟು ಮೊತ್ತ",
    },
    "tamil_mixed": {
        "invoice_no": "விலைப்பட்டியல் எண்.",
        "date": "தேதி",
        "total": "மொத்தம்",
        "vendor": "விற்பனையாளர்",
        "bill_to": "பில் டு",
        "ship_to": "கப்பல் டு",
        "gst": "ஜிஎஸ்டி",
        "taxable": "வரிக்குரிய தொகை",
        "grand_total": "மொத்த தொகை",
    },
    "telugu_mixed": {
        "invoice_no": "ఇన్వాయిస్ నం.",
        "date": "తేదీ",
        "total": "మొత్తం",
        "vendor": "విక్రేత",
        "bill_to": "బిల్ టు",
        "ship_to": "షిప్ టు",
        "gst": "జీఎస్టీ",
        "taxable": "పన్ను మొత్తం",
        "grand_total": "గ్రాండ్ టోటల్",
    },
    "marathi_mixed": {
        "invoice_no": "पावती क्र.",
        "date": "तारीख",
        "total": "एकूण रक्कम",
        "vendor": "विक्रेता",
        "bill_to": "बिल टू",
        "ship_to": "शिप टू",
        "gst": "जीएसटी",
        "taxable": "करपात्र रक्कम",
        "grand_total": "एकूण",
    },
    "gujarati_mixed": {
        "invoice_no": "ઇન્વોઇસ નં.",
        "date": "તારીખ",
        "total": "કુલ રકમ",
        "vendor": "વેચાણકર્તા",
        "bill_to": "બિલ ટુ",
        "ship_to": "શિપ ટુ",
        "gst": "જીએસટી",
        "taxable": "કરપાત્ર રકમ",
        "grand_total": "ગ્રાન્ડ ટોટલ",
    },
    "punjabi_mixed": {
        "invoice_no": "ਇਨਵੌਇਸ ਨੰ.",
        "date": "ਤਾਰੀਖ",
        "total": "ਕੁੱਲ ਰਕਮ",
        "vendor": "ਵਿਕਰੇਤਾ",
        "bill_to": "ਬਿੱਲ ਟੂ",
        "ship_to": "ਸ਼ਿਪ ਟੂ",
        "gst": "ਜੀਐਸਟੀ",
        "taxable": "ਟੈਕਸਯੋਗ ਰਕਮ",
        "grand_total": "ਗ੍ਰੈਂਡ ਟੋਟਲ",
    },
    "urdu_mixed": {
        "invoice_no": "انوائس نمبر",
        "date": "تاریخ",
        "total": "کل رقم",
        "vendor": "فروخت کنندہ",
        "bill_to": "بل ٹو",
        "ship_to": "شپ ٹو",
        "gst": "جی ایس ٹی",
        "taxable": "ٹیکس قابل رقم",
        "grand_total": "مجموعی ٹوٹل",
    },
}

# Units per industry
INDUSTRY_UNITS = {
    "retail": ["Nos", "Pcs", "Box", "Kg", "Ltr", "Set", "Pack"],
    "manufacturing": ["Nos", "Kg", "MT", "Mtr", "SqMtr", "Set", "Unit"],
    "construction": ["SqFt", "SqMtr", "MT", "Nos", "RMtr", "LS"],
    "healthcare": ["Strip", "Vial", "Box", "Nos", "Unit"],
    "logistics": ["Kg", "MT", "CBM", "Trip", "Container", "Parcel"],
    "it_services": ["Hours", "Days", "Months", "License", "User", "Unit"],
    "agriculture": ["Kg", "Quintal", "MT", "Bag", "Ltr"],
    "government": ["Nos", "LS", "Unit", "SqMtr", "RMtr"],
    "education": ["Months", "Semester", "Year", "Unit"],
    "hospitality": ["Night", "Pax", "Cover", "Unit"],
}

DOCUMENT_STATUS_OPTIONS = {
    "tax_invoice": ["ORIGINAL", "DUPLICATE", "TRIPLICATE"],
    "proforma_invoice": ["PROFORMA", "FOR APPROVAL"],
    "credit_note": ["CREDIT NOTE"],
    "recurring_invoice": ["ORIGINAL"],
    "receipt_pos": ["RECEIPT"],
    "receipt_ecommerce": ["ORDER CONFIRMATION"],
    "purchase_order": ["PURCHASE ORDER"],
    "amended_po": ["AMENDED PO"],
    "grn": ["GOODS RECEIPT NOTE"],
    "bank_statement": ["STATEMENT"],
    "expense_claim": ["EXPENSE CLAIM"],
    "salary_slip": ["PAY SLIP"],
    "contract": ["SERVICE AGREEMENT"],
}


# ── Indian number formatting ───────────────────────────────────────────────────


def format_indian(amount: float) -> str:
    """Format 120000 → '1,20,000'"""
    s = f"{abs(amount):.2f}"
    integer, decimal = s.split(".")
    if len(integer) <= 3:
        return f"{'−' if amount < 0 else ''}₹{integer}.{decimal}"
    last3 = integer[-3:]
    rest = integer[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    formatted = ",".join(reversed(groups)) + "," + last3
    return f"{'−' if amount < 0 else ''}₹{formatted}.{decimal}"


def amount_in_words(amount: float) -> str:
    """Rudimentary Indian amount-in-words (for millions kept simple)."""
    ones = [
        "",
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Ten",
        "Eleven",
        "Twelve",
        "Thirteen",
        "Fourteen",
        "Fifteen",
        "Sixteen",
        "Seventeen",
        "Eighteen",
        "Nineteen",
    ]
    tens = [
        "",
        "",
        "Twenty",
        "Thirty",
        "Forty",
        "Fifty",
        "Sixty",
        "Seventy",
        "Eighty",
        "Ninety",
    ]

    def _two_digits(n: int) -> str:
        if n < 20:
            return ones[n]
        return tens[n // 10] + (" " + ones[n % 10] if n % 10 else "")

    def _three_digits(n: int) -> str:
        if n >= 100:
            return ones[n // 100] + " Hundred" + (" " + _two_digits(n % 100) if n % 100 else "")
        return _two_digits(n)

    n = abs(int(round(amount)))
    if n == 0:
        return "Zero Rupees Only"
    parts = []
    if n >= 10_000_000:
        parts.append(_three_digits(n // 10_000_000) + " Crore")
        n %= 10_000_000
    if n >= 100_000:
        parts.append(_two_digits(n // 100_000) + " Lakh")
        n %= 100_000
    if n >= 1_000:
        parts.append(_two_digits(n // 1_000) + " Thousand")
        n %= 1_000
    if n:
        parts.append(_three_digits(n))
    return "Rupees " + " ".join(parts) + " Only"


# ── IRN generator ──────────────────────────────────────────────────────────────


def generate_irn(invoice_number: str, gstin: str, date_str: str) -> str:
    payload = f"{gstin}|{invoice_number}|{date_str}"
    return hashlib.sha256(payload.encode()).hexdigest()


# ── Error injection helpers ───────────────────────────────────────────────────


def inject_typo(s: str, rng: random.Random) -> str:
    """Transpose two adjacent characters in a string."""
    if len(s) < 3:
        return s
    idx = rng.randint(0, len(s) - 2)
    lst = list(s)
    lst[idx], lst[idx + 1] = lst[idx + 1], lst[idx]
    return "".join(lst)


def inject_amount_mismatch(total: float, rng: random.Random) -> float:
    """Return a wrong total (±5–15% off)."""
    factor = rng.uniform(0.85, 1.15)
    return round(total * factor, 2)


# ── Content package dataclass ─────────────────────────────────────────────────


@dataclass
class ContentPackage:
    sample_id: str
    doc_type: str
    industry: str
    locale: str
    template_variant: int

    # Document fields
    doc_fields: dict[str, Any] = field(default_factory=dict)
    line_items: list[dict] = field(default_factory=list)
    field_labels: dict[str, str] = field(default_factory=dict)

    # Cross-document links
    vendor_id: str | None = None
    po_id: str | None = None
    grn_id: str | None = None

    # DB records (embedded for rendering)
    vendor_record: dict | None = None
    po_record: dict | None = None
    grn_record: dict | None = None

    # Ground truth
    validation_status: str = "PASS"
    validation_reasons: list[str] = field(default_factory=list)
    confidence_grades: dict[str, str] = field(default_factory=dict)

    # Metadata
    error_flags: list[str] = field(default_factory=list)
    amount_in_words: str = ""
    irn: str | None = None
    diversity_profile: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ── Main content generator ────────────────────────────────────────────────────


class ContentGenerator:
    """
    Generates a ContentPackage for one sample given:
      - doc_type, industry, locale (sampled by orchestrator)
      - access to the shared DatabaseSimulator
      - error injection config
    """

    def __init__(self, db: DatabaseSimulator, cfg: dict[str, Any], seed: int = 0):
        self.db = db
        self.cfg = cfg
        self.err_cfg = cfg.get("error_injection", {})
        self.val_cfg = cfg.get("validation", {})
        self.rng = random.Random(seed)
        self._fakers: dict[str, Faker] = {}

    def _faker(self, locale: str) -> Faker:
        if locale not in self._fakers:
            try:
                self._fakers[locale] = Faker(LOCALE_MAP.get(locale, "en_IN"))
            except Exception:
                self._fakers[locale] = Faker("en_IN")
        return self._fakers[locale]

    # ── Public entry point ────────────────────────────────────────────────────

    def generate(
        self,
        sample_id: str,
        doc_type: str,
        industry: str,
        locale: str,
        template_variant: int,
        diversity_profile: dict[str, Any] | None = None,
    ) -> ContentPackage:
        pkg = ContentPackage(
            sample_id=sample_id,
            doc_type=doc_type,
            industry=industry,
            locale=locale,
            template_variant=template_variant,
            field_labels=FIELD_LABELS.get(locale, FIELD_LABELS["english_only"]),
            diversity_profile=diversity_profile or {},
        )

        dispatch = {
            "tax_invoice": self._gen_tax_invoice,
            "proforma_invoice": self._gen_proforma_invoice,
            "credit_note": self._gen_credit_note,
            "debit_note": self._gen_debit_note,
            "recurring_invoice": self._gen_recurring_invoice,
            "self_billing_invoice": self._gen_self_billing_invoice,
            "receipt_pos": self._gen_pos_receipt,
            "receipt_ecommerce": self._gen_ecommerce_receipt,
            "payment_ack_receipt": self._gen_payment_ack_receipt,
            "petty_cash_voucher": self._gen_petty_cash_voucher,
            "purchase_order": self._gen_purchase_order,
            "blanket_po": self._gen_blanket_po,
            "amended_po": self._gen_amended_po,
            "grn": self._gen_grn,
            "delivery_challan": self._gen_delivery_challan,
            "e_way_bill": self._gen_e_way_bill,
            "airway_bill": self._gen_airway_bill,
            "bill_of_lading": self._gen_airway_bill,
            "bank_statement": self._gen_bank_statement,
            "expense_claim": self._gen_expense_claim,
            "salary_slip": self._gen_salary_slip,
            "contract": self._gen_contract,
            "insurance_policy": self._gen_insurance_policy,
        }
        gen_fn = dispatch.get(doc_type, self._gen_tax_invoice)
        gen_fn(pkg)
        self._apply_diversity_profile(pkg)
        self._apply_error_injection(pkg)
        return pkg

    # ── Document generators ───────────────────────────────────────────────────

    def _gen_tax_invoice(self, pkg: ContentPackage) -> None:
        po_id = self.db.random_po_id()
        po = self.db.get_po(po_id)
        vid = po["vendor_id"] if po else self.db.random_vendor_id()
        vendor = self.db.get_vendor(vid)
        grn = self.db.get_grn_for_po(po_id)

        pkg.vendor_id = vid
        pkg.po_id = po_id
        pkg.grn_id = grn["grn_id"] if grn else None
        pkg.vendor_record = vendor
        pkg.po_record = po
        pkg.grn_record = grn

        inv_date = (
            _random_date_between(date.fromisoformat(po["po_date"]), date.today()) if po else date.today() - timedelta(days=self.rng.randint(1, 60))
        )

        invoice_no = self._gen_invoice_number()
        supply_date = inv_date - timedelta(days=self.rng.randint(0, 10))
        due_days = (
            int(vendor.get("payment_terms", "Net 30").replace("Net ", "").replace(" on receipt", "0"))
            if "Net" in vendor.get("payment_terms", "Net 30")
            else 30
        )
        due_date = inv_date + timedelta(days=due_days)

        interstate = vendor["state_code"] != "29"  # 29 = Karnataka (buyer's home)
        units = INDUSTRY_UNITS.get(pkg.industry, ["Nos"])
        n_lines = self.rng.randint(1, 8)
        lines = self._gen_invoice_lines(n_lines, interstate, units)

        subtotal = round(sum(line["taxable_amount"] for line in lines), 2)
        total_cgst = round(sum(line["cgst"] for line in lines), 2)
        total_sgst = round(sum(line["sgst"] for line in lines), 2)
        total_igst = round(sum(line["igst"] for line in lines), 2)
        total_tax = round(total_cgst + total_sgst + total_igst, 2)
        tds_rate = self.rng.choice([0, 0, 0, 1, 2]) / 100
        tds_amount = round(subtotal * tds_rate, 2)
        advance = round(subtotal * self.rng.choice([0, 0, 0, 0.20, 0.30]), 2)
        round_off = round(self.rng.uniform(-0.99, 0.99), 2)
        grand_total = round(subtotal + total_tax + round_off, 2)
        net_payable = round(grand_total - tds_amount - advance, 2)

        irn = generate_irn(invoice_no, vendor["gstin"], inv_date.isoformat()) if self.rng.random() < 0.6 else None

        pkg.line_items = lines
        pkg.irn = irn
        pkg.amount_in_words = amount_in_words(grand_total)
        pkg.doc_fields = {
            "invoice_number": invoice_no,
            "invoice_date": inv_date.isoformat(),
            "supply_date": supply_date.isoformat(),
            "due_date": due_date.isoformat(),
            "doc_status": self.rng.choice(DOCUMENT_STATUS_OPTIONS["tax_invoice"]),
            "vendor_name": vendor["name"],
            "vendor_address": vendor["address"],
            "vendor_gstin": vendor["gstin"],
            "vendor_pan": vendor["pan"],
            "buyer_name": "M/s. Audit Corp Private Limited",
            "buyer_address": "No. 42, MG Road, Bengaluru – 560001, Karnataka",
            "buyer_gstin": "29AABCA1234R1ZX",
            "place_of_supply": vendor["state_name"],
            "po_reference": po["po_number"] if po else "",
            "subtotal": subtotal,
            "total_cgst": total_cgst,
            "total_sgst": total_sgst,
            "total_igst": total_igst,
            "total_tax": total_tax,
            "tds_rate": tds_rate * 100,
            "tds_amount": tds_amount,
            "advance_paid": advance,
            "round_off": round_off,
            "grand_total": grand_total,
            "net_payable": net_payable,
            "amount_in_words": pkg.amount_in_words,
            "payment_terms": vendor["payment_terms"],
            "bank_account": vendor["bank_account"],
            "bank_ifsc": vendor["bank_ifsc"],
            "irn": irn or "",
            "is_interstate": interstate,
        }
        pkg.validation_status = "PASS"

    def _gen_proforma_invoice(self, pkg: ContentPackage) -> None:
        self._gen_tax_invoice(pkg)
        pkg.doc_fields["doc_status"] = "PROFORMA – NOT A TAX INVOICE"
        pkg.doc_fields["invoice_number"] = "PRO-" + pkg.doc_fields["invoice_number"]
        pkg.doc_fields["irn"] = ""
        pkg.irn = None

    def _gen_credit_note(self, pkg: ContentPackage) -> None:
        self._gen_tax_invoice(pkg)
        # Negate amounts
        for k in [
            "subtotal",
            "total_cgst",
            "total_sgst",
            "total_igst",
            "total_tax",
            "grand_total",
            "net_payable",
        ]:
            pkg.doc_fields[k] = -abs(pkg.doc_fields[k])
        for line in pkg.line_items:
            line["total"] = -abs(line["total"])
        pkg.doc_fields["doc_status"] = "CREDIT NOTE"
        original_inv = self._gen_invoice_number()
        pkg.doc_fields["original_invoice_ref"] = original_inv
        pkg.doc_fields["reason_code"] = self.rng.choice(["Goods Returned", "Price Correction", "Short Delivery", "Cancelled Order"])

    def _gen_debit_note(self, pkg: ContentPackage) -> None:
        self._gen_tax_invoice(pkg)
        pkg.doc_fields["doc_status"] = "DEBIT NOTE"
        pkg.doc_fields["original_invoice_ref"] = self._gen_invoice_number()
        pkg.doc_fields["reason_code"] = self.rng.choice(
            [
                "Additional Freight",
                "Rate Difference",
                "Tax Adjustment",
                "Quantity Reconciliation",
            ]
        )

    def _gen_self_billing_invoice(self, pkg: ContentPackage) -> None:
        self._gen_tax_invoice(pkg)
        vendor_name = pkg.doc_fields.get("vendor_name", "")
        vendor_addr = pkg.doc_fields.get("vendor_address", "")
        vendor_gstin = pkg.doc_fields.get("vendor_gstin", "")
        pkg.doc_fields["doc_status"] = "SELF-BILLING TAX INVOICE"
        pkg.doc_fields["supplier_name"] = vendor_name
        pkg.doc_fields["supplier_address"] = vendor_addr
        pkg.doc_fields["supplier_gstin"] = vendor_gstin
        pkg.doc_fields["vendor_name"] = pkg.doc_fields.get("buyer_name", "Audit Corp Private Limited")
        pkg.doc_fields["vendor_address"] = pkg.doc_fields.get("buyer_address", "")
        pkg.doc_fields["vendor_gstin"] = pkg.doc_fields.get("buyer_gstin", "")
        pkg.doc_fields["self_billing_reason"] = self.rng.choice(
            [
                "Reverse charge accounting",
                "Unregistered supplier settlement",
                "Recipient-created invoice",
            ]
        )

    def _gen_recurring_invoice(self, pkg: ContentPackage) -> None:
        self._gen_tax_invoice(pkg)
        today = date.today()
        period_start = today.replace(day=1)
        period_end = (period_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        pkg.doc_fields["billing_period"] = f"{period_start.isoformat()} to {period_end.isoformat()}"
        pkg.doc_fields["billing_cycle"] = self.rng.choice(["Monthly", "Quarterly", "Annual"])
        pkg.doc_fields["standing_order_ref"] = f"SO-{self.rng.randint(1000, 9999)}"

    def _gen_pos_receipt(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        units = ["Nos", "Kg", "Ltr", "Pcs"]
        n_lines = self.rng.randint(2, 12)
        lines = []
        for i in range(n_lines):
            qty = self.rng.randint(1, 5)
            price = round(self.rng.uniform(10, 500), 2)
            total = round(qty * price, 2)
            lines.append(
                {
                    "line_no": i + 1,
                    "description": fake.word().title(),
                    "qty": qty,
                    "unit": self.rng.choice(units),
                    "unit_price": price,
                    "total": total,
                }
            )

        subtotal = round(sum(line["total"] for line in lines), 2)
        tax = round(subtotal * 0.05, 2)
        grand = round(subtotal + tax, 2)

        pkg.line_items = lines
        pkg.amount_in_words = amount_in_words(grand)
        pkg.doc_fields = {
            "merchant_name": fake.company(),
            "merchant_address": fake.address().replace("\n", ", "),
            "merchant_gstin": _gstin_from_pan("29", _random_pan()),
            "receipt_number": f"RCP-{self.rng.randint(10000, 99999)}",
            "receipt_date": (date.today() - timedelta(days=self.rng.randint(0, 90))).isoformat(),
            "cashier": fake.first_name(),
            "subtotal": subtotal,
            "tax": tax,
            "grand_total": grand,
            "payment_mode": self.rng.choice(["Cash", "UPI", "Card", "Wallet"]),
            "doc_status": "RECEIPT",
        }
        pkg.po_id = None
        pkg.grn_id = None

    def _gen_ecommerce_receipt(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        n_lines = self.rng.randint(1, 6)
        lines = []
        for i in range(n_lines):
            price = round(self.rng.uniform(99, 4999), 2)
            qty = self.rng.randint(1, 3)
            lines.append(
                {
                    "line_no": i + 1,
                    "description": fake.word().title() + " " + fake.word().title(),
                    "qty": qty,
                    "unit_price": price,
                    "total": round(qty * price, 2),
                }
            )
        subtotal = round(sum(line["total"] for line in lines), 2)
        discount = round(subtotal * self.rng.uniform(0, 0.20), 2)
        delivery = round(self.rng.choice([0, 0, 40, 60, 99]), 2)
        tax = round((subtotal - discount) * 0.18, 2)
        grand = round(subtotal - discount + delivery + tax, 2)
        promo = self.rng.choice(["SAVE10", "FLAT200", "NEWUSER", ""]) if self.rng.random() < 0.4 else ""

        pkg.line_items = lines
        pkg.doc_fields = {
            "platform": self.rng.choice(["FlipMart", "AmazIn", "MynDeal", "SnapBuy"]),
            "order_number": f"OD{self.rng.randint(10**10, 10**11)}",
            "order_date": (date.today() - timedelta(days=self.rng.randint(1, 30))).isoformat(),
            "delivery_address": fake.address().replace("\n", ", "),
            "subtotal": subtotal,
            "discount": discount,
            "promo_code": promo,
            "delivery_charge": delivery,
            "tax": tax,
            "grand_total": grand,
            "estimated_delivery": (date.today() + timedelta(days=self.rng.randint(1, 7))).isoformat(),
            "doc_status": "ORDER CONFIRMATION",
        }

    def _gen_payment_ack_receipt(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        paid = round(self.rng.uniform(500, 500000), 2)
        pkg.line_items = [
            {
                "line_no": 1,
                "description": "Payment received against invoice",
                "qty": 1,
                "unit": "Txn",
                "total": paid,
            }
        ]
        pkg.amount_in_words = amount_in_words(paid)
        pkg.doc_fields = {
            "receipt_number": f"PAY-{self.rng.randint(100000, 999999)}",
            "receipt_date": (date.today() - timedelta(days=self.rng.randint(0, 90))).isoformat(),
            "payer_name": fake.company(),
            "payee_name": "Audit Corp Private Limited",
            "payment_mode": self.rng.choice(["NEFT", "RTGS", "UPI", "Cheque", "Cash"]),
            "utr_number": f"UTR{self.rng.randint(10**10, 10**11 - 1)}",
            "invoice_reference": self._gen_invoice_number(),
            "grand_total": paid,
            "amount_in_words": pkg.amount_in_words,
            "doc_status": "PAYMENT ACKNOWLEDGEMENT",
        }

    def _gen_petty_cash_voucher(self, pkg: ContentPackage) -> None:
        self._gen_expense_claim(pkg)
        pkg.doc_fields["doc_status"] = "PETTY CASH VOUCHER"
        pkg.doc_fields["voucher_number"] = f"PCV/{self.rng.randint(1000, 9999)}"
        pkg.doc_fields["cash_paid_by"] = self._faker(pkg.locale).name()
        pkg.doc_fields["employee_signature_required"] = True

    def _gen_purchase_order(self, pkg: ContentPackage) -> None:
        po_id = self.db.random_po_id()
        po = self.db.get_po(po_id)
        vendor = self.db.get_vendor(po["vendor_id"])
        pkg.vendor_id = po["vendor_id"]
        pkg.po_id = po_id
        pkg.vendor_record = vendor
        pkg.po_record = po
        pkg.line_items = po["line_items"]
        pkg.doc_fields = {
            "po_number": po["po_number"],
            "po_date": po["po_date"],
            "delivery_date": po["delivery_date"],
            "vendor_name": vendor["name"],
            "vendor_address": vendor["address"],
            "vendor_gstin": vendor["gstin"],
            "buyer_name": "Audit Corp Private Limited",
            "buyer_address": "No. 42, MG Road, Bengaluru – 560001",
            "subtotal": po["subtotal"],
            "total_tax": po["total_tax"],
            "grand_total": po["grand_total"],
            "terms": po["terms"],
            "status": po["status"],
            "amendment_version": po["amendment_version"],
            "approved_by": po["approved_by"],
            "doc_status": "PURCHASE ORDER",
        }

    def _gen_blanket_po(self, pkg: ContentPackage) -> None:
        self._gen_purchase_order(pkg)
        start = date.fromisoformat(pkg.doc_fields["po_date"])
        end = start + timedelta(days=self.rng.randint(180, 540))
        release_used = round(pkg.doc_fields["grand_total"] * self.rng.uniform(0.15, 0.65), 2)
        pkg.doc_fields.update(
            {
                "doc_status": "BLANKET PURCHASE ORDER",
                "blanket_period": f"{start.isoformat()} to {end.isoformat()}",
                "release_limit": pkg.doc_fields["grand_total"],
                "cumulative_released": release_used,
                "remaining_value": round(pkg.doc_fields["grand_total"] - release_used, 2),
            }
        )

    def _gen_amended_po(self, pkg: ContentPackage) -> None:
        self._gen_purchase_order(pkg)
        po = pkg.po_record
        pkg.doc_fields["po_number"] = po["po_number"].rstrip("ABCabc") + "-A" + str(self.rng.randint(1, 3))
        pkg.doc_fields["status"] = "AMENDED"
        pkg.doc_fields["amendment_version"] = pkg.doc_fields.get("amendment_version", 0) + 1
        # Change one line item quantity
        if pkg.line_items:
            idx = self.rng.randint(0, len(pkg.line_items) - 1)
            pkg.line_items[idx] = dict(pkg.line_items[idx])
            pkg.line_items[idx]["qty"] = round(pkg.line_items[idx]["qty"] * self.rng.uniform(0.5, 1.5), 2)
        pkg.doc_fields["doc_status"] = "AMENDED PO"

    def _gen_grn(self, pkg: ContentPackage) -> None:
        po_id = self.db.random_po_id()
        po = self.db.get_po(po_id)
        grn = self.db.get_grn_for_po(po_id)
        vendor = self.db.get_vendor(po["vendor_id"])

        if not grn:
            # Build a synthetic GRN
            fake = self._faker(pkg.locale)
            grn = {
                "grn_id": "GRN_SYNTH",
                "grn_number": f"GRN/{self.rng.randint(1000, 9999)}",
                "po_id": po_id,
                "vendor_id": po["vendor_id"],
                "grn_date": date.today().isoformat(),
                "received_items": [
                    {
                        "line_no": line["line_no"],
                        "description": line.get("description", ""),
                        "ordered_qty": line["qty"],
                        "received_qty": round(line["qty"] * 0.9, 2),
                        "unit": line["unit"],
                    }
                    for line in po["line_items"]
                ],
                "inspector": fake.name(),
                "is_partial": True,
            }

        pkg.vendor_id = po["vendor_id"]
        pkg.po_id = po_id
        pkg.grn_id = grn["grn_id"]
        pkg.vendor_record = vendor
        pkg.po_record = po
        pkg.grn_record = grn
        pkg.line_items = grn["received_items"]
        pkg.doc_fields = {
            "grn_number": grn["grn_number"],
            "grn_date": grn["grn_date"],
            "po_reference": po["po_number"],
            "vendor_name": vendor["name"],
            "vendor_gstin": vendor["gstin"],
            "inspector": grn["inspector"],
            "is_partial": grn["is_partial"],
            "doc_status": "GOODS RECEIPT NOTE",
        }

    def _gen_delivery_challan(self, pkg: ContentPackage) -> None:
        self._gen_grn(pkg)
        vehicle = (
            self.rng.choice(["KA", "MH", "DL", "TN", "GJ"])
            + f"{self.rng.randint(1, 99):02d}{self.rng.choice(string.ascii_uppercase)}"
            + f"{self.rng.choice(string.ascii_uppercase)}{self.rng.randint(1000, 9999)}"
        )
        pkg.doc_fields.update(
            {
                "doc_status": "DELIVERY CHALLAN",
                "challan_number": pkg.doc_fields.get("grn_number", "").replace("GRN", "DC"),
                "vehicle_number": vehicle,
                "transporter_name": self._faker(pkg.locale).company(),
                "delivery_terms": self.rng.choice(["FOR Site", "Ex-Works", "Door Delivery", "Freight To Pay"]),
            }
        )

    def _gen_e_way_bill(self, pkg: ContentPackage) -> None:
        self._gen_delivery_challan(pkg)
        pkg.doc_fields.update(
            {
                "doc_status": "E-WAY BILL",
                "eway_bill_number": "".join(self.rng.choices(string.digits, k=12)),
                "valid_until": (date.today() + timedelta(days=self.rng.randint(1, 7))).isoformat(),
                "distance_km": self.rng.randint(20, 1800),
                "supply_type": self.rng.choice(["Outward", "Inward", "Job Work", "SKD/CKD"]),
            }
        )

    def _gen_airway_bill(self, pkg: ContentPackage) -> None:
        self._gen_delivery_challan(pkg)
        pkg.doc_fields.update(
            {
                "doc_status": "AIRWAY BILL" if pkg.doc_type == "airway_bill" else "BILL OF LADING",
                "awb_number": f"{self.rng.randint(100, 999)}-{self.rng.randint(10**7, 10**8 - 1)}",
                "origin": self.rng.choice(["BLR", "DEL", "BOM", "MAA", "HYD", "SIN", "DXB"]),
                "destination": self.rng.choice(["BLR", "DEL", "BOM", "MAA", "HYD", "SIN", "DXB"]),
                "incoterms": self.rng.choice(["EXW", "FOB", "CIF", "DAP", "DDP"]),
                "chargeable_weight": round(self.rng.uniform(1, 5000), 2),
            }
        )

    def _gen_bank_statement(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        n_txns = self.rng.randint(10, 40)
        today = date.today()
        start = today.replace(day=1)
        balance = round(self.rng.uniform(50000, 5000000), 2)
        txns = []
        running = balance
        for _i in range(n_txns):
            txn_date = _random_date_between(start, today)
            is_credit = self.rng.random() < 0.45
            amount = round(self.rng.uniform(100, 500000), 2)
            running = running + amount if is_credit else running - amount
            txns.append(
                {
                    "txn_date": txn_date.isoformat(),
                    "description": fake.sentence(nb_words=4),
                    "ref_number": f"{'UTR' if is_credit else 'CHQ'}{self.rng.randint(100000, 999999)}",
                    "debit": 0 if is_credit else amount,
                    "credit": amount if is_credit else 0,
                    "balance": round(running, 2),
                    "mode": self.rng.choice(["NEFT", "RTGS", "UPI", "IMPS", "CHQ", "ATM"]),
                }
            )
        pkg.line_items = sorted(txns, key=lambda x: x["txn_date"])
        pkg.doc_fields = {
            "account_holder": fake.name(),
            "account_number": "".join(self.rng.choices(string.digits, k=14)),
            "bank_name": self.rng.choice(["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank", "Kotak Bank"]),
            "statement_period": f"{start.isoformat()} to {today.isoformat()}",
            "opening_balance": balance,
            "closing_balance": round(running, 2),
            "total_credits": round(sum(t["credit"] for t in txns), 2),
            "total_debits": round(sum(t["debit"] for t in txns), 2),
            "doc_status": "STATEMENT",
        }

    def _gen_expense_claim(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        n_items = self.rng.randint(3, 12)
        categories = [
            "Travel",
            "Accommodation",
            "Meals",
            "Office Supplies",
            "Communication",
            "Training",
            "Fuel",
            "Miscellaneous",
        ]
        items = []
        for i in range(n_items):
            amt = round(self.rng.uniform(100, 8000), 2)
            items.append(
                {
                    "line_no": i + 1,
                    "date": (date.today() - timedelta(days=self.rng.randint(0, 30))).isoformat(),
                    "category": self.rng.choice(categories),
                    "description": fake.sentence(nb_words=5),
                    "receipt_ref": f"RCP-{self.rng.randint(1000, 9999)}",
                    "amount": amt,
                }
            )
        total = round(sum(i["amount"] for i in items), 2)
        pkg.line_items = items
        pkg.doc_fields = {
            "employee_name": fake.name(),
            "employee_id": f"EMP{self.rng.randint(1000, 9999)}",
            "department": self.rng.choice(["Finance", "Operations", "Sales", "IT", "HR"]),
            "claim_period": (date.today() - timedelta(days=30)).isoformat() + " to " + date.today().isoformat(),
            "total_amount": total,
            "manager_approval": fake.name(),
            "doc_status": "EXPENSE CLAIM",
        }

    def _gen_salary_slip(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        basic = round(self.rng.uniform(15000, 150000), 2)
        hra = round(basic * 0.40, 2)
        da = round(basic * 0.10, 2)
        special = round(self.rng.uniform(1000, 20000), 2)
        gross = round(basic + hra + da + special, 2)
        pf = round(basic * 0.12, 2)
        esi = round(gross * 0.0075, 2) if gross <= 21000 else 0
        tds = round(gross * self.rng.uniform(0, 0.15), 2)
        total_ded = round(pf + esi + tds, 2)
        net = round(gross - total_ded, 2)
        pkg.doc_fields = {
            "employee_name": fake.name(),
            "employee_id": f"EMP{self.rng.randint(1000, 9999)}",
            "designation": self.rng.choice(["Manager", "Analyst", "Executive", "Director", "Associate"]),
            "department": self.rng.choice(["Finance", "Operations", "Sales", "IT", "HR"]),
            "month_year": date.today().strftime("%B %Y"),
            "basic": basic,
            "hra": hra,
            "da": da,
            "special_allowance": special,
            "gross_salary": gross,
            "pf": pf,
            "esi": esi,
            "tds": tds,
            "total_deductions": total_ded,
            "net_salary": net,
            "bank_account": "".join(self.rng.choices(string.digits, k=12)),
            "doc_status": "PAY SLIP",
        }

    def _gen_contract(self, pkg: ContentPackage) -> None:
        _fake = self._faker(pkg.locale)
        vid = self.db.random_vendor_id()
        vendor = self.db.get_vendor(vid)
        start = date.today() - timedelta(days=self.rng.randint(0, 180))
        end = start + timedelta(days=self.rng.randint(90, 730))
        total_value = round(self.rng.uniform(100000, 10000000), 2)
        milestones = [
            {
                "milestone": "Mobilisation",
                "pct": 30,
                "amount": round(total_value * 0.30, 2),
            },
            {
                "milestone": "Delivery",
                "pct": 40,
                "amount": round(total_value * 0.40, 2),
            },
            {
                "milestone": "Acceptance",
                "pct": 30,
                "amount": round(total_value * 0.30, 2),
            },
        ]
        pkg.vendor_id = vid
        pkg.vendor_record = vendor
        pkg.line_items = milestones
        pkg.doc_fields = {
            "contract_number": f"AGR/{start.year}/{self.rng.randint(100, 999)}",
            "contract_date": start.isoformat(),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "service_provider": vendor["name"],
            "service_provider_gstin": vendor["gstin"],
            "client": "Audit Corp Private Limited",
            "total_contract_value": total_value,
            "payment_schedule": "Milestone-based",
            "doc_status": "SERVICE AGREEMENT",
        }

    def _gen_insurance_policy(self, pkg: ContentPackage) -> None:
        fake = self._faker(pkg.locale)
        start = date.today() - timedelta(days=self.rng.randint(0, 60))
        premium = round(self.rng.uniform(1500, 750000), 2)
        insured = round(premium * self.rng.uniform(50, 300), 2)
        pkg.line_items = [
            {
                "line_no": 1,
                "description": "Base Premium",
                "qty": 1,
                "unit": "Policy",
                "total": premium,
            },
            {
                "line_no": 2,
                "description": "GST on Premium",
                "qty": 1,
                "unit": "Tax",
                "total": round(premium * 0.18, 2),
            },
        ]
        pkg.doc_fields = {
            "policy_number": f"POL/{start.year}/{self.rng.randint(100000, 999999)}",
            "policy_date": start.isoformat(),
            "insured_name": fake.company(),
            "insurer_name": self.rng.choice(["National Assurance", "Bharat General", "SecureLife", "TrustShield"]),
            "coverage_period": f"{start.isoformat()} to {(start + timedelta(days=365)).isoformat()}",
            "sum_insured": insured,
            "premium": premium,
            "gst": round(premium * 0.18, 2),
            "grand_total": round(premium * 1.18, 2),
            "doc_status": "INSURANCE POLICY",
        }

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _gen_invoice_number(self) -> str:
        fy_start = date.today().year if date.today().month >= 4 else date.today().year - 1
        patterns = [
            f"INV-{self.rng.randint(10000, 99999)}",
            f"INV/{fy_start % 100:02d}-{(fy_start + 1) % 100:02d}/{self.rng.randint(100, 9999)}",
            f"TAX/{self.rng.randint(10000, 99999)}",
            f"{self.rng.randint(1000, 9999)}/{fy_start}",
        ]
        return self.rng.choice(patterns)

    def _gen_invoice_lines(self, n: int, interstate: bool, units: list[str]) -> list[dict]:
        lines = []
        for i in range(n):
            hsn_code = self.rng.choice(list(HSN_CODES.keys()))
            hsn = HSN_CODES[hsn_code]
            qty = round(self.rng.uniform(1, 100), 2)
            unit_price = round(self.rng.uniform(10, 10000), 2)
            disc_pct = self.rng.choice([0, 0, 2, 5, 10])
            taxable = round(qty * unit_price * (1 - disc_pct / 100), 2)
            gst = hsn["gst_rate"]
            half = round(taxable * gst / 200, 2)
            cgst = 0.0 if interstate else half
            sgst = 0.0 if interstate else half
            igst = round(taxable * gst / 100, 2) if interstate else 0.0
            total = round(taxable + cgst + sgst + igst, 2)
            lines.append(
                {
                    "line_no": i + 1,
                    "description": hsn["desc"],
                    "hsn_code": hsn_code,
                    "qty": qty,
                    "unit": self.rng.choice(units),
                    "unit_price": unit_price,
                    "discount_pct": disc_pct,
                    "taxable_amount": taxable,
                    "gst_rate": gst,
                    "cgst": cgst,
                    "sgst": sgst,
                    "igst": igst,
                    "total": total,
                }
            )
        return lines

    def _gen_vendor_name(self) -> str:
        """Return a vendor name, preferring a random vendor from the DatabaseSimulator.

        Falls back to a Faker-generated company name if the database is unavailable.
        """
        try:
            vid = self.db.random_vendor_id()
            vendor = self.db.get_vendor(vid)
            if vendor:
                return vendor.get("name") or vendor.get("alias") or f"Vendor {vid}"
        except Exception:
            pass
        try:
            return self._faker("en_IN").company()
        except Exception:
            return "Vendor Inc."

    # ── Diversity profile enrichment ─────────────────────────────────────────

    def _apply_diversity_profile(self, pkg: ContentPackage) -> None:
        profile = pkg.diversity_profile or {}
        _tags = set(profile.get("all_tags", []))
        sem = set(profile.get("semantic_tags", []))
        ind = set(profile.get("industry_tags", []))

        if profile.get("requested_doc_type") and profile.get("requested_doc_type") != pkg.doc_type:
            pkg.doc_fields["source_document_variant"] = profile["requested_doc_type"]

        if "date_format_ambiguous" in sem:
            for key in list(pkg.doc_fields.keys()):
                if key.endswith("_date") or key in {
                    "receipt_date",
                    "order_date",
                    "po_date",
                    "grn_date",
                    "policy_date",
                }:
                    parsed = self._parse_iso(pkg.doc_fields.get(key))
                    if parsed:
                        pkg.doc_fields[key + "_display"] = self.rng.choice(
                            [
                                parsed.strftime("%d/%m/%y"),
                                parsed.strftime("%m/%d/%Y"),
                                parsed.strftime("%d-%m-%Y"),
                                parsed.strftime("%d.%m.%Y"),
                            ]
                        )
                        pkg.confidence_grades[key] = "AMBIGUOUS"

        if "regional_calendar_hint" in sem:
            pkg.doc_fields["regional_calendar_note"] = self.rng.choice(
                [
                    "Vikram Samvat date noted by vendor",
                    "Hijri date as per local register",
                    "Tamil month reference included",
                ]
            )

        if "currency_symbol_variation" in sem:
            pkg.doc_fields["currency_display"] = self.rng.choice(["Rs.", "INR", "₹", "Rupees", ""])
        if "mixed_currency" in sem:
            rate = round(self.rng.uniform(74, 88), 2)
            pkg.doc_fields["foreign_currency"] = self.rng.choice(["USD", "EUR", "AED", "SGD"])
            pkg.doc_fields["fx_rate_to_inr"] = rate
            if "grand_total" in pkg.doc_fields:
                pkg.doc_fields["foreign_total"] = round(float(pkg.doc_fields["grand_total"]) / rate, 2)
                pkg.confidence_grades["currency"] = "AMBIGUOUS"
        if "missing_currency_symbol" in sem:
            pkg.doc_fields["currency_display"] = ""

        if "vendor_alias_ambiguity" in sem and pkg.vendor_record:
            pkg.doc_fields["vendor_name"] = pkg.vendor_record.get("alias", pkg.doc_fields.get("vendor_name", ""))
            pkg.confidence_grades["vendor_name"] = "AMBIGUOUS"

        if "gstin_variant" in sem and pkg.doc_fields.get("vendor_gstin"):
            gstin = pkg.doc_fields["vendor_gstin"]
            pkg.doc_fields["vendor_gstin_display"] = self.rng.choice(
                [
                    f"{gstin[:2]} {gstin[2:7]} {gstin[7:11]} {gstin[11:]}",
                    gstin.replace("0", "O", 1),
                    gstin.lower(),
                ]
            )
            pkg.confidence_grades["vendor_gstin"] = "AMBIGUOUS"

        if "pan_tan_masking" in sem and pkg.doc_fields.get("vendor_pan"):
            pan = pkg.doc_fields["vendor_pan"]
            pkg.doc_fields["vendor_pan_display"] = pan[:3] + "XXXX" + pan[-3:]
        if "irn_ocr_confusion" in sem and pkg.doc_fields.get("irn"):
            pkg.doc_fields["irn_display"] = pkg.doc_fields["irn"].replace("0", "O", 1).replace("1", "I", 1)
            pkg.confidence_grades["irn"] = "AMBIGUOUS"

        if "hsn_sac_representation" in sem:
            for line in pkg.line_items:
                if line.get("hsn_code"):
                    line["hsn_display"] = self.rng.choice(
                        [
                            line["hsn_code"],
                            f"HSN-{line['hsn_code']}",
                            f"SAC {line['hsn_code']}" if str(line["hsn_code"]).startswith("99") else line["hsn_code"],
                        ]
                    )

        if "tax_inclusive_ambiguity" in sem:
            pkg.doc_fields["tax_basis"] = self.rng.choice(["Tax inclusive", "Tax extra", "MRP inclusive of GST"])
        if "cascading_discount" in sem:
            pkg.doc_fields["discount_chain"] = self.rng.choice(["Trade 5% + Cash 2%", "Scheme discount before tax", "Coupon after GST"])
        if "split_invoice_partial_billing" in sem:
            pkg.doc_fields["partial_billing_note"] = self.rng.choice(
                [
                    "Milestone 2 of 4",
                    "Partial delivery invoice",
                    "Balance invoice to follow",
                ]
            )
        if "cross_system_id_mapping" in sem:
            pkg.doc_fields["erp_reference"] = f"ERP-{self.rng.randint(100000, 999999)}"
            pkg.doc_fields["legacy_reference"] = f"LEG/{self.rng.randint(1000, 9999)}"
        if "abbreviated_identifier" in sem:
            for key in ("invoice_number", "po_number", "receipt_number"):
                if key in pkg.doc_fields:
                    pkg.doc_fields[key + "_short"] = str(pkg.doc_fields[key]).replace("INV-", "").replace("PO/", "")
        if "stale_db_record" in sem:
            pkg.doc_fields["db_quality_note"] = "Vendor master may contain stale GST/address record"
        if "draft_lifecycle" in sem:
            pkg.doc_fields["doc_status"] = "DRAFT " + str(pkg.doc_fields.get("doc_status", "")).strip()
        if "missing_mandatory_field" in sem:
            removable = [k for k in ("vendor_gstin", "po_reference", "invoice_number", "due_date") if k in pkg.doc_fields]
            if removable:
                key = self.rng.choice(removable)
                pkg.doc_fields[key] = ""
                pkg.confidence_grades[key] = "ABSENT"
                pkg.error_flags.append(f"diversity_missing_{key}")
        if "backdated_document" in sem and "invoice_date" in pkg.doc_fields and pkg.po_record:
            po_date = date.fromisoformat(pkg.po_record["po_date"])
            pkg.doc_fields["invoice_date"] = (po_date - timedelta(days=self.rng.randint(1, 45))).isoformat()

        if "code_mixed_descriptions" in sem:
            words = ["सेवा", "ಮಾಲು", "பொருள்", "రవాణా", "भुगतान", "ಸೇವಾ", "માલ", "ਸੇਵਾ"]
            for line in pkg.line_items[: max(1, len(pkg.line_items) // 2)]:
                line["description"] = f"{line.get('description', 'Item')} / {self.rng.choice(words)}"

        if "round_off_variation" in sem:
            if "grand_total" in pkg.doc_fields:
                total = float(pkg.doc_fields["grand_total"])
                variation = self.rng.choice(
                    [
                        round(total),
                        round(total / 10) * 10,
                        round(total, 1),
                        total + self.rng.uniform(-5, 5),
                    ]
                )
                pkg.doc_fields["grand_total_display"] = variation
                pkg.confidence_grades["grand_total"] = "AMBIGUOUS"

        if "unit_measure_ambiguity" in sem:
            unit_variations = {
                "Nos": ["Nos", "Pcs", "Units", "No.", "No.s", "nos"],
                "Kg": ["Kg", "KG", "Kgs", "kgs", "Kilogram"],
                "Ltr": ["Ltr", "L", "Ltrs", "Litre", "Liter"],
                "Mtr": ["Mtr", "M", "Mtrs", "Meter", "Metre"],
                "Box": ["Box", "Bx", "Boxes", "BOX"],
                "Set": ["Set", "Sets", "ST"],
            }
            for line in pkg.line_items:
                original_unit = line.get("unit", "Nos")
                if original_unit in unit_variations:
                    line["unit"] = self.rng.choice(unit_variations[original_unit])

        if "dense_multiline_cells" in _tags:
            for line in pkg.line_items:
                desc = line.get("description", "Item")
                line["description"] = (
                    desc
                    + "\n"
                    + self.rng.choice(
                        [
                            "Spec: Grade A",
                            "Make: Standard",
                            "As per PO terms",
                            "Subject to inspection",
                        ]
                    )
                )

        self._apply_industry_fields(pkg, ind)

    def _apply_industry_fields(self, pkg: ContentPackage, tags: set) -> None:
        if "running_account_bill" in tags:
            pkg.doc_fields["ra_bill_number"] = f"RA-{self.rng.randint(1, 12)}"
            pkg.doc_fields["work_completed_pct"] = self.rng.randint(10, 95)
            pkg.doc_fields["retention_pct"] = self.rng.choice([5, 10])
        if "work_order_labour_contract" in tags:
            pkg.doc_fields["work_order_ref"] = f"WO/{self.rng.randint(1000, 9999)}"
            pkg.doc_fields["labour_days"] = self.rng.randint(10, 800)
        if "hospital_bill" in tags:
            pkg.doc_fields["patient_id"] = f"PAT{self.rng.randint(10000, 99999)}"
            pkg.doc_fields["opd_ipd"] = self.rng.choice(["OPD", "IPD"])
            pkg.doc_fields["insurance_tpa"] = self.rng.choice(["MediAssist", "FHPL", "Paramount", "Self Pay"])
        if "pharma_batch_invoice" in tags:
            for line in pkg.line_items:
                line["batch_no"] = f"B{self.rng.randint(1000, 9999)}"
                line["expiry"] = (date.today() + timedelta(days=self.rng.randint(90, 900))).strftime("%m/%y")
        if "mandi_apmc_bill" in tags:
            pkg.doc_fields["apmc_yard"] = self.rng.choice(["Mysuru APMC", "Azadpur Mandi", "Vashi APMC"])
            pkg.doc_fields["lot_number"] = f"LOT-{self.rng.randint(100, 999)}"
            pkg.doc_fields["weighment_slip"] = f"WS/{self.rng.randint(10000, 99999)}"
        if "agri_input_invoice" in tags:
            pkg.doc_fields["license_number"] = f"AGRI-LIC-{self.rng.randint(10000, 99999)}"
            pkg.doc_fields["season"] = self.rng.choice(["Kharif", "Rabi", "Zaid"])
        if "gem_government_po" in tags:
            pkg.doc_fields["gem_contract_no"] = f"GEMC-{self.rng.randint(10**9, 10**10 - 1)}"
            pkg.doc_fields["ministry_department"] = self.rng.choice(["PWD", "Education", "Health", "Rural Development"])
        if "pwd_works_contract" in tags:
            pkg.doc_fields["measurement_book_no"] = f"MB-{self.rng.randint(100, 999)}"
            pkg.doc_fields["security_deposit_pct"] = self.rng.choice([2, 5, 10])
        if "subsidy_voucher" in tags:
            pkg.doc_fields["scheme_name"] = self.rng.choice(["PM-KISAN", "State Subsidy", "Grant-in-Aid"])
            pkg.doc_fields["beneficiary_id"] = f"BEN{self.rng.randint(100000, 999999)}"
        if "fee_receipt_tuition_invoice" in tags:
            pkg.doc_fields["student_id"] = f"STU{self.rng.randint(10000, 99999)}"
            pkg.doc_fields["semester"] = self.rng.choice(["I", "II", "III", "IV", "V", "VI"])
        if "sku_barcode_coupon" in tags:
            pkg.doc_fields["coupon_code"] = self.rng.choice(["SAVE10", "FESTIVE", "LOYALTY5"])
            for line in pkg.line_items:
                line["sku"] = f"SKU{self.rng.randint(100000, 999999)}"
        if "freight_terms_tracking" in tags:
            pkg.doc_fields["tracking_number"] = f"TRK{self.rng.randint(10**9, 10**10 - 1)}"
            pkg.doc_fields["freight_terms"] = self.rng.choice(["To Pay", "Paid", "COD", "FOB"])

        # Additional industry-specific fields from Extended Diversity Taxonomy PART 7

        # Hospitality
        if "room_night_service_charge" in tags:
            pkg.doc_fields["room_number"] = f"{self.rng.randint(101, 999)}"
            pkg.doc_fields["check_in_date"] = (date.today() - timedelta(days=self.rng.randint(1, 5))).isoformat()
            pkg.doc_fields["check_out_date"] = date.today().isoformat()
            pkg.doc_fields["nights_stayed"] = self.rng.randint(1, 5)
            pkg.doc_fields["service_charge_pct"] = self.rng.choice([5, 10, 12.5])
            pkg.doc_fields["room_type"] = self.rng.choice(["Standard", "Deluxe", "Suite", "Executive"])

        # Manufacturing
        if "bill_of_materials_batch_numbers" in tags:
            pkg.doc_fields["bom_reference"] = f"BOM-{self.rng.randint(1000, 9999)}"
            pkg.doc_fields["production_order"] = f"PROD-{self.rng.randint(10000, 99999)}"
            for line in pkg.line_items:
                line["batch_number"] = f"B{self.rng.randint(100000, 999999)}"
                line["quality_cert"] = self.rng.choice(["QC-PASS", "QC-PENDING", ""])

        # IT Services
        if "license_subscription_milestones" in tags:
            pkg.doc_fields["license_key"] = f"LIC-{self.rng.randint(10**9, 10**10 - 1)}"
            pkg.doc_fields["subscription_period"] = self.rng.choice(["Monthly", "Quarterly", "Annual"])
            pkg.doc_fields["milestone"] = self.rng.choice(["30% Advance", "40% UAT Completion", "30% Go-Live", "100% Support"])
            pkg.doc_fields["support_tier"] = self.rng.choice(["Basic", "Premium", "Enterprise"])

        # Enhanced Construction fields
        if "running_account_bill" in tags:
            pkg.doc_fields["variation_order_ref"] = f"VO-{self.rng.randint(1, 50)}" if self.rng.random() < 0.3 else ""
            pkg.doc_fields["cumulative_billed"] = round(
                pkg.doc_fields.get("grand_total", 100000) * (pkg.doc_fields.get("work_completed_pct", 50) / 100) * self.rng.uniform(1.5, 3.0),
                2,
            )

        if "work_order_labour_contract" in tags:
            pkg.doc_fields["epf_applicable"] = self.rng.choice([True, False])
            pkg.doc_fields["esi_applicable"] = self.rng.choice([True, False])
            if pkg.doc_fields.get("epf_applicable"):
                pkg.doc_fields["epf_amount"] = round(pkg.doc_fields.get("grand_total", 10000) * 0.12, 2)
            pkg.doc_fields["subcontractor_name"] = self._gen_vendor_name() if self.rng.random() < 0.4 else ""

        # Enhanced Healthcare fields
        if "hospital_bill" in tags:
            pkg.doc_fields["room_charges_per_day"] = self.rng.choice([1500, 2500, 5000, 8000, 12000])
            pkg.doc_fields["admission_date"] = (date.today() - timedelta(days=self.rng.randint(1, 10))).isoformat()
            pkg.doc_fields["discharge_date"] = date.today().isoformat()
            pkg.doc_fields["procedure_code"] = f"ICD-{self.rng.randint(100, 999)}.{self.rng.randint(0, 9)}"
            pkg.doc_fields["copay_amount"] = round(
                pkg.doc_fields.get("grand_total", 10000) * self.rng.choice([0.1, 0.2, 0.25]),
                2,
            )

        if "pharma_batch_invoice" in tags:
            pkg.doc_fields["drug_license_no"] = f"DL-{self.rng.randint(10000, 99999)}"
            for line in pkg.line_items:
                line["schedule_code"] = self.rng.choice(["", "H", "H1", "X"])
                line["mrp"] = line.get("unit_price", 100) * self.rng.uniform(1.2, 2.0)
                line["ptr"] = line.get("unit_price", 100) * self.rng.uniform(0.7, 0.9)

        # Enhanced Agriculture fields
        if "mandi_apmc_bill" in tags:
            pkg.doc_fields["commission_rate"] = self.rng.choice([1.5, 2.0, 2.5])
            pkg.doc_fields["market_fee_pct"] = self.rng.choice([0.5, 1.0, 1.5])
            pkg.doc_fields["cess_amount"] = round(pkg.doc_fields.get("grand_total", 10000) * 0.01, 2)
            pkg.doc_fields["seller_type"] = self.rng.choice(["Farmer", "Trader", "Commission Agent"])

        if "agri_input_invoice" in tags:
            pkg.doc_fields["gst_exempt"] = True
            pkg.doc_fields["subsidy_amount"] = (
                round(pkg.doc_fields.get("grand_total", 10000) * self.rng.uniform(0.1, 0.5), 2) if self.rng.random() < 0.4 else 0
            )

        # Enhanced Government fields
        if "gem_government_po" in tags:
            pkg.doc_fields["budget_head_code"] = f"{self.rng.randint(2000, 4000)}-00-{self.rng.randint(100, 999)}"
            pkg.doc_fields["paying_authority"] = self.rng.choice(["DDO", "Treasury", "DTO", "PAO"])
            pkg.doc_fields["consignee_name"] = self._gen_vendor_name()

        if "pwd_works_contract" in tags:
            pkg.doc_fields["sor_year"] = f"SOR {self.rng.choice([2021, 2022, 2023, 2024])}-{self.rng.choice([22, 23, 24, 25])}"
            pkg.doc_fields["earnest_money_deposit"] = round(pkg.doc_fields.get("grand_total", 100000) * 0.02, 2)

        if "subsidy_voucher" in tags:
            pkg.doc_fields["aadhaar_masked"] = f"XXXX-XXXX-{self.rng.randint(1000, 9999)}"
            pkg.doc_fields["scheme_component"] = self.rng.choice(["Infrastructure", "Cash Transfer", "Material", "Service"])

        # Enhanced Education fields
        if "fee_receipt_tuition_invoice" in tags:
            pkg.doc_fields["academic_year"] = f"AY {self.rng.randint(2023, 2025)}-{self.rng.randint(24, 26)}"
            pkg.doc_fields["fee_type"] = self.rng.choice(["Tuition Fee", "Hostel Fee", "Transport Fee", "Exam Fee", "Library Fee"])
            pkg.doc_fields["installment_number"] = f"{self.rng.randint(1, 3)} of {self.rng.randint(3, 4)}" if self.rng.random() < 0.5 else ""

    @staticmethod
    def _parse_iso(value: Any) -> date | None:
        if not value:
            return None
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            return None

    # ── Error injection ───────────────────────────────────────────────────────

    def _apply_error_injection(self, pkg: ContentPackage) -> None:
        inj = self.err_cfg
        reasons = []

        if self.rng.random() < inj.get("typo_prob", 0.08):
            if "invoice_number" in pkg.doc_fields:
                orig = pkg.doc_fields["invoice_number"]
                pkg.doc_fields["invoice_number"] = inject_typo(orig, self.rng)
                pkg.error_flags.append("typo_in_invoice_number")

        if self.rng.random() < inj.get("amount_mismatch_prob", 0.10):
            if "grand_total" in pkg.doc_fields:
                correct = pkg.doc_fields["grand_total"]
                pkg.doc_fields["grand_total"] = inject_amount_mismatch(correct, self.rng)
                reasons.append("FAIL:AMOUNT_MISMATCH")
                pkg.error_flags.append("amount_mismatch")

        if self.rng.random() < inj.get("missing_field_prob", 0.12):
            removable = [k for k in ("po_reference", "supply_date", "vendor_gstin", "irn") if k in pkg.doc_fields]
            if removable:
                key = self.rng.choice(removable)
                pkg.doc_fields[key] = ""
                reasons.append("FAIL:MISSING_FIELD")
                pkg.error_flags.append(f"missing_{key}")
                pkg.confidence_grades[key] = "ABSENT"

        if self.rng.random() < inj.get("date_inconsistency_prob", 0.06):
            if "invoice_date" in pkg.doc_fields and "po_reference" in pkg.doc_fields and pkg.po_record:
                # Make invoice date before PO date (impossible in normal flow)
                po_date = date.fromisoformat(pkg.po_record["po_date"])
                bad_date = po_date - timedelta(days=self.rng.randint(1, 30))
                pkg.doc_fields["invoice_date"] = bad_date.isoformat()
                reasons.append("FAIL:DATE_LOGIC")
                pkg.error_flags.append("invoice_before_po")

        if self.rng.random() < inj.get("conflicting_values_prob", 0.05):
            if "grand_total" in pkg.doc_fields and "amount_in_words" in pkg.doc_fields:
                pkg.doc_fields["amount_in_words"] = amount_in_words(pkg.doc_fields["grand_total"] * 0.9)
                reasons.append("FAIL:CONFLICTING_FIELDS")
                pkg.error_flags.append("figure_words_mismatch")

        if self.rng.random() < inj.get("gstin_format_error_prob", 0.06):
            if "vendor_gstin" in pkg.doc_fields and pkg.doc_fields.get("vendor_gstin"):
                gstin = str(pkg.doc_fields["vendor_gstin"])
                pkg.doc_fields["vendor_gstin"] = gstin[:5] + "X" + gstin[6:]
                reasons.append("FAIL:GSTIN_FORMAT")
                pkg.error_flags.append("gstin_format_error")
                pkg.confidence_grades["vendor_gstin"] = "CORRUPT"

        if self.rng.random() < inj.get("duplicate_line_prob", 0.04):
            if pkg.line_items and len(pkg.line_items) > 1:
                dup_idx = self.rng.randint(0, len(pkg.line_items) - 1)
                pkg.line_items.append(dict(pkg.line_items[dup_idx]))
                pkg.line_items[-1]["line_no"] = len(pkg.line_items)
                reasons.append("FAIL:DUPLICATE_LINE")
                pkg.error_flags.append("duplicate_line_item")

        if self.rng.random() < inj.get("wrong_tax_rate_prob", 0.08):
            if pkg.line_items:
                idx = self.rng.randint(0, len(pkg.line_items) - 1)
                if "gst_rate" in pkg.line_items[idx]:
                    wrong_rate = self.rng.choice([5, 12, 18, 28])
                    pkg.line_items[idx] = dict(pkg.line_items[idx])
                    pkg.line_items[idx]["gst_rate"] = wrong_rate
                    reasons.append("FAIL:TAX_CALCULATION")
                    pkg.error_flags.append("wrong_tax_rate")

        # Date field proliferation - add multiple date fields with potential confusion
        if "date_field_proliferation" in pkg.diversity_profile.get("semantic_tags", []):
            invoice_date = pkg.doc_fields.get("invoice_date")
            if invoice_date:
                inv_date = date.fromisoformat(invoice_date)
                # Add supply date, receipt date, dispatch date, etc.
                pkg.doc_fields["supply_date"] = (inv_date - timedelta(days=self.rng.randint(1, 5))).isoformat()
                pkg.doc_fields["dispatch_date"] = (inv_date - timedelta(days=self.rng.randint(0, 3))).isoformat()
                pkg.doc_fields["receipt_date"] = (inv_date + timedelta(days=self.rng.randint(1, 7))).isoformat()
                pkg.doc_fields["eway_validity"] = (inv_date + timedelta(days=self.rng.randint(1, 3))).isoformat()
                pkg.error_flags.append("date_field_proliferation")

        # Typographic errors in vendor name/address (OCR-like typos)
        if "typographic_errors" in pkg.diversity_profile.get("semantic_tags", []):
            typo_fields = ["vendor_name", "vendor_address", "buyer_name", "ship_to"]
            for field_name in typo_fields:
                if field_name in pkg.doc_fields and self.rng.random() < 0.6:
                    orig = str(pkg.doc_fields[field_name])
                    if len(orig) > 5:
                        # Inject common OCR-like typos
                        typo_type = self.rng.choice(["double_char", "swap_chars", "wrong_char", "missing_char"])
                        pos = self.rng.randint(2, len(orig) - 2)
                        if typo_type == "double_char":
                            typo = orig[:pos] + orig[pos] + orig[pos:]
                        elif typo_type == "swap_chars" and pos < len(orig) - 1:
                            typo = orig[:pos] + orig[pos + 1] + orig[pos] + orig[pos + 2 :]
                        elif typo_type == "wrong_char":
                            confusions = {"O": "0", "0": "O", "l": "1", "1": "l", "S": "5", "5": "S"}
                            char = orig[pos]
                            replacement = confusions.get(char, self.rng.choice("abcdefghijklmnopqrstuvwxyz"))
                            typo = orig[:pos] + replacement + orig[pos + 1 :]
                        else:  # missing_char
                            typo = orig[:pos] + orig[pos + 1 :]
                        pkg.doc_fields[field_name] = typo
                        pkg.confidence_grades[field_name] = "AMBIGUOUS"
            pkg.error_flags.append("typographic_errors")

        # Header vs footer total conflict injection
        if "conflicting_field_values" in pkg.diversity_profile.get("semantic_tags", []):
            grand_total = pkg.doc_fields.get("grand_total")
            if grand_total is not None:
                # Add a header_total that conflicts with footer grand_total
                conflict_amount = float(grand_total) * self.rng.uniform(0.85, 0.98)
                pkg.doc_fields["header_total"] = round(conflict_amount, 2)
                pkg.doc_fields["summary_total"] = round(conflict_amount, 2)
                reasons.append("FAIL:HEADER_FOOTER_CONFLICT")
                pkg.error_flags.append("header_footer_conflict")

        if reasons:
            pkg.validation_status = "FAIL"
            pkg.validation_reasons = reasons
        else:
            pkg.validation_status = "PASS"
            pkg.validation_reasons = []
