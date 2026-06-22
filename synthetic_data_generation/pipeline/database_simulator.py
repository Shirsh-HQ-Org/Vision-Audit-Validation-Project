"""
database_simulator.py
─────────────────────
Simulates an in-memory ERP database: vendors, purchase orders, GRNs,
invoice registry, and item masters.  All records are keyed consistently
so that cross-document linking and three-way matching are coherent.
"""

from __future__ import annotations

import json
import random
import string
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from faker import Faker

# ── Indian locale helpers ──────────────────────────────────────────────────────

INDIAN_STATES = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "27": "Maharashtra",
    "28": "Andhra Pradesh",
    "29": "Karnataka",
    "30": "Goa",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "36": "Telangana",
}

HSN_CODES: dict[str, dict[str, Any]] = {
    "0901": {"desc": "Coffee", "gst_rate": 5},
    "1001": {"desc": "Wheat", "gst_rate": 0},
    "2106": {"desc": "Food preparations", "gst_rate": 18},
    "3004": {"desc": "Pharmaceutical goods", "gst_rate": 12},
    "3923": {"desc": "Plastic packaging", "gst_rate": 18},
    "4901": {"desc": "Printed books", "gst_rate": 0},
    "6109": {"desc": "T-shirts", "gst_rate": 12},
    "7308": {"desc": "Steel structures", "gst_rate": 18},
    "8471": {"desc": "Computers", "gst_rate": 18},
    "8517": {"desc": "Mobile phones", "gst_rate": 12},
    "8703": {"desc": "Motor vehicles", "gst_rate": 28},
    "9403": {"desc": "Furniture", "gst_rate": 18},
    "9983": {"desc": "Professional services (SAC)", "gst_rate": 18},
    "9954": {"desc": "Construction services (SAC)", "gst_rate": 12},
    "9971": {"desc": "Financial services (SAC)", "gst_rate": 18},
}

INDUSTRIES = [
    "retail",
    "manufacturing",
    "construction",
    "healthcare",
    "logistics",
    "it_services",
    "agriculture",
    "government",
    "education",
    "hospitality",
]

PAYMENT_TERMS = ["Net 30", "Net 45", "Net 60", "Net 15", "Due on receipt", "Net 90"]
PAYMENT_MODES = ["NEFT", "RTGS", "IMPS", "UPI", "Cheque", "DD", "Cash"]


# ── Generators ────────────────────────────────────────────────────────────────


def _random_pan() -> str:
    letters = string.ascii_uppercase
    return "".join(random.choices(letters, k=5)) + "".join(random.choices(string.digits, k=4)) + random.choice(letters)


def _gstin_from_pan(state_code: str, pan: str, entity_num: int = 1) -> str:
    z = "Z"
    check = random.choice(string.digits + string.ascii_uppercase)
    return f"{state_code}{pan}{entity_num}{z}{check}"


def _random_date_between(start: date, end: date) -> date:
    delta = (end - start).days
    if delta <= 0:
        return start
    return start + timedelta(days=random.randint(0, delta))


# ── Data classes ──────────────────────────────────────────────────────────────


@dataclass
class VendorRecord:
    vendor_id: str
    name: str
    alias: str  # alternate name (transliteration variant)
    address: str
    city: str
    state_code: str
    state_name: str
    pan: str
    gstin: str
    industry: str
    payment_terms: str
    bank_account: str
    bank_ifsc: str
    contact_email: str
    is_msme: bool
    is_registered_gst: bool


@dataclass
class LineItem:
    line_no: int
    description: str
    hsn_code: str
    qty: float
    unit: str
    unit_price: float
    discount_pct: float
    taxable_amount: float
    gst_rate: float
    cgst: float
    sgst: float
    igst: float
    total: float


@dataclass
class PORecord:
    po_id: str
    po_number: str
    vendor_id: str
    po_date: str
    delivery_date: str
    line_items: list[dict]
    subtotal: float
    total_tax: float
    grand_total: float
    terms: str
    status: str  # OPEN | CLOSED | AMENDED | CANCELLED
    amendment_version: int
    approved_by: str


@dataclass
class GRNRecord:
    grn_id: str
    grn_number: str
    po_id: str
    vendor_id: str
    grn_date: str
    received_items: list[dict]  # {line_no, ordered_qty, received_qty}
    inspector: str
    is_partial: bool


@dataclass
class InvoiceRegistryEntry:
    invoice_id: str
    invoice_number: str
    vendor_id: str
    po_id: str | None
    grn_id: str | None
    invoice_date: str
    supply_date: str
    due_date: str
    line_items: list[dict]
    subtotal: float
    total_tax: float
    tds_amount: float
    advance_paid: float
    grand_total: float
    net_payable: float
    status: str  # VALID | CANCELLED | DUPLICATE | DRAFT
    irn: str | None  # e-Invoice IRN (64-char hash)
    validation_status: str  # PASS | FAIL
    validation_reasons: list[str]


# ── Database class ─────────────────────────────────────────────────────────────


class DatabaseSimulator:
    """Simulates an in-memory ERP with vendors, POs, GRNs, and invoices."""

    def __init__(self, cfg: dict[str, Any], seed: int = 42):
        self.cfg = cfg
        self.rng = random.Random(seed)
        self.fake = Faker("en_IN")
        Faker.seed(seed)

        self.vendors: dict[str, VendorRecord] = {}
        self.pos: dict[str, PORecord] = {}
        self.grns: dict[str, GRNRecord] = {}
        self.invoices: dict[str, InvoiceRegistryEntry] = {}

        self._build_vendor_master()
        self._build_po_master()
        self._build_grn_master()

    # ── Build methods ─────────────────────────────────────────────────────────

    def _build_vendor_master(self) -> None:
        n = self.cfg.get("num_vendors", 5000)
        state_codes = list(INDIAN_STATES.keys())
        industries = INDUSTRIES

        for i in range(n):
            vid = f"V{i + 1:05d}"
            state_code = self.rng.choice(state_codes)
            pan = _random_pan()
            gstin = _gstin_from_pan(state_code, pan)
            company = self.fake.company()
            # alias: abbreviate or add suffix
            alias_suffix = self.rng.choice(["Pvt Ltd", "Ltd", "& Co", "Trading", "Enterprises", ""])
            alias = company.split()[0] + " " + alias_suffix if alias_suffix else company

            self.vendors[vid] = VendorRecord(
                vendor_id=vid,
                name=company,
                alias=alias.strip(),
                address=self.fake.address().replace("\n", ", "),
                city=self.fake.city(),
                state_code=state_code,
                state_name=INDIAN_STATES[state_code],
                pan=pan,
                gstin=gstin,
                industry=self.rng.choice(industries),
                payment_terms=self.rng.choice(PAYMENT_TERMS),
                bank_account="".join(self.rng.choices(string.digits, k=12)),
                bank_ifsc=self.rng.choice(["HDFC", "ICIC", "SBIN", "UTIB", "KKBK"]) + "0" + "".join(self.rng.choices(string.digits, k=6)),
                contact_email=self.fake.company_email(),
                is_msme=self.rng.random() < 0.35,
                is_registered_gst=self.rng.random() < 0.80,
            )

    def _make_line_items(self, n_lines: int, interstate: bool) -> list[dict]:
        items = []
        for i in range(n_lines):
            hsn_code = self.rng.choice(list(HSN_CODES.keys()))
            hsn = HSN_CODES[hsn_code]
            qty = round(self.rng.uniform(1, 50), 2)
            unit_price = round(self.rng.uniform(50, 5000), 2)
            disc_pct = self.rng.choice([0, 0, 0, 2, 5, 10])
            taxable = round(qty * unit_price * (1 - disc_pct / 100), 2)
            gst = hsn["gst_rate"]
            half = round(taxable * gst / 200, 2)
            cgst = 0.0 if interstate else half
            sgst = 0.0 if interstate else half
            igst = round(taxable * gst / 100, 2) if interstate else 0.0
            total = round(taxable + cgst + sgst + igst, 2)

            items.append(
                {
                    "line_no": i + 1,
                    "description": hsn["desc"],
                    "hsn_code": hsn_code,
                    "qty": qty,
                    "unit": self.rng.choice(["Nos", "Kg", "Ltr", "Mtr", "Box", "Set"]),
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
        return items

    def _build_po_master(self) -> None:
        n = self.cfg.get("num_pos", 20000)
        vendor_ids = list(self.vendors.keys())
        today = date.today()

        for i in range(n):
            po_id = f"PO{i + 1:06d}"
            vid = self.rng.choice(vendor_ids)
            vendor = self.vendors[vid]
            po_date = _random_date_between(today - timedelta(days=730), today - timedelta(days=30))
            del_date = po_date + timedelta(days=self.rng.randint(7, 90))
            interstate = self.rng.random() < 0.30
            lines = self._make_line_items(self.rng.randint(1, 8), interstate)
            subtotal = round(sum(line["taxable_amount"] for line in lines), 2)
            total_tax = round(sum(line["cgst"] + line["sgst"] + line["igst"] for line in lines), 2)
            grand = round(subtotal + total_tax, 2)
            amendment = self.rng.randint(0, 2)
            po_num = f"PO/{po_date.year % 100:02d}-{(po_date.year + 1) % 100:02d}/{i + 1:04d}"
            if amendment:
                po_num += f"-A{amendment}"

            self.pos[po_id] = PORecord(
                po_id=po_id,
                po_number=po_num,
                vendor_id=vid,
                po_date=po_date.isoformat(),
                delivery_date=del_date.isoformat(),
                line_items=lines,
                subtotal=subtotal,
                total_tax=total_tax,
                grand_total=grand,
                terms=vendor.payment_terms,
                status=self.rng.choice(["OPEN", "OPEN", "OPEN", "CLOSED", "AMENDED", "CANCELLED"]),
                amendment_version=amendment,
                approved_by=self.fake.name(),
            )

    def _build_grn_master(self) -> None:
        n = self.cfg.get("num_grns", 18000)
        po_ids = list(self.pos.keys())
        today = date.today()

        for i in range(n):
            grn_id = f"GRN{i + 1:06d}"
            po_id = self.rng.choice(po_ids)
            po = self.pos[po_id]
            po_date = date.fromisoformat(po.po_date)
            grn_date = _random_date_between(po_date + timedelta(days=1), today)
            is_partial = self.rng.random() < 0.25

            received = []
            for line in po.line_items:
                recv_qty = line["qty"] * self.rng.uniform(0.7, 1.0) if is_partial else line["qty"]
                received.append(
                    {
                        "line_no": line["line_no"],
                        "description": line.get("description", ""),
                        "ordered_qty": line["qty"],
                        "received_qty": round(recv_qty, 2),
                        "unit": line["unit"],
                    }
                )

            self.grns[grn_id] = GRNRecord(
                grn_id=grn_id,
                grn_number=f"GRN/{grn_date.year % 100:02d}-{(grn_date.year + 1) % 100:02d}/{i + 1:04d}",
                po_id=po_id,
                vendor_id=po.vendor_id,
                grn_date=grn_date.isoformat(),
                received_items=received,
                inspector=self.fake.name(),
                is_partial=is_partial,
            )

    # ── Query interface ───────────────────────────────────────────────────────

    def get_vendor(self, vendor_id: str) -> dict | None:
        v = self.vendors.get(vendor_id)
        if v is None:
            return None
        return asdict(v)

    def get_po(self, po_id: str) -> dict | None:
        p = self.pos.get(po_id)
        return asdict(p) if p else None

    def get_grn_for_po(self, po_id: str) -> dict | None:
        for grn in self.grns.values():
            if grn.po_id == po_id:
                return asdict(grn)
        return None

    def lookup_vendor_by_gstin(self, gstin: str) -> dict | None:
        for v in self.vendors.values():
            if v.gstin == gstin:
                return asdict(v)
        return None

    def random_vendor_id(self) -> str:
        return self.rng.choice(list(self.vendors.keys()))

    def random_po_id(self) -> str:
        return self.rng.choice(list(self.pos.keys()))

    def save_snapshot(self, out_dir: str) -> None:
        p = Path(out_dir)
        p.mkdir(parents=True, exist_ok=True)

        def _save(name: str, data: dict) -> None:
            records = [asdict(v) if hasattr(v, "__dataclass_fields__") else v for v in data.values()]
            (p / f"{name}.jsonl").write_text("\n".join(json.dumps(r, default=str) for r in records))

        _save("vendors", self.vendors)
        _save("purchase_orders", self.pos)
        _save("goods_receipt_notes", self.grns)
