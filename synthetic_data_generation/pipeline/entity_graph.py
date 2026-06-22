"""
Entity Graph Module - Manages relationships between business entities.

Provides:
- Vendor master data with parent/subsidiary relationships
- Product catalogs with HSN code hierarchy
- Customer credit limits and payment history
- Entity relationship graphs for document generation

Tools: NetworkX for graph operations, Faker for entity generation
"""

import hashlib
import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


class EntityType(Enum):
    """Types of business entities."""

    VENDOR = "vendor"
    CUSTOMER = "customer"
    PRODUCT = "product"
    HSN_CODE = "hsn_code"
    COMPANY = "company"
    BANK_ACCOUNT = "bank_account"


class RelationType(Enum):
    """Types of relationships between entities."""

    PARENT_SUBSIDIARY = "parent_subsidiary"
    VENDOR_CUSTOMER = "vendor_customer"
    PRODUCT_HSN = "product_hsn"
    SUPPLIES_TO = "supplies_to"
    CREDIT_RELATIONSHIP = "credit_relationship"
    BANK_RELATIONSHIP = "bank_relationship"
    HSN_PARENT_CHILD = "hsn_parent_child"


@dataclass
class VendorEntity:
    """Vendor master data structure."""

    vendor_id: str
    legal_name: str
    trade_name: str
    gstin: str
    pan: str
    registration_date: datetime
    vendor_type: str  # manufacturer, distributor, wholesaler, retailer
    parent_vendor_id: Optional[str] = None
    subsidiary_ids: List[str] = field(default_factory=list)
    addresses: List[Dict[str, str]] = field(default_factory=list)
    bank_accounts: List[Dict[str, str]] = field(default_factory=list)
    credit_rating: str = "A"  # AAA, AA, A, BBB, BB, B, C, D
    annual_turnover: float = 0.0
    gst_return_filing_status: str = "regular"  # regular, delayed, defaulter
    msme_registered: bool = False
    msme_number: Optional[str] = None
    active: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CustomerEntity:
    """Customer master data structure."""

    customer_id: str
    name: str
    gstin: Optional[str]
    pan: str
    customer_type: str  # b2b, b2c, government, export
    credit_limit: float
    current_outstanding: float
    payment_terms_days: int
    average_payment_delay_days: float
    total_orders: int
    total_value: float
    last_order_date: Optional[datetime]
    payment_history: List[Dict[str, Any]] = field(default_factory=list)
    risk_category: str = "low"  # low, medium, high
    preferred_payment_mode: str = "bank_transfer"
    addresses: List[Dict[str, str]] = field(default_factory=list)
    active: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProductEntity:
    """Product catalog entry."""

    product_id: str
    name: str
    description: str
    hsn_code: str
    unit_of_measure: str
    base_price: float
    gst_rate: float
    cess_rate: float = 0.0
    category: str = ""
    subcategory: str = ""
    brand: Optional[str] = None
    manufacturer_id: Optional[str] = None
    variants: List[Dict[str, Any]] = field(default_factory=list)
    batch_tracked: bool = False
    serial_tracked: bool = False
    expiry_tracked: bool = False
    shelf_life_days: Optional[int] = None
    reorder_level: int = 0
    active: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HSNNode:
    """HSN code hierarchy node."""

    code: str
    description: str
    gst_rate: float
    cess_rate: float = 0.0
    parent_code: Optional[str] = None
    child_codes: List[str] = field(default_factory=list)
    level: int = 0  # 2, 4, 6, or 8 digit level
    chapter: int = 0
    active: bool = True


@dataclass
class EntityGraphConfig:
    """Configuration for entity graph generation."""

    num_vendors: int = 50
    num_customers: int = 100
    num_products: int = 200
    vendor_hierarchy_depth: int = 3
    max_subsidiaries_per_vendor: int = 5
    customer_credit_limit_range: Tuple[float, float] = (50000.0, 5000000.0)
    payment_delay_probability: float = 0.3
    msme_probability: float = 0.4
    b2b_customer_probability: float = 0.7
    inactive_entity_probability: float = 0.05
    seed: Optional[int] = None


class EntityGraph:
    """
    Manages business entity relationships for realistic document generation.

    Features:
    - Vendor master with parent/subsidiary hierarchy
    - Customer credit and payment history
    - Product catalog with HSN hierarchy
    - Relationship graph for document linking
    """

    def __init__(self, config: Optional[EntityGraphConfig] = None):
        self.config = config or EntityGraphConfig()
        if self.config.seed:
            random.seed(self.config.seed)

        self.vendors: Dict[str, VendorEntity] = {}
        self.customers: Dict[str, CustomerEntity] = {}
        self.products: Dict[str, ProductEntity] = {}
        self.hsn_tree: Dict[str, HSNNode] = {}

        self.relationships: List[Tuple[str, str, RelationType, Dict]] = []

        self._vendor_names = self._load_vendor_names()
        self._product_catalog = self._load_product_catalog()
        self._hsn_master = self._load_hsn_master()
        self._indian_states = self._load_indian_states()

    def _load_vendor_names(self) -> List[Dict[str, str]]:
        """Load vendor name templates."""
        return [
            {"prefix": "", "name": "Sharma", "suffix": "Enterprises"},
            {"prefix": "", "name": "Gupta", "suffix": "Trading Co."},
            {"prefix": "Shri", "name": "Balaji", "suffix": "Industries"},
            {"prefix": "", "name": "Patel", "suffix": "Brothers"},
            {"prefix": "", "name": "Kumar", "suffix": "& Sons"},
            {"prefix": "", "name": "Singh", "suffix": "Traders"},
            {"prefix": "", "name": "Agarwal", "suffix": "Distributors"},
            {"prefix": "M/s", "name": "National", "suffix": "Suppliers"},
            {"prefix": "", "name": "Bharat", "suffix": "Corporation"},
            {"prefix": "", "name": "Hindustan", "suffix": "Pvt. Ltd."},
            {"prefix": "", "name": "Lakshmi", "suffix": "Agencies"},
            {"prefix": "", "name": "Ganesh", "suffix": "Enterprises"},
            {"prefix": "", "name": "Krishna", "suffix": "Trading"},
            {"prefix": "", "name": "Mahesh", "suffix": "Industries"},
            {"prefix": "", "name": "Suresh", "suffix": "& Company"},
            {"prefix": "", "name": "Rajesh", "suffix": "Exports"},
            {"prefix": "", "name": "Ramesh", "suffix": "Imports"},
            {"prefix": "", "name": "Jain", "suffix": "Traders"},
            {"prefix": "", "name": "Modi", "suffix": "Enterprises"},
            {"prefix": "", "name": "Shah", "suffix": "Brothers"},
        ]

    def _load_product_catalog(self) -> Dict[str, List[Dict]]:
        """Load product catalog by category."""
        return {
            "electronics": [
                {"name": "LED Television 32 inch", "hsn": "85287200", "unit": "NOS", "price_range": (12000, 25000), "gst": 18},
                {"name": "Mobile Phone", "hsn": "85171290", "unit": "NOS", "price_range": (8000, 50000), "gst": 12},
                {"name": "Laptop Computer", "hsn": "84713010", "unit": "NOS", "price_range": (30000, 150000), "gst": 18},
                {"name": "Refrigerator", "hsn": "84181000", "unit": "NOS", "price_range": (15000, 60000), "gst": 18},
                {"name": "Washing Machine", "hsn": "84501100", "unit": "NOS", "price_range": (12000, 45000), "gst": 18},
            ],
            "textiles": [
                {"name": "Cotton Fabric", "hsn": "52091100", "unit": "MTR", "price_range": (100, 500), "gst": 5},
                {"name": "Silk Saree", "hsn": "50072010", "unit": "NOS", "price_range": (2000, 25000), "gst": 5},
                {"name": "Readymade Shirt", "hsn": "62052000", "unit": "NOS", "price_range": (500, 3000), "gst": 12},
                {"name": "Woolen Blanket", "hsn": "63012000", "unit": "NOS", "price_range": (800, 5000), "gst": 12},
            ],
            "food": [
                {"name": "Basmati Rice", "hsn": "10063020", "unit": "KGS", "price_range": (80, 200), "gst": 5},
                {"name": "Wheat Flour", "hsn": "11010000", "unit": "KGS", "price_range": (30, 60), "gst": 0},
                {"name": "Sugar", "hsn": "17011400", "unit": "KGS", "price_range": (40, 60), "gst": 5},
                {"name": "Cooking Oil", "hsn": "15079010", "unit": "LTR", "price_range": (100, 200), "gst": 5},
                {"name": "Tea Leaves", "hsn": "09021000", "unit": "KGS", "price_range": (200, 800), "gst": 5},
            ],
            "construction": [
                {"name": "Portland Cement", "hsn": "25232910", "unit": "BAG", "price_range": (300, 450), "gst": 28},
                {"name": "TMT Steel Bar", "hsn": "72142000", "unit": "KGS", "price_range": (50, 80), "gst": 18},
                {"name": "Bricks", "hsn": "69010010", "unit": "NOS", "price_range": (6, 12), "gst": 5},
                {"name": "Sand", "hsn": "25051000", "unit": "CFT", "price_range": (40, 80), "gst": 5},
                {"name": "Plywood", "hsn": "44123100", "unit": "SQF", "price_range": (50, 150), "gst": 18},
            ],
            "pharma": [
                {"name": "Paracetamol 500mg", "hsn": "30049099", "unit": "STR", "price_range": (10, 30), "gst": 12},
                {"name": "Amoxicillin 250mg", "hsn": "30041010", "unit": "STR", "price_range": (50, 150), "gst": 12},
                {"name": "Insulin Injection", "hsn": "30043100", "unit": "VIA", "price_range": (200, 800), "gst": 5},
                {"name": "Surgical Gloves", "hsn": "40151100", "unit": "PAI", "price_range": (5, 20), "gst": 12},
            ],
            "auto_parts": [
                {"name": "Engine Oil", "hsn": "27101950", "unit": "LTR", "price_range": (200, 600), "gst": 18},
                {"name": "Tyre", "hsn": "40111000", "unit": "NOS", "price_range": (2000, 15000), "gst": 28},
                {"name": "Battery", "hsn": "85071000", "unit": "NOS", "price_range": (3000, 12000), "gst": 28},
                {"name": "Brake Pad", "hsn": "87083000", "unit": "SET", "price_range": (500, 3000), "gst": 28},
            ],
        }

    def _load_hsn_master(self) -> Dict[str, Dict]:
        """Load HSN code hierarchy."""
        return {
            "01": {"desc": "Live animals", "gst": 0, "chapter": 1},
            "02": {"desc": "Meat and edible meat offal", "gst": 0, "chapter": 2},
            "09": {"desc": "Coffee, tea, mate and spices", "gst": 5, "chapter": 9},
            "10": {"desc": "Cereals", "gst": 0, "chapter": 10},
            "11": {"desc": "Products of milling industry", "gst": 0, "chapter": 11},
            "15": {"desc": "Animal or vegetable fats and oils", "gst": 5, "chapter": 15},
            "17": {"desc": "Sugars and sugar confectionery", "gst": 5, "chapter": 17},
            "25": {"desc": "Salt; sulphur; earths and stone", "gst": 5, "chapter": 25},
            "27": {"desc": "Mineral fuels, mineral oils", "gst": 18, "chapter": 27},
            "30": {"desc": "Pharmaceutical products", "gst": 12, "chapter": 30},
            "40": {"desc": "Rubber and articles thereof", "gst": 18, "chapter": 40},
            "44": {"desc": "Wood and articles of wood", "gst": 18, "chapter": 44},
            "50": {"desc": "Silk", "gst": 5, "chapter": 50},
            "52": {"desc": "Cotton", "gst": 5, "chapter": 52},
            "62": {"desc": "Articles of apparel, not knitted", "gst": 12, "chapter": 62},
            "63": {"desc": "Other made up textile articles", "gst": 12, "chapter": 63},
            "69": {"desc": "Ceramic products", "gst": 18, "chapter": 69},
            "72": {"desc": "Iron and steel", "gst": 18, "chapter": 72},
            "84": {"desc": "Nuclear reactors, boilers, machinery", "gst": 18, "chapter": 84},
            "85": {"desc": "Electrical machinery and equipment", "gst": 18, "chapter": 85},
            "87": {"desc": "Vehicles other than railway", "gst": 28, "chapter": 87},
        }

    def _load_indian_states(self) -> Dict[str, Dict]:
        """Load Indian state data with GST codes."""
        return {
            "01": {"name": "Jammu & Kashmir", "code": "JK"},
            "02": {"name": "Himachal Pradesh", "code": "HP"},
            "03": {"name": "Punjab", "code": "PB"},
            "04": {"name": "Chandigarh", "code": "CH"},
            "05": {"name": "Uttarakhand", "code": "UK"},
            "06": {"name": "Haryana", "code": "HR"},
            "07": {"name": "Delhi", "code": "DL"},
            "08": {"name": "Rajasthan", "code": "RJ"},
            "09": {"name": "Uttar Pradesh", "code": "UP"},
            "10": {"name": "Bihar", "code": "BR"},
            "11": {"name": "Sikkim", "code": "SK"},
            "12": {"name": "Arunachal Pradesh", "code": "AR"},
            "13": {"name": "Nagaland", "code": "NL"},
            "14": {"name": "Manipur", "code": "MN"},
            "15": {"name": "Mizoram", "code": "MZ"},
            "16": {"name": "Tripura", "code": "TR"},
            "17": {"name": "Meghalaya", "code": "ML"},
            "18": {"name": "Assam", "code": "AS"},
            "19": {"name": "West Bengal", "code": "WB"},
            "20": {"name": "Jharkhand", "code": "JH"},
            "21": {"name": "Odisha", "code": "OD"},
            "22": {"name": "Chhattisgarh", "code": "CG"},
            "23": {"name": "Madhya Pradesh", "code": "MP"},
            "24": {"name": "Gujarat", "code": "GJ"},
            "25": {"name": "Daman & Diu", "code": "DD"},
            "26": {"name": "Dadra & Nagar Haveli", "code": "DN"},
            "27": {"name": "Maharashtra", "code": "MH"},
            "29": {"name": "Karnataka", "code": "KA"},
            "30": {"name": "Goa", "code": "GA"},
            "31": {"name": "Lakshadweep", "code": "LD"},
            "32": {"name": "Kerala", "code": "KL"},
            "33": {"name": "Tamil Nadu", "code": "TN"},
            "34": {"name": "Puducherry", "code": "PY"},
            "35": {"name": "Andaman & Nicobar", "code": "AN"},
            "36": {"name": "Telangana", "code": "TS"},
            "37": {"name": "Andhra Pradesh", "code": "AP"},
        }

    def generate_gstin(self, state_code: str, pan: str, entity_number: int = 1) -> str:
        """Generate valid GSTIN with checksum."""
        gstin_without_check = f"{state_code}{pan}{entity_number}Z"

        checksum = self._calculate_gstin_checksum(gstin_without_check)
        return f"{gstin_without_check}{checksum}"

    def _calculate_gstin_checksum(self, gstin_14: str) -> str:
        """Calculate GSTIN checksum using MOD 36 algorithm."""
        char_map = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        factor = 1
        total = 0

        for char in gstin_14:
            digit = char_map.index(char)
            digit = (factor * digit) % 36
            factor = 1 if factor == 2 else 2

            digit = (digit // 36) + (digit % 36)
            total += digit

        remainder = total % 36
        check_digit = (36 - remainder) % 36
        return char_map[check_digit]

    def generate_pan(self, entity_type: str = "company") -> str:
        """Generate valid PAN format."""
        pan_chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

        first_three = "".join(random.choices(pan_chars, k=3))

        if entity_type == "company":
            fourth_char = random.choice(["C", "F", "H", "L", "T"])
        else:
            fourth_char = "P"

        fifth_char = random.choice(pan_chars)
        four_digits = f"{random.randint(1000, 9999)}"
        last_char = random.choice(pan_chars)

        return f"{first_three}{fourth_char}{fifth_char}{four_digits}{last_char}"

    def generate_vendor_hierarchy(self) -> Dict[str, VendorEntity]:
        """Generate vendor master with parent/subsidiary relationships."""
        vendors = {}
        parent_vendors = []

        num_parent_vendors = max(1, self.config.num_vendors // 4)

        for i in range(num_parent_vendors):
            vendor = self._create_vendor(i, is_parent=True)
            vendors[vendor.vendor_id] = vendor
            parent_vendors.append(vendor.vendor_id)

        remaining = self.config.num_vendors - num_parent_vendors
        for i in range(remaining):
            parent_id = random.choice(parent_vendors) if parent_vendors else None
            vendor = self._create_vendor(num_parent_vendors + i, is_parent=False, parent_vendor_id=parent_id)
            vendors[vendor.vendor_id] = vendor

            if parent_id:
                vendors[parent_id].subsidiary_ids.append(vendor.vendor_id)

        self.vendors = vendors
        return vendors

    def _create_vendor(self, index: int, is_parent: bool = False, parent_vendor_id: Optional[str] = None) -> VendorEntity:
        """Create a single vendor entity."""
        name_template = random.choice(self._vendor_names)

        prefix = name_template["prefix"]
        base_name = name_template["name"]
        suffix = name_template["suffix"]

        if index > 0:
            modifiers = ["New", "Sri", "Shri", "National", "Modern", "Super", "Royal", "Golden"]
            base_name = f"{random.choice(modifiers)} {base_name}"

        legal_name = f"{prefix} {base_name} {suffix}".strip()
        trade_name = f"{base_name} {suffix}".strip()

        state_code = random.choice(list(self._indian_states.keys()))
        pan = self.generate_pan("company")
        gstin = self.generate_gstin(state_code, pan)

        vendor_types = ["manufacturer", "distributor", "wholesaler", "retailer", "importer"]
        vendor_type = "manufacturer" if is_parent else random.choice(vendor_types)

        credit_ratings = ["AAA", "AA", "A", "BBB", "BB", "B", "C"]
        credit_weights = [0.05, 0.1, 0.25, 0.3, 0.15, 0.1, 0.05]

        turnover_ranges = {
            "manufacturer": (10000000, 500000000),
            "distributor": (5000000, 100000000),
            "wholesaler": (2000000, 50000000),
            "retailer": (500000, 10000000),
            "importer": (10000000, 200000000),
        }

        turnover_range = turnover_ranges.get(vendor_type, (1000000, 50000000))

        vendor_id = f"VND{index + 1:05d}"

        addresses = self._generate_addresses(state_code, random.randint(1, 3))
        bank_accounts = self._generate_bank_accounts(random.randint(1, 2))

        is_msme = random.random() < self.config.msme_probability

        return VendorEntity(
            vendor_id=vendor_id,
            legal_name=legal_name,
            trade_name=trade_name,
            gstin=gstin,
            pan=pan,
            registration_date=datetime.now() - timedelta(days=random.randint(365, 3650)),
            vendor_type=vendor_type,
            parent_vendor_id=parent_vendor_id,
            subsidiary_ids=[],
            addresses=addresses,
            bank_accounts=bank_accounts,
            credit_rating=random.choices(credit_ratings, credit_weights)[0],
            annual_turnover=random.uniform(*turnover_range),
            gst_return_filing_status=random.choices(["regular", "delayed", "defaulter"], [0.7, 0.2, 0.1])[0],
            msme_registered=is_msme,
            msme_number=f"UDYAM-{state_code}-00-{random.randint(1000000, 9999999)}" if is_msme else None,
            active=random.random() > self.config.inactive_entity_probability,
        )

    def _generate_addresses(self, state_code: str, count: int) -> List[Dict[str, str]]:
        """Generate address entries."""
        address_types = ["registered", "warehouse", "branch", "factory"]
        addresses = []

        street_names = [
            "MG Road",
            "Gandhi Nagar",
            "Nehru Street",
            "Station Road",
            "Market Lane",
            "Industrial Area",
            "MIDC",
            "Commercial Complex",
            "Patel Chowk",
            "Shivaji Nagar",
            "Civil Lines",
            "Sadar Bazaar",
        ]

        for i in range(count):
            state_info = self._indian_states.get(state_code, {"name": "Maharashtra", "code": "MH"})

            addresses.append(
                {
                    "type": address_types[i % len(address_types)],
                    "line1": f"{random.randint(1, 500)}, {random.choice(street_names)}",
                    "line2": f"Near {random.choice(['Bus Stand', 'Railway Station', 'Main Market', 'Industrial Estate'])}",
                    "city": random.choice(["Mumbai", "Delhi", "Bangalore", "Chennai", "Hyderabad", "Ahmedabad", "Pune", "Kolkata"]),
                    "state": state_info["name"],
                    "state_code": state_code,
                    "pincode": f"{random.randint(100000, 999999)}",
                }
            )

        return addresses

    def _generate_bank_accounts(self, count: int) -> List[Dict[str, str]]:
        """Generate bank account entries."""
        banks = [
            {"name": "State Bank of India", "ifsc_prefix": "SBIN"},
            {"name": "HDFC Bank", "ifsc_prefix": "HDFC"},
            {"name": "ICICI Bank", "ifsc_prefix": "ICIC"},
            {"name": "Axis Bank", "ifsc_prefix": "UTIB"},
            {"name": "Punjab National Bank", "ifsc_prefix": "PUNB"},
            {"name": "Bank of Baroda", "ifsc_prefix": "BARB"},
            {"name": "Kotak Mahindra Bank", "ifsc_prefix": "KKBK"},
            {"name": "Yes Bank", "ifsc_prefix": "YESB"},
        ]

        accounts = []
        for i in range(count):
            bank = random.choice(banks)
            accounts.append(
                {
                    "bank_name": bank["name"],
                    "account_number": f"{random.randint(10000000000, 99999999999)}",
                    "ifsc_code": f"{bank['ifsc_prefix']}0{random.randint(100000, 999999)}",
                    "account_type": random.choice(["current", "savings"]),
                    "branch": f"{random.choice(['Main', 'Corporate', 'Commercial', 'Industrial'])} Branch",
                }
            )

        return accounts

    def generate_customer_base(self) -> Dict[str, CustomerEntity]:
        """Generate customer master with credit history."""
        customers = {}

        for i in range(self.config.num_customers):
            customer = self._create_customer(i)
            customers[customer.customer_id] = customer

        self.customers = customers
        return customers

    def _create_customer(self, index: int) -> CustomerEntity:
        """Create a single customer entity."""
        is_b2b = random.random() < self.config.b2b_customer_probability

        if is_b2b:
            name_template = random.choice(self._vendor_names)
            name = f"{name_template['prefix']} {name_template['name']} {name_template['suffix']}".strip()
            customer_type = random.choice(["b2b", "government"])
            state_code = random.choice(list(self._indian_states.keys()))
            pan = self.generate_pan("company")
            gstin = self.generate_gstin(state_code, pan)
        else:
            first_names = ["Rahul", "Priya", "Amit", "Sunita", "Vijay", "Anita", "Rajesh", "Kavita"]
            last_names = ["Sharma", "Verma", "Singh", "Gupta", "Patel", "Kumar", "Jain", "Shah"]
            name = f"{random.choice(first_names)} {random.choice(last_names)}"
            customer_type = "b2c"
            pan = self.generate_pan("individual")
            gstin = None

        credit_limit = random.uniform(*self.config.customer_credit_limit_range) if is_b2b else 0

        has_payment_delay = random.random() < self.config.payment_delay_probability
        avg_delay = random.uniform(5, 45) if has_payment_delay else 0

        total_orders = random.randint(1, 100)
        avg_order_value = random.uniform(5000, 500000) if is_b2b else random.uniform(500, 50000)
        total_value = total_orders * avg_order_value

        current_outstanding = random.uniform(0, min(credit_limit * 0.8, total_value * 0.3)) if is_b2b else 0

        payment_history = self._generate_payment_history(total_orders, avg_delay)

        risk_category = "low"
        if avg_delay > 30 or current_outstanding > credit_limit * 0.7:
            risk_category = "high"
        elif avg_delay > 15 or current_outstanding > credit_limit * 0.5:
            risk_category = "medium"

        customer_id = f"CUS{index + 1:05d}"

        return CustomerEntity(
            customer_id=customer_id,
            name=name,
            gstin=gstin,
            pan=pan,
            customer_type=customer_type,
            credit_limit=credit_limit,
            current_outstanding=current_outstanding,
            payment_terms_days=random.choice([7, 15, 30, 45, 60, 90]),
            average_payment_delay_days=avg_delay,
            total_orders=total_orders,
            total_value=total_value,
            last_order_date=datetime.now() - timedelta(days=random.randint(1, 180)),
            payment_history=payment_history,
            risk_category=risk_category,
            preferred_payment_mode=random.choice(["bank_transfer", "cheque", "cash", "upi"]),
            addresses=self._generate_addresses(random.choice(list(self._indian_states.keys())), random.randint(1, 2)),
            active=random.random() > self.config.inactive_entity_probability,
        )

    def _generate_payment_history(self, num_payments: int, avg_delay: float) -> List[Dict[str, Any]]:
        """Generate payment history records."""
        history = []

        sample_size = min(num_payments, 10)

        for i in range(sample_size):
            invoice_date = datetime.now() - timedelta(days=random.randint(30, 365))
            due_date = invoice_date + timedelta(days=random.choice([7, 15, 30, 45, 60]))

            delay = max(0, int(random.gauss(avg_delay, avg_delay / 2)))
            payment_date = due_date + timedelta(days=delay)

            amount = random.uniform(10000, 500000)

            history.append(
                {
                    "invoice_number": f"INV{random.randint(10000, 99999)}",
                    "invoice_date": invoice_date.isoformat(),
                    "due_date": due_date.isoformat(),
                    "payment_date": payment_date.isoformat(),
                    "amount": round(amount, 2),
                    "delay_days": delay,
                    "payment_mode": random.choice(["bank_transfer", "cheque", "upi"]),
                }
            )

        return history

    def generate_product_catalog(self) -> Dict[str, ProductEntity]:
        """Generate product catalog with HSN hierarchy."""
        products = {}

        self._build_hsn_tree()

        categories = list(self._product_catalog.keys())
        products_per_category = self.config.num_products // len(categories)

        index = 0
        for category in categories:
            category_products = self._product_catalog[category]

            for _ in range(products_per_category):
                base_product = random.choice(category_products)
                product = self._create_product(index, category, base_product)
                products[product.product_id] = product
                index += 1

        self.products = products
        return products

    def _build_hsn_tree(self) -> None:
        """Build HSN code hierarchy tree."""
        for code, info in self._hsn_master.items():
            self.hsn_tree[code] = HSNNode(
                code=code,
                description=info["desc"],
                gst_rate=info["gst"],
                level=2,
                chapter=info["chapter"],
            )

    def _create_product(self, index: int, category: str, base_product: Dict) -> ProductEntity:
        """Create a single product entity."""
        product_id = f"PRD{index + 1:05d}"

        variants = []
        if random.random() < 0.3:
            variant_attrs = ["size", "color", "weight", "pack_size"]
            num_variants = random.randint(2, 5)

            for v in range(num_variants):
                variant = {
                    "variant_id": f"{product_id}-V{v + 1}",
                    "attributes": {},
                    "price_modifier": random.uniform(0.8, 1.5),
                }

                attr = random.choice(variant_attrs)
                if attr == "size":
                    variant["attributes"]["size"] = random.choice(["S", "M", "L", "XL", "XXL"])
                elif attr == "color":
                    variant["attributes"]["color"] = random.choice(["Red", "Blue", "Green", "Black", "White"])
                elif attr == "weight":
                    variant["attributes"]["weight"] = f"{random.choice([250, 500, 1000, 2000])}g"
                elif attr == "pack_size":
                    variant["attributes"]["pack_size"] = random.choice([1, 5, 10, 20, 50])

                variants.append(variant)

        base_price = random.uniform(*base_product["price_range"])

        manufacturer_id = None
        if self.vendors:
            manufacturers = [v for v in self.vendors.values() if v.vendor_type == "manufacturer"]
            if manufacturers:
                manufacturer_id = random.choice(manufacturers).vendor_id

        is_pharma = category == "pharma"
        is_food = category == "food"

        return ProductEntity(
            product_id=product_id,
            name=base_product["name"],
            description=f"{base_product['name']} - {category.title()} Category",
            hsn_code=base_product["hsn"],
            unit_of_measure=base_product["unit"],
            base_price=round(base_price, 2),
            gst_rate=base_product["gst"],
            category=category,
            subcategory=base_product["name"].split()[0],
            brand=random.choice(["Brand A", "Brand B", "Brand C", "Generic"]) if is_pharma else None,
            manufacturer_id=manufacturer_id,
            variants=variants,
            batch_tracked=is_pharma or is_food,
            serial_tracked=category == "electronics",
            expiry_tracked=is_pharma or is_food,
            shelf_life_days=random.choice([180, 365, 730, 1095]) if (is_pharma or is_food) else None,
            active=random.random() > self.config.inactive_entity_probability,
        )

    def get_vendor_chain(self, vendor_id: str) -> List[str]:
        """Get the chain of vendors from root to given vendor."""
        chain = []
        current_id = vendor_id

        while current_id:
            chain.append(current_id)
            vendor = self.vendors.get(current_id)
            if vendor:
                current_id = vendor.parent_vendor_id
            else:
                break

        return list(reversed(chain))

    def get_related_vendors(self, vendor_id: str) -> Dict[str, List[str]]:
        """Get all vendors related to a given vendor."""
        vendor = self.vendors.get(vendor_id)
        if not vendor:
            return {"parent": [], "siblings": [], "subsidiaries": []}

        parent_id = vendor.parent_vendor_id

        siblings = []
        if parent_id:
            parent = self.vendors.get(parent_id)
            if parent:
                siblings = [s for s in parent.subsidiary_ids if s != vendor_id]

        return {
            "parent": [parent_id] if parent_id else [],
            "siblings": siblings,
            "subsidiaries": vendor.subsidiary_ids,
        }

    def get_hsn_hierarchy(self, hsn_code: str) -> List[HSNNode]:
        """Get HSN hierarchy from chapter to specific code."""
        hierarchy = []

        levels = [2, 4, 6, 8]
        for level in levels:
            if len(hsn_code) >= level:
                parent_code = hsn_code[:level]
                if parent_code in self.hsn_tree:
                    hierarchy.append(self.hsn_tree[parent_code])

        return hierarchy

    def get_customer_credit_status(self, customer_id: str) -> Dict[str, Any]:
        """Get customer credit status and recommendations."""
        customer = self.customers.get(customer_id)
        if not customer:
            return {"error": "Customer not found"}

        utilization = customer.current_outstanding / customer.credit_limit if customer.credit_limit > 0 else 0
        available_credit = max(0, customer.credit_limit - customer.current_outstanding)

        recommendation = "approve"
        if utilization > 0.9:
            recommendation = "reject_credit_limit"
        elif utilization > 0.7:
            recommendation = "review"
        elif customer.average_payment_delay_days > 30:
            recommendation = "review_payment_history"
        elif customer.risk_category == "high":
            recommendation = "reject_risk"

        return {
            "customer_id": customer_id,
            "name": customer.name,
            "credit_limit": customer.credit_limit,
            "current_outstanding": customer.current_outstanding,
            "available_credit": available_credit,
            "utilization_percent": round(utilization * 100, 2),
            "average_delay_days": customer.average_payment_delay_days,
            "risk_category": customer.risk_category,
            "recommendation": recommendation,
            "last_order_date": customer.last_order_date.isoformat() if customer.last_order_date else None,
        }

    def select_vendor_for_transaction(
        self, product_category: Optional[str] = None, min_credit_rating: str = "B", exclude_inactive: bool = True
    ) -> Optional[VendorEntity]:
        """Select appropriate vendor for a transaction."""
        rating_order = ["AAA", "AA", "A", "BBB", "BB", "B", "C", "D"]
        min_rating_idx = rating_order.index(min_credit_rating) if min_credit_rating in rating_order else 6

        eligible_vendors = [
            v
            for v in self.vendors.values()
            if (not exclude_inactive or v.active)
            and rating_order.index(v.credit_rating) <= min_rating_idx
            and v.gst_return_filing_status != "defaulter"
        ]

        if not eligible_vendors:
            return None

        weights = [
            10 if v.vendor_type == "manufacturer" else 7 if v.vendor_type == "distributor" else 5 if v.vendor_type == "wholesaler" else 3
            for v in eligible_vendors
        ]

        return random.choices(eligible_vendors, weights=weights)[0]

    def select_customer_for_transaction(
        self, customer_type: Optional[str] = None, min_available_credit: float = 0, exclude_high_risk: bool = False
    ) -> Optional[CustomerEntity]:
        """Select appropriate customer for a transaction."""
        eligible_customers = [
            c
            for c in self.customers.values()
            if c.active
            and (customer_type is None or c.customer_type == customer_type)
            and (c.credit_limit - c.current_outstanding) >= min_available_credit
            and (not exclude_high_risk or c.risk_category != "high")
        ]

        if not eligible_customers:
            return None

        return random.choice(eligible_customers)

    def select_products_for_invoice(
        self, category: Optional[str] = None, num_items: int = 5, include_variants: bool = True
    ) -> List[Tuple[ProductEntity, Optional[Dict]]]:
        """Select products for an invoice."""
        eligible_products = [p for p in self.products.values() if p.active and (category is None or p.category == category)]

        if not eligible_products:
            return []

        selected = random.sample(eligible_products, min(num_items, len(eligible_products)))

        result = []
        for product in selected:
            variant = None
            if include_variants and product.variants and random.random() < 0.5:
                variant = random.choice(product.variants)
            result.append((product, variant))

        return result

    def build_transaction_context(self, transaction_type: str = "invoice") -> Dict[str, Any]:
        """Build complete transaction context with related entities."""
        vendor = self.select_vendor_for_transaction()
        if not vendor:
            return {"error": "No eligible vendor found"}

        customer_type = random.choice(["b2b", "b2c", "government"])
        customer = self.select_customer_for_transaction(customer_type=customer_type)
        if not customer:
            return {"error": "No eligible customer found"}

        num_items = random.randint(1, 10)
        products = self.select_products_for_invoice(num_items=num_items)

        related_vendors = self.get_related_vendors(vendor.vendor_id)
        credit_status = self.get_customer_credit_status(customer.customer_id)

        return {
            "transaction_type": transaction_type,
            "vendor": {
                "id": vendor.vendor_id,
                "name": vendor.trade_name,
                "gstin": vendor.gstin,
                "pan": vendor.pan,
                "type": vendor.vendor_type,
                "address": vendor.addresses[0] if vendor.addresses else None,
                "bank": vendor.bank_accounts[0] if vendor.bank_accounts else None,
                "is_msme": vendor.msme_registered,
                "msme_number": vendor.msme_number,
            },
            "vendor_hierarchy": {
                "chain": self.get_vendor_chain(vendor.vendor_id),
                "related": related_vendors,
            },
            "customer": {
                "id": customer.customer_id,
                "name": customer.name,
                "gstin": customer.gstin,
                "pan": customer.pan,
                "type": customer.customer_type,
                "address": customer.addresses[0] if customer.addresses else None,
                "credit_status": credit_status,
            },
            "line_items": [
                {
                    "product_id": p.product_id,
                    "name": p.name,
                    "hsn": p.hsn_code,
                    "unit": p.unit_of_measure,
                    "price": p.base_price * (v.get("price_modifier", 1) if v else 1),
                    "gst_rate": p.gst_rate,
                    "variant": v,
                    "batch_required": p.batch_tracked,
                    "serial_required": p.serial_tracked,
                }
                for p, v in products
            ],
            "metadata": {
                "generated_at": datetime.now().isoformat(),
                "vendor_credit_rating": vendor.credit_rating,
                "customer_risk": customer.risk_category,
                "is_inter_state": self._is_inter_state(vendor, customer),
            },
        }

    def _is_inter_state(self, vendor: VendorEntity, customer: CustomerEntity) -> bool:
        """Check if transaction is inter-state."""
        if not vendor.addresses or not customer.addresses:
            return random.choice([True, False])

        vendor_state = vendor.addresses[0].get("state_code", "")
        customer_state = customer.addresses[0].get("state_code", "")

        return vendor_state != customer_state

    def export_graph(self, format: str = "json") -> str:
        """Export entity graph data."""
        data = {
            "vendors": {vid: self._entity_to_dict(v) for vid, v in self.vendors.items()},
            "customers": {cid: self._entity_to_dict(c) for cid, c in self.customers.items()},
            "products": {pid: self._entity_to_dict(p) for pid, p in self.products.items()},
            "hsn_tree": {code: self._entity_to_dict(node) for code, node in self.hsn_tree.items()},
            "relationships": self.relationships,
            "metadata": {
                "generated_at": datetime.now().isoformat(),
                "config": {
                    "num_vendors": self.config.num_vendors,
                    "num_customers": self.config.num_customers,
                    "num_products": self.config.num_products,
                },
            },
        }

        return json.dumps(data, indent=2, default=str)

    def _entity_to_dict(self, entity) -> Dict:
        """Convert dataclass entity to dictionary."""
        if hasattr(entity, "__dataclass_fields__"):
            result = {}
            for field_name in entity.__dataclass_fields__:
                value = getattr(entity, field_name)
                if isinstance(value, datetime):
                    result[field_name] = value.isoformat()
                elif isinstance(value, Enum):
                    result[field_name] = value.value
                else:
                    result[field_name] = value
            return result
        return entity


class EntityGraphGenerator:
    """Factory for generating entity graphs with different configurations."""

    @staticmethod
    def create_small_business_graph(seed: Optional[int] = None) -> EntityGraph:
        """Create graph for small business scenario."""
        config = EntityGraphConfig(
            num_vendors=20,
            num_customers=50,
            num_products=100,
            vendor_hierarchy_depth=2,
            max_subsidiaries_per_vendor=2,
            customer_credit_limit_range=(10000.0, 500000.0),
            msme_probability=0.8,
            seed=seed,
        )
        graph = EntityGraph(config)
        graph.generate_vendor_hierarchy()
        graph.generate_customer_base()
        graph.generate_product_catalog()
        return graph

    @staticmethod
    def create_enterprise_graph(seed: Optional[int] = None) -> EntityGraph:
        """Create graph for enterprise scenario."""
        config = EntityGraphConfig(
            num_vendors=100,
            num_customers=500,
            num_products=500,
            vendor_hierarchy_depth=4,
            max_subsidiaries_per_vendor=10,
            customer_credit_limit_range=(100000.0, 10000000.0),
            msme_probability=0.2,
            seed=seed,
        )
        graph = EntityGraph(config)
        graph.generate_vendor_hierarchy()
        graph.generate_customer_base()
        graph.generate_product_catalog()
        return graph

    @staticmethod
    def create_retail_graph(seed: Optional[int] = None) -> EntityGraph:
        """Create graph for retail scenario."""
        config = EntityGraphConfig(
            num_vendors=30,
            num_customers=200,
            num_products=300,
            vendor_hierarchy_depth=2,
            b2b_customer_probability=0.3,
            customer_credit_limit_range=(5000.0, 100000.0),
            seed=seed,
        )
        graph = EntityGraph(config)
        graph.generate_vendor_hierarchy()
        graph.generate_customer_base()
        graph.generate_product_catalog()
        return graph
