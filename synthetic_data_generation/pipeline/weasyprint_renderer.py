"""
weasyprint_renderer.py
──────────────────────
Production-grade document renderer using WeasyPrint (HTML/CSS → PNG).
Generates realistic business documents with proper typography and layout.
"""

from __future__ import annotations

import io
import random
from dataclasses import dataclass
from typing import Any

import fitz  # PyMuPDF
from PIL import Image
from pipeline.content_generator import ContentPackage
from weasyprint import CSS, HTML

# ── Color palettes (same as PIL renderer for consistency) ─────────────────────

PALETTES = [
    {
        "header_bg": "#1a237e",
        "header_text": "#ffffff",
        "accent": "#3949ab",
        "border": "#c5cae9",
        "body_bg": "#f8f9ff",
    },
    {
        "header_bg": "#b71c1c",
        "header_text": "#ffffff",
        "accent": "#e53935",
        "border": "#ffcdd2",
        "body_bg": "#fff8f8",
    },
    {
        "header_bg": "#1b5e20",
        "header_text": "#ffffff",
        "accent": "#388e3c",
        "border": "#c8e6c9",
        "body_bg": "#f8fff8",
    },
    {
        "header_bg": "#37474f",
        "header_text": "#ffffff",
        "accent": "#607d8b",
        "border": "#eceff1",
        "body_bg": "#f9fafb",
    },
    {
        "header_bg": "#4a148c",
        "header_text": "#ffffff",
        "accent": "#7b1fa2",
        "border": "#e1bee7",
        "body_bg": "#fdf8ff",
    },
    {
        "header_bg": "#e65100",
        "header_text": "#ffffff",
        "accent": "#f4511e",
        "border": "#ffe0b2",
        "body_bg": "#fff8f0",
    },
    {
        "header_bg": "#006064",
        "header_text": "#ffffff",
        "accent": "#00838f",
        "border": "#b2ebf2",
        "body_bg": "#f0fdff",
    },
    {
        "header_bg": "#880e4f",
        "header_text": "#ffffff",
        "accent": "#c2185b",
        "border": "#fce4ec",
        "body_bg": "#fff5f8",
    },
    {
        "header_bg": "#212121",
        "header_text": "#ffffff",
        "accent": "#424242",
        "border": "#eeeeee",
        "body_bg": "#fafafa",
    },
    {
        "header_bg": "#004d40",
        "header_text": "#ffffff",
        "accent": "#00695c",
        "border": "#b2dfdb",
        "body_bg": "#f0f8f7",
    },
    {
        "header_bg": "#0277bd",
        "header_text": "#ffffff",
        "accent": "#0288d1",
        "border": "#b3e5fc",
        "body_bg": "#f0f8ff",
    },
    {
        "header_bg": "#f57f17",
        "header_text": "#ffffff",
        "accent": "#f9a825",
        "border": "#fff9c4",
        "body_bg": "#fffdf0",
    },
    {
        "header_bg": "#263238",
        "header_text": "#eceff1",
        "accent": "#455a64",
        "border": "#90a4ae",
        "body_bg": "#fafafa",
    },
    {
        "header_bg": "#3e2723",
        "header_text": "#ffffff",
        "accent": "#5d4037",
        "border": "#d7ccc8",
        "body_bg": "#efebe9",
    },
    {
        "header_bg": "#01579b",
        "header_text": "#ffffff",
        "accent": "#0277bd",
        "border": "#81d4fa",
        "body_bg": "#e1f5fe",
    },
    {
        "header_bg": "#311b92",
        "header_text": "#ffffff",
        "accent": "#512da8",
        "border": "#b39ddb",
        "body_bg": "#ede7f6",
    },
    {
        "header_bg": "#1a1a2e",
        "header_text": "#ffffff",
        "accent": "#16213e",
        "border": "#0f3460",
        "body_bg": "#e8e8e8",
    },
    {
        "header_bg": "#2d3436",
        "header_text": "#ffffff",
        "accent": "#636e72",
        "border": "#b2bec3",
        "body_bg": "#ffffff",
    },
    {
        "header_bg": "#192a56",
        "header_text": "#ffffff",
        "accent": "#273c75",
        "border": "#7f8fa6",
        "body_bg": "#f5f6fa",
    },
    {
        "header_bg": "#2c3e50",
        "header_text": "#ffffff",
        "accent": "#34495e",
        "border": "#95a5a6",
        "body_bg": "#ecf0f1",
    },
]

# Document type display names
DOC_TYPE_LABELS = {
    "tax_invoice": "TAX INVOICE",
    "proforma_invoice": "PROFORMA INVOICE",
    "credit_note": "CREDIT NOTE",
    "debit_note": "DEBIT NOTE",
    "recurring_invoice": "RECURRING INVOICE",
    "self_billing_invoice": "SELF-BILLING INVOICE",
    "receipt_pos": "RECEIPT",
    "receipt_ecommerce": "ORDER RECEIPT",
    "payment_ack_receipt": "PAYMENT ACKNOWLEDGEMENT",
    "petty_cash_voucher": "PETTY CASH VOUCHER",
    "purchase_order": "PURCHASE ORDER",
    "blanket_po": "BLANKET PURCHASE ORDER",
    "amended_po": "AMENDED PURCHASE ORDER",
    "grn": "GOODS RECEIPT NOTE",
    "delivery_challan": "DELIVERY CHALLAN",
    "e_way_bill": "E-WAY BILL",
    "airway_bill": "AIRWAY BILL",
    "bill_of_lading": "BILL OF LADING",
    "bank_statement": "BANK STATEMENT",
    "expense_claim": "EXPENSE CLAIM",
    "salary_slip": "SALARY SLIP",
    "contract": "CONTRACT",
    "insurance_policy": "INSURANCE POLICY",
}


@dataclass
class TemplateConfig:
    palette_idx: int
    table_style: str  # "bordered" | "striped" | "minimal"
    header_style: str  # "full" | "compact" | "modern"
    font_size: int
    watermark: str | None


class WeasyPrintRenderer:
    """Renders ContentPackage → PIL.Image using WeasyPrint HTML/CSS."""

    PAGE_W = 1240
    PAGE_H = 1754
    DPI = 150

    def __init__(self, cfg: dict[str, Any], seed: int = 0):
        self.cfg = cfg.get("rendering", {})
        self.rng = random.Random(seed)

    def render(self, pkg: ContentPackage) -> Image.Image:
        config = self._select_config(pkg)
        html_content = self._build_html(pkg, config)
        css_content = self._build_css(config)

        html = HTML(string=html_content)
        css = CSS(string=css_content)

        # Render HTML to PDF in memory
        pdf_bytes = html.write_pdf(stylesheets=[css])

        # Use PyMuPDF to convert PDF to image
        pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")

        if len(pdf_doc) == 0:
            pdf_doc.close()
            return Image.new("RGB", (self.PAGE_W, self.PAGE_H), "white")

        page = pdf_doc[0]

        # Calculate zoom for target resolution
        zoom = self.DPI / 72.0  # PDF uses 72 DPI by default
        mat = fitz.Matrix(zoom, zoom)

        # Render page to pixmap
        pix = page.get_pixmap(matrix=mat, alpha=False)

        # Convert to PIL Image
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        pdf_doc.close()

        # Resize to exact target dimensions if needed
        if img.size != (self.PAGE_W, self.PAGE_H):
            img = img.resize((self.PAGE_W, self.PAGE_H), Image.LANCZOS)

        return img

    def _select_config(self, pkg: ContentPackage) -> TemplateConfig:
        v = pkg.template_variant
        table_styles = ["bordered", "striped", "minimal"]
        header_styles = ["full", "compact", "modern"]

        watermark = None
        status = pkg.doc_fields.get("doc_status", "")
        if "CANCELLED" in status:
            watermark = "CANCELLED"
        elif "DRAFT" in status or "PROFORMA" in status:
            watermark = "DRAFT"
        elif self.rng.random() < 0.08:
            watermark = self.rng.choice(["ORIGINAL", "COPY", "DUPLICATE", "PAID"])

        return TemplateConfig(
            palette_idx=v % len(PALETTES),
            table_style=table_styles[v % len(table_styles)],
            header_style=header_styles[v % len(header_styles)],
            font_size=10 + (v % 4),
            watermark=watermark,
        )

    def _build_html(self, pkg: ContentPackage, config: TemplateConfig) -> str:
        palette = PALETTES[config.palette_idx]
        doc_label = DOC_TYPE_LABELS.get(pkg.doc_type, pkg.doc_type.upper().replace("_", " "))

        vendor = pkg.vendor_record or {}
        vendor_name = vendor.get("name", "Company Name")
        vendor_addr = vendor.get("address", "")
        vendor_gstin = vendor.get("gstin", "")
        vendor_pan = vendor.get("pan", "")

        doc_no = (
            pkg.doc_fields.get("invoice_number")
            or pkg.doc_fields.get("po_number")
            or pkg.doc_fields.get("grn_number")
            or pkg.doc_fields.get("receipt_number")
            or ""
        )
        doc_date = pkg.doc_fields.get("invoice_date") or pkg.doc_fields.get("po_date") or pkg.doc_fields.get("grn_date") or ""

        buyer_name = pkg.doc_fields.get("buyer_name", "")
        buyer_addr = pkg.doc_fields.get("buyer_address", "")
        buyer_gstin = pkg.doc_fields.get("buyer_gstin", "")
        po_ref = pkg.doc_fields.get("po_reference", "")

        line_items_html = self._build_line_items_html(pkg, config)
        totals_html = self._build_totals_html(pkg)
        extra_fields_html = self._build_extra_fields_html(pkg)
        watermark_html = f'<div class="watermark">{config.watermark}</div>' if config.watermark else ""
        irn_html = f'<div class="irn">IRN: {pkg.irn}</div>' if pkg.irn else ""

        amount_words = pkg.doc_fields.get("amount_in_words", "")
        amount_words_html = f'<div class="amount-words"><strong>Amount in Words:</strong> {amount_words}</div>' if amount_words else ""

        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
</head>
<body>
    {watermark_html}

    <header class="doc-header">
        <div class="logo-box">{vendor_name[:2].upper()}</div>
        <div class="company-info">
            <h1 class="company-name">{vendor_name}</h1>
            <p class="company-address">{vendor_addr}</p>
            <p class="company-gstin">GSTIN: {vendor_gstin} | PAN: {vendor_pan}</p>
        </div>
        <div class="doc-meta">
            <p><strong>No:</strong> {doc_no}</p>
            <p><strong>Date:</strong> {doc_date}</p>
        </div>
    </header>

    {irn_html}

    <div class="title-band">{doc_label}</div>

    <div class="party-section">
        <div class="party-box from-box">
            <h3>Bill From</h3>
            <p><strong>{vendor_name}</strong></p>
            <p>{vendor_addr}</p>
            <p>GSTIN: {vendor_gstin}</p>
            <p>PAN: {vendor_pan}</p>
        </div>
        <div class="party-box to-box">
            <h3>Bill To</h3>
            <p><strong>{buyer_name}</strong></p>
            <p>{buyer_addr}</p>
            <p>GSTIN: {buyer_gstin}</p>
            {f"<p>PO Ref: {po_ref}</p>" if po_ref else ""}
        </div>
    </div>

    {extra_fields_html}

    {line_items_html}

    {totals_html}

    {amount_words_html}

    <footer class="doc-footer">
        <div class="footer-left">
            <p>Terms: {pkg.doc_fields.get("payment_terms", "Net 30")}</p>
            <p>Bank: {pkg.doc_fields.get("bank_name", "")} | A/C: {pkg.doc_fields.get("bank_account", "")}</p>
            <p>IFSC: {pkg.doc_fields.get("bank_ifsc", "")}</p>
        </div>
        <div class="footer-right">
            <div class="signature-box">
                <p>Authorised Signatory</p>
            </div>
        </div>
    </footer>
</body>
</html>"""
        return html

    def _build_line_items_html(self, pkg: ContentPackage, config: TemplateConfig) -> str:
        items = pkg.line_items
        if not items:
            return ""

        doc_type = pkg.doc_type

        if doc_type in ("bank_statement",):
            headers = ["Date", "Description", "Ref", "Debit", "Credit", "Balance"]
            rows = []
            for item in items[:15]:
                rows.append(f"""<tr>
                    <td>{item.get("date", "")}</td>
                    <td>{item.get("description", "")[:40]}</td>
                    <td>{item.get("reference", "")}</td>
                    <td class="amount">{self._fmt_amount(item.get("debit", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("credit", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("balance", ""))}</td>
                </tr>""")
        elif doc_type in ("salary_slip",):
            headers = ["Component", "Amount"]
            rows = []
            for item in items[:20]:
                rows.append(f"""<tr>
                    <td>{item.get("component", item.get("description", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("amount", ""))}</td>
                </tr>""")
        else:
            headers = [
                "#",
                "Description",
                "HSN",
                "Qty",
                "Unit",
                "Rate",
                "Taxable",
                "GST%",
                "CGST",
                "SGST",
                "IGST",
                "Total",
            ]
            rows = []
            for i, item in enumerate(items[:12], 1):
                rows.append(f"""<tr>
                    <td>{i}</td>
                    <td class="desc">{item.get("description", "")[:35]}</td>
                    <td>{item.get("hsn", item.get("sac", ""))}</td>
                    <td class="num">{item.get("quantity", "")}</td>
                    <td>{item.get("unit", "")}</td>
                    <td class="amount">{self._fmt_amount(item.get("unit_price", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("taxable_value", ""))}</td>
                    <td class="num">{item.get("gst_rate", "")}%</td>
                    <td class="amount">{self._fmt_amount(item.get("cgst", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("sgst", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("igst", ""))}</td>
                    <td class="amount">{self._fmt_amount(item.get("total", ""))}</td>
                </tr>""")

        header_row = "".join(f"<th>{h}</th>" for h in headers)
        rows_html = "\n".join(rows)

        return f"""
        <table class="line-items {config.table_style}">
            <thead><tr>{header_row}</tr></thead>
            <tbody>{rows_html}</tbody>
        </table>"""

    def _build_totals_html(self, pkg: ContentPackage) -> str:
        fields = pkg.doc_fields

        rows = []
        if fields.get("subtotal"):
            rows.append(("Sub Total", self._fmt_amount(fields["subtotal"])))
        if fields.get("total_cgst"):
            rows.append(("CGST", self._fmt_amount(fields["total_cgst"])))
        if fields.get("total_sgst"):
            rows.append(("SGST", self._fmt_amount(fields["total_sgst"])))
        if fields.get("total_igst"):
            rows.append(("IGST", self._fmt_amount(fields["total_igst"])))
        if fields.get("total_tax"):
            rows.append(("Total Tax", self._fmt_amount(fields["total_tax"])))
        if fields.get("discount"):
            rows.append(("Discount", self._fmt_amount(fields["discount"])))
        if fields.get("round_off"):
            rows.append(("Round Off", self._fmt_amount(fields["round_off"])))
        if fields.get("grand_total"):
            rows.append(("Grand Total", self._fmt_amount(fields["grand_total"])))
        if fields.get("advance_paid"):
            rows.append(("Advance Paid", self._fmt_amount(fields["advance_paid"])))
        if fields.get("net_payable"):
            rows.append(("Net Payable", self._fmt_amount(fields["net_payable"])))

        if not rows:
            return ""

        rows_html = "".join(
            f'<tr class="{"total-row" if "Total" in label or "Payable" in label else ""}"><td>{label}</td><td class="amount">{val}</td></tr>'
            for label, val in rows
        )

        return f"""
        <div class="totals-section">
            <table class="totals-table">
                {rows_html}
            </table>
        </div>"""

    def _build_extra_fields_html(self, pkg: ContentPackage) -> str:
        fields = pkg.doc_fields
        extra = []

        for key in [
            "supply_date",
            "due_date",
            "place_of_supply",
            "reverse_charge",
            "eway_bill_no",
            "vehicle_no",
            "transport_mode",
        ]:
            if fields.get(key):
                label = key.replace("_", " ").title()
                extra.append(f"<span><strong>{label}:</strong> {fields[key]}</span>")

        if not extra:
            return ""

        return f'<div class="extra-fields">{" | ".join(extra)}</div>'

    def _fmt_amount(self, val) -> str:
        if val is None or val == "":
            return ""
        try:
            num = float(str(val).replace(",", "").replace("₹", "").strip())
            if num >= 10000000:
                return f"₹{num / 10000000:.2f} Cr"
            elif num >= 100000:
                return f"₹{num / 100000:.2f} L"
            else:
                return f"₹{num:,.2f}"
        except (ValueError, TypeError):
            return str(val)

    def _build_css(self, config: TemplateConfig) -> str:
        p = PALETTES[config.palette_idx]
        fs = config.font_size

        # Build table style based on config
        if config.table_style == "bordered":
            table_css = f"""
                .line-items {{ border-collapse: collapse; }}
                .line-items th, .line-items td {{ border: 1px solid {p["border"]}; }}
            """
        elif config.table_style == "striped":
            table_css = f"""
                .line-items {{ border-collapse: collapse; }}
                .line-items th {{ border-bottom: 2px solid {p["accent"]}; }}
                .line-items tr:nth-child(even) {{ background: {p["body_bg"]}; }}
            """
        else:  # minimal
            table_css = f"""
                .line-items {{ border-collapse: collapse; }}
                .line-items th {{ border-bottom: 2px solid {p["accent"]}; }}
                .line-items td {{ border-bottom: 1px solid #eee; }}
            """

        return f"""
@page {{
    size: 210mm 297mm;
    margin: 10mm;
}}

body {{
    font-family: "DejaVu Sans", "Noto Sans", "Liberation Sans", Arial, sans-serif;
    font-size: {fs}pt;
    line-height: 1.4;
    color: #333;
    background: white;
    margin: 0;
    padding: 15px;
}}

.watermark {{
    position: fixed;
    top: 40%;
    left: 50%;
    transform: translate(-50%, -50%) rotate(-30deg);
    font-size: 72pt;
    font-weight: bold;
    color: rgba(200, 200, 200, 0.25);
    z-index: -1;
    pointer-events: none;
}}

.doc-header {{
    display: flex;
    align-items: flex-start;
    background: {p["header_bg"]};
    color: {p["header_text"]};
    padding: 15px;
    margin-bottom: 8px;
    border-radius: 4px;
}}

.logo-box {{
    width: 50px;
    height: 50px;
    background: {p["accent"]};
    border: 2px solid white;
    border-radius: 4px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 18pt;
    font-weight: bold;
    margin-right: 15px;
    flex-shrink: 0;
}}

.company-info {{
    flex-grow: 1;
}}

.company-name {{
    margin: 0 0 4px 0;
    font-size: {fs + 6}pt;
}}

.company-address, .company-gstin {{
    margin: 2px 0;
    font-size: {fs - 1}pt;
    opacity: 0.9;
}}

.doc-meta {{
    text-align: right;
    font-size: {fs}pt;
}}

.doc-meta p {{
    margin: 2px 0;
}}

.irn {{
    background: {p["body_bg"]};
    padding: 4px 10px;
    font-size: {fs - 2}pt;
    color: {p["accent"]};
    margin-bottom: 8px;
    border-left: 3px solid {p["accent"]};
}}

.title-band {{
    background: {p["accent"]};
    color: white;
    text-align: center;
    padding: 8px;
    font-size: {fs + 4}pt;
    font-weight: bold;
    margin-bottom: 12px;
    letter-spacing: 1px;
}}

.party-section {{
    display: flex;
    gap: 15px;
    margin-bottom: 12px;
}}

.party-box {{
    flex: 1;
    border: 1px solid {p["border"]};
    padding: 10px;
    border-radius: 4px;
}}

.party-box h3 {{
    margin: 0 0 8px 0;
    padding-bottom: 4px;
    border-bottom: 1px solid {p["border"]};
    color: {p["header_bg"]};
    font-size: {fs + 1}pt;
}}

.party-box p {{
    margin: 3px 0;
    font-size: {fs - 1}pt;
}}

.extra-fields {{
    background: {p["body_bg"]};
    padding: 8px 12px;
    margin-bottom: 12px;
    font-size: {fs - 1}pt;
    border-left: 3px solid {p["accent"]};
}}

.line-items {{
    width: 100%;
    margin-bottom: 15px;
    font-size: {fs - 1}pt;
}}

.line-items th {{
    background: {p["header_bg"]};
    color: {p["header_text"]};
    padding: 6px 4px;
    text-align: left;
    font-weight: bold;
}}

.line-items td {{
    padding: 5px 4px;
    vertical-align: top;
}}

.line-items .desc {{
    max-width: 180px;
}}

.line-items .num {{
    text-align: center;
}}

.line-items .amount {{
    text-align: right;
    font-family: monospace;
}}

{table_css}

.totals-section {{
    display: flex;
    justify-content: flex-end;
    margin-bottom: 15px;
}}

.totals-table {{
    width: 280px;
    font-size: {fs}pt;
}}

.totals-table td {{
    padding: 4px 8px;
}}

.totals-table td:first-child {{
    text-align: left;
}}

.totals-table td.amount {{
    text-align: right;
    font-family: monospace;
    font-weight: bold;
}}

.totals-table .total-row {{
    background: {p["accent"]};
    color: white;
}}

.amount-words {{
    background: {p["body_bg"]};
    padding: 8px 12px;
    margin-bottom: 15px;
    font-size: {fs - 1}pt;
    border: 1px dashed {p["border"]};
}}

.doc-footer {{
    display: flex;
    justify-content: space-between;
    padding-top: 15px;
    border-top: 1px solid {p["border"]};
    font-size: {fs - 1}pt;
    margin-top: auto;
}}

.footer-left p {{
    margin: 2px 0;
}}

.signature-box {{
    width: 150px;
    height: 60px;
    border-bottom: 1px solid #333;
    text-align: center;
    padding-top: 45px;
    font-size: {fs - 2}pt;
}}
"""
