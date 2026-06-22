"""
playwright_renderer.py
──────────────────────
Production-grade document renderer using Playwright/Chromium for
highest-fidelity HTML/CSS/JavaScript rendering.

Renders full modern CSS (flexbox, grid, animations, web fonts) with
pixel-perfect accuracy. Best for complex layouts but slower than WeasyPrint.

Usage:
    renderer = PlaywrightRenderer(cfg, seed=42)
    image = renderer.render(content_package)
"""

from __future__ import annotations

import random
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image
from pipeline.content_generator import ContentPackage

# Color palettes (same as WeasyPrint for consistency)
PALETTES = [
    {"primary": "#1a237e", "secondary": "#3949ab", "accent": "#c5cae9", "bg": "#f8f9ff"},
    {"primary": "#b71c1c", "secondary": "#e53935", "accent": "#ffcdd2", "bg": "#fff8f8"},
    {"primary": "#1b5e20", "secondary": "#388e3c", "accent": "#c8e6c9", "bg": "#f8fff8"},
    {"primary": "#37474f", "secondary": "#607d8b", "accent": "#eceff1", "bg": "#f9fafb"},
    {"primary": "#4a148c", "secondary": "#7b1fa2", "accent": "#e1bee7", "bg": "#fdf8ff"},
    {"primary": "#e65100", "secondary": "#f4511e", "accent": "#ffe0b2", "bg": "#fff8f0"},
    {"primary": "#006064", "secondary": "#00838f", "accent": "#b2ebf2", "bg": "#f0fdff"},
    {"primary": "#880e4f", "secondary": "#c2185b", "accent": "#fce4ec", "bg": "#fff5f8"},
    {"primary": "#212121", "secondary": "#424242", "accent": "#eeeeee", "bg": "#fafafa"},
    {"primary": "#004d40", "secondary": "#00695c", "accent": "#b2dfdb", "bg": "#f0f8f7"},
]

DOC_TYPE_LABELS = {
    "tax_invoice": "TAX INVOICE",
    "proforma_invoice": "PROFORMA INVOICE",
    "credit_note": "CREDIT NOTE",
    "debit_note": "DEBIT NOTE",
    "receipt_pos": "RECEIPT",
    "receipt_ecommerce": "ORDER RECEIPT",
    "purchase_order": "PURCHASE ORDER",
    "grn": "GOODS RECEIPT NOTE",
    "bank_statement": "BANK STATEMENT",
    "salary_slip": "SALARY SLIP",
    "expense_claim": "EXPENSE CLAIM",
    "delivery_challan": "DELIVERY CHALLAN",
}


class PlaywrightRenderer:
    """
    Renders ContentPackage → PIL.Image using Playwright/Chromium.

    Provides highest-fidelity rendering with full CSS support including:
    - Modern CSS (flexbox, grid, transforms)
    - Web fonts and typography
    - JavaScript execution
    - Pixel-perfect screenshots
    """

    PAGE_W = 1240
    PAGE_H = 1754
    VIEWPORT_SCALE = 2  # For high-DPI rendering

    def __init__(self, cfg: dict[str, Any], seed: int = 0):
        self.cfg = cfg.get("rendering", {})
        self.rng = random.Random(seed)
        self._browser = None
        self._playwright = None
        self._initialized = False

    def _ensure_browser(self) -> None:
        """Lazy-initialize Playwright browser."""
        if self._initialized:
            return

        try:
            from playwright.sync_api import sync_playwright

            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-setuid-sandbox",
                ],
            )
            self._initialized = True
        except ImportError:
            raise ImportError("Playwright is not installed. Install it with:\n  pip install playwright\n  playwright install chromium")
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Playwright: {e}")

    def __del__(self) -> None:
        """Clean up browser resources."""
        if self._browser:
            try:
                self._browser.close()
            except Exception:
                pass
        if self._playwright:
            try:
                self._playwright.stop()
            except Exception:
                pass

    def render(self, pkg: ContentPackage) -> Image.Image:
        """Render ContentPackage to PIL Image using Playwright."""
        self._ensure_browser()

        palette = PALETTES[pkg.template_variant % len(PALETTES)]
        html_content = self._build_html(pkg, palette)
        css_content = self._build_css(palette, pkg.template_variant)

        full_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>{css_content}</style>
        </head>
        <body>{html_content}</body>
        </html>
        """

        # Create a new page context
        context = self._browser.new_context(
            viewport={"width": self.PAGE_W, "height": self.PAGE_H},
            device_scale_factor=self.VIEWPORT_SCALE,
        )
        page = context.new_page()

        try:
            # Set content and wait for render
            page.set_content(full_html, wait_until="networkidle")

            # Take screenshot
            screenshot_bytes = page.screenshot(type="png", full_page=False, clip={"x": 0, "y": 0, "width": self.PAGE_W, "height": self.PAGE_H})

            # Convert to PIL Image
            img = Image.open(BytesIO(screenshot_bytes))

            # Resize if needed (due to device scale factor)
            if img.size != (self.PAGE_W, self.PAGE_H):
                img = img.resize((self.PAGE_W, self.PAGE_H), Image.Resampling.LANCZOS)

            return img.convert("RGB")

        finally:
            page.close()
            context.close()

    def _build_html(self, pkg: ContentPackage, palette: dict) -> str:
        """Build HTML document body."""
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

        line_items_html = self._build_line_items(pkg)
        totals_html = self._build_totals(pkg)
        watermark_html = self._build_watermark(pkg)

        return f"""
        {watermark_html}
        <div class="document">
            <header class="header">
                <div class="logo-area">
                    <div class="logo-box">{vendor_name[:2].upper()}</div>
                    <div class="company-info">
                        <h1>{vendor_name}</h1>
                        <p class="address">{vendor_addr}</p>
                        <p class="tax-info">GSTIN: {vendor_gstin} | PAN: {vendor_pan}</p>
                    </div>
                </div>
                <div class="doc-info">
                    <div class="doc-number"><strong>No:</strong> {doc_no}</div>
                    <div class="doc-date"><strong>Date:</strong> {doc_date}</div>
                </div>
            </header>

            <div class="title-bar">{doc_label}</div>

            <div class="parties">
                <div class="party from">
                    <h3>Bill From</h3>
                    <p><strong>{vendor_name}</strong></p>
                    <p>{vendor_addr}</p>
                    <p>GSTIN: {vendor_gstin}</p>
                </div>
                <div class="party to">
                    <h3>Bill To</h3>
                    <p><strong>{buyer_name}</strong></p>
                    <p>{buyer_addr}</p>
                    <p>GSTIN: {buyer_gstin}</p>
                </div>
            </div>

            {line_items_html}
            {totals_html}

            <footer class="footer">
                <div class="terms">
                    <p>Terms: {pkg.doc_fields.get("payment_terms", "Net 30")}</p>
                    <p>Bank: {pkg.doc_fields.get("bank_name", "")} | A/C: {vendor.get("bank_account", "")}</p>
                </div>
                <div class="signature">
                    <div class="signature-line"></div>
                    <p>Authorised Signatory</p>
                </div>
            </footer>
        </div>
        """

    def _build_line_items(self, pkg: ContentPackage) -> str:
        """Build line items table."""
        items = pkg.line_items
        if not items:
            return ""

        if pkg.doc_type == "bank_statement":
            headers = ["Date", "Description", "Ref", "Debit", "Credit", "Balance"]
            rows = []
            for item in items[:15]:
                rows.append(f"""
                    <tr>
                        <td>{item.get("txn_date", "")}</td>
                        <td class="desc">{item.get("description", "")[:40]}</td>
                        <td>{item.get("ref_number", "")}</td>
                        <td class="amount">{self._fmt(item.get("debit", ""))}</td>
                        <td class="amount">{self._fmt(item.get("credit", ""))}</td>
                        <td class="amount">{self._fmt(item.get("balance", ""))}</td>
                    </tr>
                """)
        elif pkg.doc_type == "salary_slip":
            return self._build_salary_table(pkg)
        else:
            headers = ["#", "Description", "HSN", "Qty", "Unit", "Rate", "Taxable", "GST%", "CGST", "SGST", "IGST", "Total"]
            rows = []
            for i, item in enumerate(items[:12], 1):
                rows.append(f"""
                    <tr>
                        <td>{i}</td>
                        <td class="desc">{item.get("description", "")[:35]}</td>
                        <td>{item.get("hsn_code", item.get("sac", ""))}</td>
                        <td class="num">{item.get("qty", "")}</td>
                        <td>{item.get("unit", "")}</td>
                        <td class="amount">{self._fmt(item.get("unit_price", ""))}</td>
                        <td class="amount">{self._fmt(item.get("taxable_amount", ""))}</td>
                        <td class="num">{item.get("gst_rate", "")}%</td>
                        <td class="amount">{self._fmt(item.get("cgst", ""))}</td>
                        <td class="amount">{self._fmt(item.get("sgst", ""))}</td>
                        <td class="amount">{self._fmt(item.get("igst", ""))}</td>
                        <td class="amount">{self._fmt(item.get("total", ""))}</td>
                    </tr>
                """)

        header_row = "".join(f"<th>{h}</th>" for h in headers)
        rows_html = "\n".join(rows)

        return f"""
        <table class="line-items">
            <thead><tr>{header_row}</tr></thead>
            <tbody>{rows_html}</tbody>
        </table>
        """

    def _build_salary_table(self, pkg: ContentPackage) -> str:
        """Build salary slip earnings/deductions table."""
        f = pkg.doc_fields
        return f"""
        <div class="salary-grid">
            <div class="earnings">
                <h4>Earnings</h4>
                <table>
                    <tr><td>Basic</td><td class="amount">{self._fmt(f.get("basic", 0))}</td></tr>
                    <tr><td>HRA</td><td class="amount">{self._fmt(f.get("hra", 0))}</td></tr>
                    <tr><td>DA</td><td class="amount">{self._fmt(f.get("da", 0))}</td></tr>
                    <tr><td>Special</td><td class="amount">{self._fmt(f.get("special_allowance", 0))}</td></tr>
                    <tr class="total"><td>Gross</td><td class="amount">{self._fmt(f.get("gross_salary", 0))}</td></tr>
                </table>
            </div>
            <div class="deductions">
                <h4>Deductions</h4>
                <table>
                    <tr><td>PF</td><td class="amount">{self._fmt(f.get("pf", 0))}</td></tr>
                    <tr><td>ESI</td><td class="amount">{self._fmt(f.get("esi", 0))}</td></tr>
                    <tr><td>TDS</td><td class="amount">{self._fmt(f.get("tds", 0))}</td></tr>
                    <tr class="total"><td>Total</td><td class="amount">{self._fmt(f.get("total_deductions", 0))}</td></tr>
                </table>
            </div>
        </div>
        <div class="net-pay">
            <strong>Net Pay: {self._fmt(f.get("net_salary", 0))}</strong>
        </div>
        """

    def _build_totals(self, pkg: ContentPackage) -> str:
        """Build totals section."""
        f = pkg.doc_fields
        rows = []

        for key, label in [
            ("subtotal", "Sub Total"),
            ("total_cgst", "CGST"),
            ("total_sgst", "SGST"),
            ("total_igst", "IGST"),
            ("total_tax", "Total Tax"),
            ("discount", "Discount"),
            ("round_off", "Round Off"),
            ("grand_total", "Grand Total"),
            ("advance_paid", "Advance"),
            ("net_payable", "Net Payable"),
        ]:
            if key in f and f[key] not in (None, "", 0, 0.0):
                cls = "total-row" if "Total" in label or "Payable" in label else ""
                rows.append(f'<tr class="{cls}"><td>{label}</td><td class="amount">{self._fmt(f[key])}</td></tr>')

        if not rows:
            return ""

        amount_words = pkg.doc_fields.get("amount_in_words", "")
        words_html = f'<div class="amount-words">{amount_words}</div>' if amount_words else ""

        return f"""
        <div class="totals-section">
            <table class="totals">
                {"".join(rows)}
            </table>
        </div>
        {words_html}
        """

    def _build_watermark(self, pkg: ContentPackage) -> str:
        """Build watermark overlay."""
        status = pkg.doc_fields.get("doc_status", "")
        watermark = None

        if "CANCELLED" in status:
            watermark = "CANCELLED"
        elif "DRAFT" in status or "PROFORMA" in status:
            watermark = "DRAFT"
        elif self.rng.random() < 0.05:
            watermark = self.rng.choice(["ORIGINAL", "COPY", "PAID"])

        if not watermark:
            return ""

        return f'<div class="watermark">{watermark}</div>'

    def _build_css(self, palette: dict, variant: int) -> str:
        """Build CSS styles."""
        fs = 10 + (variant % 4)

        return f"""
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: 'Segoe UI', 'DejaVu Sans', Arial, sans-serif;
            font-size: {fs}pt;
            line-height: 1.4;
            color: #333;
            background: white;
            padding: 20px;
        }}

        .document {{
            max-width: 100%;
            background: white;
        }}

        .watermark {{
            position: fixed;
            top: 45%;
            left: 50%;
            transform: translate(-50%, -50%) rotate(-35deg);
            font-size: 72pt;
            font-weight: bold;
            color: rgba(200, 200, 200, 0.2);
            pointer-events: none;
            z-index: 1000;
        }}

        .header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            background: {palette["primary"]};
            color: white;
            padding: 16px;
            border-radius: 4px;
            margin-bottom: 10px;
        }}

        .logo-area {{
            display: flex;
            align-items: flex-start;
            gap: 12px;
        }}

        .logo-box {{
            width: 52px;
            height: 52px;
            background: {palette["secondary"]};
            border: 2px solid white;
            border-radius: 4px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 18pt;
            font-weight: bold;
        }}

        .company-info h1 {{
            font-size: {fs + 6}pt;
            margin-bottom: 4px;
        }}

        .company-info p {{
            font-size: {fs - 1}pt;
            opacity: 0.9;
            margin: 2px 0;
        }}

        .doc-info {{
            text-align: right;
            font-size: {fs}pt;
        }}

        .title-bar {{
            background: {palette["secondary"]};
            color: white;
            text-align: center;
            padding: 10px;
            font-size: {fs + 4}pt;
            font-weight: bold;
            letter-spacing: 1px;
            margin-bottom: 12px;
        }}

        .parties {{
            display: flex;
            gap: 12px;
            margin-bottom: 15px;
        }}

        .party {{
            flex: 1;
            border: 1px solid {palette["accent"]};
            padding: 12px;
            border-radius: 4px;
        }}

        .party h3 {{
            margin-bottom: 8px;
            padding-bottom: 5px;
            border-bottom: 1px solid {palette["accent"]};
            color: {palette["primary"]};
            font-size: {fs + 1}pt;
        }}

        .party p {{
            margin: 3px 0;
            font-size: {fs - 1}pt;
        }}

        .line-items {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 15px;
            font-size: {fs - 1}pt;
        }}

        .line-items th {{
            background: {palette["primary"]};
            color: white;
            padding: 8px 4px;
            text-align: left;
            font-weight: bold;
        }}

        .line-items td {{
            padding: 6px 4px;
            border-bottom: 1px solid #eee;
        }}

        .line-items tr:nth-child(even) {{
            background: {palette["bg"]};
        }}

        .line-items .desc {{
            max-width: 180px;
        }}

        .line-items .num {{
            text-align: center;
        }}

        .line-items .amount {{
            text-align: right;
            font-family: 'Consolas', monospace;
        }}

        .totals-section {{
            display: flex;
            justify-content: flex-end;
            margin-bottom: 15px;
        }}

        .totals {{
            width: 280px;
            font-size: {fs}pt;
        }}

        .totals td {{
            padding: 5px 8px;
        }}

        .totals td:first-child {{
            text-align: left;
        }}

        .totals .amount {{
            text-align: right;
            font-family: monospace;
            font-weight: bold;
        }}

        .totals .total-row {{
            background: {palette["primary"]};
            color: white;
        }}

        .amount-words {{
            background: {palette["bg"]};
            padding: 10px 14px;
            margin-bottom: 15px;
            font-size: {fs - 1}pt;
            border: 1px dashed {palette["accent"]};
        }}

        .salary-grid {{
            display: flex;
            gap: 15px;
            margin-bottom: 15px;
        }}

        .salary-grid > div {{
            flex: 1;
        }}

        .salary-grid h4 {{
            margin-bottom: 8px;
            color: {palette["primary"]};
        }}

        .salary-grid table {{
            width: 100%;
        }}

        .salary-grid td {{
            padding: 4px 8px;
        }}

        .salary-grid .total {{
            background: {palette["bg"]};
            font-weight: bold;
        }}

        .net-pay {{
            background: {palette["primary"]};
            color: white;
            padding: 12px;
            text-align: center;
            font-size: {fs + 2}pt;
            margin-bottom: 15px;
        }}

        .footer {{
            display: flex;
            justify-content: space-between;
            padding-top: 15px;
            border-top: 1px solid {palette["accent"]};
            font-size: {fs - 1}pt;
        }}

        .terms p {{
            margin: 3px 0;
        }}

        .signature {{
            width: 160px;
            text-align: center;
        }}

        .signature-line {{
            border-bottom: 1px solid #333;
            height: 50px;
            margin-bottom: 5px;
        }}
        """

    def _fmt(self, val) -> str:
        """Format amount value."""
        if val is None or val == "":
            return ""
        try:
            num = float(str(val).replace(",", "").replace("₹", "").strip())
            return f"₹{num:,.2f}"
        except (ValueError, TypeError):
            return str(val)
