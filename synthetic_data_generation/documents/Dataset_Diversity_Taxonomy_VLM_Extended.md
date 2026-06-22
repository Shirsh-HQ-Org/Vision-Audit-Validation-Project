# Dataset Diversity Taxonomy for VLM (Extended)

**200+ Dimensions | 15+ Document Types | 40+ Sub-Variations | 1M+ Target Sample Count**

This document extends and deepens the initial invoice-focused taxonomy to cover the full spectrum of financial and business documents encountered in audit workflows. Every dimension is justified by its contribution to extraction difficulty, cross-document linking ambiguity, or validation complexity — superficial diversity is explicitly excluded.

| ALLOWED TOOLS | EXCLUDED FROM SCOPE |
|---------------|----------------------|
| Crop · Rotate/Deskew · DB Query (ERP/vendor/PO) · Document Retrieval · Deterministic Validation | Anomaly/Fraud Detection · Behavioral Analytics · External APIs (GST/PAN) · OCR Tools · Layout Parsing Tools · Reporting |

---

## PART 1 — Document Type & Genre Diversity

The VLM must operate across a broad ecosystem of financial documents — not just invoices. Each document type brings distinct layout conventions, field semantics, and cross-document linking patterns. Training exclusively on invoices creates a model that fails on receipts, delivery notes, or contracts encountered in real audit workflows.

### Invoice Variants
**HIGH**

Invoices are the primary document class but span a wide design spectrum.

#### Tax Invoice (GST-compliant)
- CGST+SGST breakdown mandatory
- HSN/SAC codes present
- GSTIN of buyer and seller
- Place of Supply field
- Example: B2B invoice with 18% GST split 9+9
- Example: Inter-state invoice with IGST only
- Failure mode: Model sums CGST+SGST as double-tax
- Failure mode: Misidentifies Place of Supply as delivery address
- Generator: Rule-driven: GST rate tables + HSN code DB

#### Proforma / Quotation Invoice
- Marked PROFORMA or FOR APPROVAL
- May lack invoice number
- No payment obligation implied
- Example: Vendor quote PDF with 'Not a Tax Invoice' watermark
- Failure mode: Model treats proforma amount as payable → validation false-pass
- Generator: Template-driven: lifecycle state flag

#### Credit Note / Debit Note
- Negative amounts or explicit credit values
- References original invoice number
- Reason code field (returns, corrections)
- Example: Credit note for goods returned, referencing INV-2024-1043
- Failure mode: Model extracts positive amount ignoring credit sign → over-payment
- Failure mode: Linking to original invoice missed
- Generator: Rule-driven: link to parent invoice record

#### Recurring / Subscription Invoice
- Period field (billing cycle)
- Pro-rated amounts
- Standing order reference
- Example: SaaS invoice for Jan 1-31, partial month 833.33 of 1000/mo
- Failure mode: Model ignores billing period → wrong amount comparison with PO
- Generator: Rule-driven: date range + proration logic

#### Self-Billing Invoice
- Buyer generates invoice on behalf of supplier
- Supplier name prominent but buyer is issuer
- Example: Large retailer self-billing small vendor
- Failure mode: Model swaps buyer/seller roles → incorrect vendor linking
- Generator: Template-driven: role-swap flag

### Receipt Variants
**HIGH**

Receipts differ from invoices: issued after payment, often thermal-printed, frequently short.

#### Point-of-Sale (POS) / Thermal Receipt
- Very narrow width (58mm-80mm)
- Monospace font
- No explicit field labels (values by position)
- Partial or full merchant address
- QR code for e-receipt
- Example: Supermarket receipt 60 chars wide with no column headers
- Example: Petrol bunk receipt
- Failure mode: Model mistakes right-aligned price column for leftmost description
- Failure mode: Narrow layout causes line-wrap misalignment
- Generator: Template-driven: narrow canvas + monospace font

#### E-Commerce Order Receipt
- Multiple shipment groups
- Promo/coupon codes
- Return-window dates
- Item images embedded
- Example: Amazon/Flipkart order receipt with 5 items, coupon 200
- Failure mode: Coupon deduction mislinked to an item rather than order total
- Generator: Rule-driven: e-commerce item catalog + discount table

#### Payment Acknowledgement Receipt
- Issued by receiver of funds
- Shows amount received + mode (NEFT/UPI/cheque)
- May include UTR/transaction ID
- Example: Rent receipt with UTR number
- Failure mode: Model confuses payment date with invoice date → wrong aging calculation
- Generator: Template-driven + payment mode randomisation

#### Petty Cash Voucher / Expense Receipt
- Handwritten or very minimal printed format
- Single line item
- Authorisation signature block
- Example: ₹450 cab receipt, driver signature, date stamp
- Failure mode: Handwritten amount misread
- Failure mode: Authorisation area confused with vendor name
- Generator: Handwriting augmentation + minimal template

### Purchase Order (PO)
**HIGH**

POs are the primary cross-document anchor. Their structural variations directly impact linking fidelity.

#### Standard PO
- PO number as primary key
- Delivery date and terms
- Approved quantity per line
- Example: Multi-line PO with 12 SKUs, delivery by 30 Jan
- Failure mode: Invoice references PO number with formatting mismatch (PO#101 vs 000101)
- Generator: Rule-driven: PO number format library

#### Blanket / Standing PO
- Covers multiple deliveries over a period
- Release-based structure
- No single delivery date
- Example: Annual stationery PO for up to ₹5L with monthly releases
- Failure mode: Model attempts single-invoice match; blanket PO spans many invoices
- Generator: Rule-driven: cumulative release tracking

#### Amended PO
- Version suffix (PO-001-A, PO-001-B)
- Changed quantities or prices
- Superseded line items
- Example: PO amended to reduce qty from 100 to 80 after shortage
- Failure mode: Model links invoice to original PO ignoring amendment → validation flags incorrect
- Generator: Template-driven: delta change record

### Delivery & Logistics Documents
**HIGH**

Goods Receipt Notes, Delivery Challans, and Bills of Lading anchor three-way matching.

#### Goods Receipt Note (GRN) / Delivery Challan
- Received qty may differ from ordered/invoiced
- Partial deliveries
- Inspector signature + date
- Example: GRN showing 90 of 100 ordered units received
- Failure mode: Model misses partial delivery flag → three-way match incorrectly passes
- Generator: Rule-driven: PO quantity ≠ partial delivery ratio

#### E-Way Bill
- 12-digit EWB number
- Vehicle number
- HSN codes + value
- Valid period field
- Example: E-Way Bill for interstate goods movement ₹50,000
- Failure mode: Model fails to link EWB number to invoice → audit gap
- Generator: Rule-driven: EWB number format + GST item codes

#### Airway Bill / Bill of Lading
- International trade documents
- Multiple consignee fields
- Port codes
- Incoterms
- Example: BL with FOB terms, port of loading Chennai
- Failure mode: Model confuses consignor/consignee with invoice buyer/seller
- Generator: Template-driven: international trade terms

### Other Financial Documents

Audit workflows routinely involve bank statements, contracts, and expense claims.

#### Bank Statement
- Debit/credit column layout vs signed-amount layout
- Running balance column
- Bank reference vs narrative description
- Multi-page monthly statements
- Example: HDFC statement with 200 transactions, balance carried forward
- Failure mode: Model sums all entries ignoring debit/credit sign → wrong balance
- Failure mode: Cross-page running balance missed
- Generator: Rule-driven: double-entry transaction generator

#### Expense Claim / Reimbursement Form
- Multiple attached receipts referenced
- Category codes (travel/accommodation/meals)
- Manager approval signature
- Policy compliance fields
- Example: Employee travel claim form with 8 attached receipt references
- Failure mode: Model links claim line items to wrong receipt images
- Generator: Template-driven + receipt attachment simulation

#### Contract/Service Agreement
- Long-form legal text
- Commercial terms embedded (payment schedule)
- Exhibit/Schedule references
- Signature blocks
- Example: Annual AMC contract with quarterly payment schedule
- Failure mode: Model extracts clause-level payment amounts rather than contract total
- Generator: Template-driven: legal clause library

#### Salary Slip/Payroll Document
- Earnings vs deductions structure
- PF/ESI/TDS components
- Net vs gross distinction
- Example: Monthly payslip with 12 earning heads and 5 deduction heads
- Failure mode: Model sums gross instead of net; TDS confused with tax invoice
- Generator: Rule-driven: payroll formula engine

#### Insurance Policy / Premium Notice
- Policy number as key identifier
- Coverage period dates
- Multiple premium components
- Example: Fleet insurance renewal notice with 6 vehicles
- Failure mode: Model misidentifies policy number as invoice number
- Generator: Template-driven

---

## PART 2 — Layout & Structural Diversity (Extended)

Beyond the table/header variations in Version 1, this part adds dimensions specific to multi-column layouts, responsive/digital-native documents, form-based structures, and cross-page continuity — all of which challenge field-region association.

### Multi-Column & Newspaper-Style Layouts

#### Two-Column Document Body
- Vendor details left, billing right
- Line items in left column, tax summary right
- Footer spanning full width after two-column body
- Example: Professional services invoice with left-side item list and right-side payment terms
- Failure mode: Model reads left column then right as one sequential stream → field order corruption
- Generator: Template-driven: column layout flag

#### Sidebar / Marginalia
- Terms and conditions in narrow right margin
- Bank details in vertical sidebar
- Watermark-like text rotated 90°
- Example: Invoice with 'Pay within 30 days' rotated vertically in left margin
- Failure mode: Rotated text misread or ignored; bank IFSC in sidebar missed
- Generator: Template-driven: sidebar position + rotation

### Form-Based & Structured Field Layouts

#### Box-Form / Grid Entry
- Each character in a separate box (government forms)
- Filled with pen/pencil vs typed
- Example: Customs declaration form, GST registration form
- Failure mode: Character-box boundaries confused with table cell separators
- Generator: Template-driven: character-cell grid

#### Checkboxes & Radio Buttons
- Payment mode selected via checkbox
- Document type indicated by tick mark
- Half-filled or ambiguous checkbox state
- Example: Invoice with ☐ NEFT / ☐ RTGS / ☐ Cheque
- Failure mode: Model fails to detect checked state → wrong payment mode extracted
- Generator: Rule-driven: checkbox state randomisation

#### Signature & Stamp Blocks
- Rubber stamp overlapping text
- Wet signature crossing field boundary
- Digital signature box
- Example: PAID stamp over invoice total area
- Failure mode: Stamp obscures amount → extraction failure or misread
- Generator: Augmentation: stamp/signature overlay layer

### Pagination & Multi-Page Continuity

#### Carry-Forward / Continued Tables
- 'Continued from previous page' header
- Running total at page bottom
- Column headers repeated or omitted on page 2+
- Example: 5-page invoice where page 2 has 'Sub-total carried forward: ₹1,20,000'
- Failure mode: Model sums per-page subtotals as independent totals rather than cumulative
- Generator: Rule-driven: multi-page total accumulation

#### Page Number vs Field Number Confusion
- Page '2 of 5' near invoice number
- Item serial numbers that reset per page
- Example: 'Page 1 of 3' printed adjacent to invoice number field
- Failure mode: Model extracts page number as invoice number
- Generator: Template-driven: page number proximity to field

#### Attachments & Annexures
- Annexure A lists items; main document shows total only
- Supporting schedule in separate section
- Example: Main invoice total ₹5L; details in Annexure-I
- Failure mode: Model uses main document total without accessing annexure items → validation incomplete
- Generator: Template-driven: main + annexure document pair

### Digital-Native Document Artifacts

#### Screenshot of Web Invoice / Portal
- Browser chrome visible
- Partial scrolled view
- URL bar containing sensitive IDs
- Dark mode rendering
- Example: Screenshot of Zoho Invoice in dark mode with browser toolbar
- Failure mode: Browser UI elements (back button, URL) misidentified as document fields
- Generator: Augmentation: browser chrome overlay

#### Email Forward Artefacts
- Email thread header above invoice content
- Forwarding banners ('FWD:', '--Original Message--')
- Email signature below document
- Example: Invoice PDF pasted inline in email, visible above email signature
- Failure mode: Email signature extracted as vendor contact details
- Generator: Template-driven: email chrome wrapper

#### Embedded Hyperlinks & QR Codes
- QR code for GST e-invoice verification
- Payment link QR code
- Clickable vendor website URL visible as text
- Example: IRN QR code in e-invoice per GSTN mandate
- Failure mode: QR code region treated as image noise; URL string misread as address field
- Generator: Rule-driven: QR code generator + placement

---

## PART 3 — Capture & Physical Condition (Extended)

This part extends the basic capture-quality dimensions with device-class variation, environmental factors unique to Indian field conditions, and compound physical degradation patterns that are common in audit document collections.

### Device Class & Sensor Diversity

#### Entry-Level Smartphone (Low-end)
- Heavy JPEG compression artifacts
- Fixed-focus blur on near objects
- Narrow dynamic range → clipped whites
- Magenta/green color cast
- Example: Redmi 4A photo of receipt, extreme noise in shadows
- Failure mode: Amount digits lost in compression blocks
- Failure mode: Color cast changes perceived text contrast
- Generator: Augmentation: JPEG quality 20-40, noise, color cast

#### Document Scanner (Flatbed / Sheet-fed)
- Near-perfect geometry but occasional skew on sheet-fed
- Scan lines (horizontal artifacts)
- Bleed-through from reverse side of thin paper
- Example: Thermal receipt scanned; back side barcode bleeds through
- Failure mode: Bleed-through text misidentified as part of front-side fields
- Generator: Augmentation: bleed-through layer at low opacity

#### Overhead Document Camera (Office Kiosk)
- Wide-angle distortion at edges
- Even lighting but shadow from user's hand
- High resolution but slight depth-of-field blur
- Example: Kiosk-scanned A4 invoice with barrel distortion at corners
- Failure mode: Barrel distortion causes alignment errors on corner fields
- Generator: Augmentation: lens distortion transform

#### Fax / Scanned Fax
- Binary (black/white) image only
- Halftone dithering
- Transmission noise lines
- Reduced to 200 DPI or less
- Example: Old vendor fax of invoice; halftone dithering over amounts
- Failure mode: Halftone pattern creates false characters in amount fields
- Generator: Augmentation: halftone + binary threshold + noise lines

### Environmental Capture Conditions
**HIGH**

#### Outdoor/Field Capture
- Strong sunlight causing specular glare on glossy paper
- Wind-caused document flutter blur
- Ground/floor as background surface
- Example: Delivery challan photographed on vehicle bonnet in direct sun
- Failure mode: Specular hotspot wipes out central table area
- Generator: Augmentation: directional glare + specular highlight

#### Warehouse/Godown (Low Light)
- Sodium vapour / fluorescent light color cast (yellow/green)
- Long shadows from racking
- Motion blur from handheld in low light
- Example: GRN photographed under sodium lamp in warehouse
- Failure mode: Yellow cast desaturates red ink stamps; motion blur smears numbers
- Generator: Augmentation: color temperature shift + motion blur

#### Monsoon/Humidity Damage
- Damp paper causing ink spread
- Warped/wavy document surface
- Mold spots on aged documents
- Example: Store invoice from coastal godown with ink spread
- Failure mode: Ink spread merges adjacent digits (8-0 boundary blurs)
- Generator: Augmentation: ink diffusion + surface warp

### Compound Physical Degradation Patterns

#### Crumple + Perspective + Low-Light (Triple Compound)
- Crumpled paper re-flattened → surface normals vary → uneven lighting
- Example: Discarded invoice retrieved and re-photographed for audit
- Failure mode: Each crease creates a local shadow/highlight zone; no single exposure correct
- Generator: Augmentation pipeline: crumple → perspective → adaptive lighting

#### Thermal Paper Fade
- Partial fade (older thermal receipts)
- Heat exposure causing blackening
- Full fade on very old receipts
- Example: 2-year-old petrol receipt, first column almost invisible
- Failure mode: Faded columns produce blank extractions; model may hallucinate values
- Generator: Augmentation: selective fade mask + brightness gradient

#### Inkjet Smear / Wet Print
- Horizontal smear on wet inkjet print
- Vertical smear from handling
- Example: Invoice printed and immediately picked up; ink smears on total row
- Failure mode: Smeared digit string looks like different number
- Generator: Augmentation: directional motion smear on ink regions

---

## PART 4 — Language, Script & Cultural Diversity

India's linguistic diversity means VLMs for audit must handle 22+ scheduled languages, Devanagari/Dravidian/Perso-Arabic scripts, and mixed-language documents simultaneously. This part goes beyond simple multilingual training to address script-level layout effects (right-to-left, vertical stacking), transliteration noise, and culturally-specific numerical and date conventions.

### Script-Level Diversity
**HIGH**

#### Devanagari (Hindi / Marathi / Sanskrit)
- Matras above and below baseline affect line spacing
- Conjunct consonants reduce character width
- Numerals may be Devanagari (१-९) or Arabic
- Example: Marathi invoice with Devanagari totals: १,२३,४५६
- Failure mode: Devanagari numerals misread as Arabic; totals off by orders of magnitude
- Generator: Rule-driven: numeral script selection per locale

#### Dravidian Scripts (Kannada, Tamil, Telugu, Malayalam)
- Large character footprint; dense script per character
- Vowel markers change character visual form
- Many documents fully in script with no English
- Example: Kannada grocery bill with all fields in Kannada script
- Failure mode: Model with weak Kannada training skips entire field regions
- Generator: Template-driven: Kannada/Tamil/Telugu font + locale

#### Perso-Arabic / Urdu Script
- Right-to-left text flow
- Numerals still Arabic (0-9) but text RTL
- Diacritical marks (harakat) may or may not be present
- Example: Urdu-medium supplier invoice from J&K or UP
- Failure mode: RTL text read LTR → field order reversed; amount appears before label
- Generator: Template-driven: RTL layout engine

#### Gujarati / Punjabi (Gurmukhi)
- Gurmukhi has distinctive top-bar (shirorekha) similar to Devanagari
- Gujarati lacks shirorekha → character-boundary detection differs
- Example: Diamond trader invoice fully in Gujarati
- Failure mode: Model confuses Gujarati with Devanagari; field extraction off
- Generator: Template-driven: regional business template

#### Mixed-Script Within Single Field
- Vendor name: English + Tamil in same line
- Amount in English digits, unit in Hindi
- Address in English with area name in local script
- Example: 'Sri Murugan Traders | ஸ்ரீ முருகன் டிரேடர்ஸ்' as dual-script header
- Failure mode: Model extracts only one script's content; duplicate field perceived
- Generator: Rule-driven: bilingual name generator

### Date, Number & Cultural Format Variation

#### Date Format Ambiguity
- DD/MM/YYYY (India standard)
- MM/DD/YYYY (US-style in some software)
- DD-Mon-YYYY (01-Jan-2024)
- Vernacular month names (जनवरी, फरवरी, मार्च)
- Fiscal year notation (FY 2024-25)
- Example: 03/04/2024 — is this 3 April or 4 March?
- Failure mode: Month/day swap causes wrong aging; fiscal year notation parsed as date range
- Generator: Rule-driven: ambiguous date generator with ground-truth label

#### Indian Numbering System
- Lakh/crore separator pattern (1,23,45,678)
- Written amounts: 'Five Lakh Twenty Thousand Only'
- Abbreviated: '5.2L', '1.2Cr'
- Mixed: '₹1,20,000/-'
- Example: Amount in words: 'Rupees One Lakh Twenty Thousand Only'
- Failure mode: '1.2L' parsed as 1.2 (float) not 120000; validation mismatch
- Generator: Rule-driven: amount-to-words engine (Indian locale)

#### Regional Calendar Systems
- Saka calendar (used in some government documents)
- Vikram Samvat (VS) years on some traditional invoices
- Islamic calendar in some regions
- Example: Government document date '12 Chaitra, Saka 1946'
- Failure mode: Non-Gregorian date causes date field extraction failure
- Generator: Rule-driven: calendar conversion library

### Code-Switching & Transliteration

#### Romanised Transliteration of Indian Names
- 'Sharma' vs 'Sarma' vs 'Sharmaa'
- 'Bengaluru' vs 'Bangalore'
- Inconsistent transliteration of the same entity
- Example: Vendor 'Laxmi Traders' in DB vs 'Lakshmi Traders' on invoice
- Failure mode: Fuzzy-match threshold failure → incorrect vendor link
- Generator: Rule-driven: transliteration variant generator

#### English-Hindi Code-Mixed Item Descriptions
- Item: 'Chair (कुर्सी)' or 'Pipe (पाइप)'
- Brand names in English within Hindi sentence
- Example: Line item: 'Stainless Steel बर्तन (Bartan)'
- Failure mode: Model splits item name incorrectly at script boundary
- Generator: Rule-driven: code-mixed description generator

---

## PART 5 — Semantic & Content Variation (Extended)

Semantic variation beyond synonyms and field labels: this part covers knowledge-intensive challenges like regulatory identifier patterns, temporal reasoning across document sets, implicit financial logic, and adversarial/error-injected content that tests the boundary between extraction robustness and hallucination resistance.

### Regulatory Identifier Diversity (India-Specific)

#### GSTIN Format Variations
- Valid: 2-digit state + 10-char PAN + 1-digit entity + 1-char Z + 1-check
- Unregistered vendor: 'URD' or blank GSTIN
- Composition dealer indicator
- OCR confusion: 0/O, 1/I in GSTIN string
- Example: 29AABCU9603R1ZX vs 29AABCU9603RIZX (1 vs I confusion)
- Failure mode: Invalid GSTIN passes extraction; downstream validation tool gets wrong checksum
- Generator: Rule-driven: GSTIN generator with controlled error injection

#### HSN/SAC Code Representation
- 2-digit to 8-digit HSN codes (level of specificity varies)
- SAC codes for services (starts with 99)
- HSN description in lieu of code
- Example: HSN 8471 (computers) vs 84714910 (laptops, 8-digit)
- Failure mode: 4-digit vs 8-digit HSN causes GST rate mismatch in validation
- Generator: Rule-driven: HSN code tree sampling

#### PAN/TAN in Documents
- PAN of supplier on invoice
- TAN of buyer on TDS certificates
- Partial masking: XXXXX1234X (redacted PAN)
- PAN in non-standard positions
- Example: 'Company PAN: AABCU9603R' at invoice footer
- Failure mode: Masked PAN extracted as valid PAN → DB lookup fails
- Generator: Rule-driven: PAN generator + partial masking variants

#### IRN/e-Invoice Reference Number
- 64-character IRN (hash)
- QR code encoding IRN
- Acknowledgement number (ACK No) alongside IRN
- Timestamp of GSTN acknowledgement
- Example: e-Invoice with IRN + ACK No + ACK Date in header block
- Failure mode: Model confuses IRN (64 chars) with invoice number → linking failure
- Generator: Rule-driven: IRN hash generator

### Temporal & Lifecycle Reasoning

#### Date Field Role Proliferation
- Invoice date, supply date, due date, payment date, GRN date, PO date — all may appear
- Due date computed vs explicit
- Grace period language ('net 30', 'within 7 working days')
- Example: Invoice with: Invoice Date 01/01, Supply Date 28/12, Due Date 31/01, Last Payment 15/01
- Failure mode: Wrong date used for aging calculation; 'supply date' used instead of 'invoice date'
- Generator: Rule-driven: date field role assignment engine

#### Backdated & Forward-Dated Documents
- Invoice dated before PO date (impossible in normal flow)
- Future-dated invoices (common for rent)
- Year-end manipulation (Dec invoice with Jan service)
- Example: Invoice dated 28 March for services to be rendered in April
- Failure mode: Validation tool must flag date-logic violations; model must extract accurately regardless
- Generator: Rule-driven: controlled date anomaly injection

#### Document Age & Retention Period
- 5-7 year old archived documents
- Faded ink / yellowed paper
- Original date partially obscured by age
- Example: 2018 purchase invoice for depreciation audit, ink partially faded
- Failure mode: Old document style conventions (pre-GST format) differ from current
- Generator: Augmentation: yellowing + fade + pre-GST template

### Implicit Financial Logic Chains

#### Tax Inclusive vs Exclusive Ambiguity
- Price includes GST vs GST extra
- Price column with no label
- Total = subtotal + tax vs total = tax-inclusive price
- Example: MRP ₹118 inclusive of 18% GST; base price must be back-calculated
- Failure mode: Model extracts ₹118 as taxable base → tax calculation doubles actual tax
- Generator: Rule-driven: tax-inclusive flag with MRP back-calculation

#### Cascading Discount Chains
- Trade discount → cash discount → scheme discount applied sequentially
- Each discount on different base
- Discount expressed as % vs absolute
- Example: List ₹1000 → 10% trade → 5% on net = ₹855 (not ₹850)
- Failure mode: Model applies discounts additively (15%) not sequentially → wrong base
- Generator: Rule-driven: multi-stage discount engine

#### Advance Adjustment & TDS Deduction
- Advance payment already received shown as deduction
- TDS (1/2/10%) deducted from gross → net payable
- Both advance and TDS in same invoice
- Example: Invoice ₹1L; advance ₹20K; TDS 1% ₹1K; net due ₹79K
- Failure mode: Model extracts gross amount not net payable → DB comparison fails
- Generator: Rule-driven: advance + TDS deduction engine

#### Split Invoice / Partial Billing
- Partial billing against one PO line
- Milestone-based billing (30% mobilisation, 40% delivery, 30% acceptance)
- Example: Invoice 1 of 3: 30% advance billing on annual AMC contract
- Failure mode: Model doesn't recognise '1 of 3' tag → validates as full amount vs full PO
- Generator: Rule-driven: milestone billing engine

### Error-Injected & Adversarial Content

#### Intentional Typographic Errors in Key Fields
- Transposed digits in invoice number (INV-1243 vs INV-1234)
- One-char difference in GSTIN
- Vendor name missing one character
- Example: 'Sharma Traders' vs 'Sharme Traders' - OCR vs genuine typo
- Failure mode: Model must extract as-written; validation layer catches the error (not extraction)
- Generator: Rule-driven: controlled typo injector

#### Conflicting Field Values Within Document
- Header total ≠ footer total
- Amount in words ≠ amount in figures
- Tax rate column ≠ computed tax amount
- Example: 'Total: ₹1,02,000' but 'Amount in words: One Lakh Only (₹1,00,000)'
- Failure mode: Model must extract both values faithfully; validation tool flags discrepancy
- Generator: Rule-driven: controlled mismatch injector

#### Invisible / Hidden Text (Digital Documents)
- White text on white background in PDF layers
- Text behind image layer
- Metadata-only fields not rendered visually
- Example: PDF invoice where actual amount is in hidden layer, visible amount is different
- Failure mode: Model sees only rendered image → misses hidden content → audit gap
- Generator: Template-driven: PDF layer manipulation

---

## PART 6 — Cross-Document Linking (Extended)

Three-way matching (Invoice ↔ PO ↔ GRN) is the core audit task. This part extends Version 1's linking dimensions with multi-hop relationships, temporal ordering constraints, partial-match scenarios, and database record quality variation.

### Multi-Hop Document Chains
**HIGH**

#### Invoice → Credit Note → Replacement Invoice Chain
- Credit note references original; replacement references credit note
- Chain spans 3+ documents
- Circular references possible in error
- Example: INV-100 → CN-10 (partial credit) → INV-101 (revised balance)
- Failure mode: Model links INV-101 to original PO but misses CN-10 offset → over-payment
- Generator: Rule-driven: document chain graph generator

#### PO → Split Deliveries → Multiple Invoices → One Payment
- Single PO fulfilled across 4 deliveries over 2 months
- Each delivery has its own GRN and invoice
- Single consolidated payment covers all
- Example: PO for 1000 units; 4 GRNs of 250 each; 4 invoices; 1 payment advice
- Failure mode: Model treats each invoice independently; misses cumulative PO fulfilment tracking
- Generator: Rule-driven: split delivery scheduler

#### Contract → SOW → PO → Invoice Chain
- Master contract defines terms; SOW defines scope; PO releases budget; invoice bills it
- Example: IT services: MSA → SOW-2024-03 → PO-IT-045 → Monthly INVs
- Failure mode: Invoice links to PO but not to MSA rate card → rate validation incomplete
- Generator: Template-driven: service engagement document tree

### Identifier Normalisation Challenges
**HIGH**

#### Cross-System ID Mapping
- Vendor's invoice number vs buyer's internal AP reference
- PO number in buyer system vs confirmation number in supplier system
- ERP-assigned ID vs document ID
- Example: Invoice shows 'Our Ref: INV-500'; buyer's PO says 'Your PO: 2024-AP-1099'
- Failure mode: Model links on vendor's reference; DB stores buyer's reference → no match
- Generator: Rule-driven: dual-ID cross-reference table

#### Version / Amendment Suffix Patterns
- PO-001-A, PO-001-B, PO-001-Rev2
- Invoice v1/v2 same number different amount
- No version indicator — only date differentiation
- Example: Two records for PO-045 in DB: one original, one amended
- Failure mode: Model links to original PO, misses amendment → price validation wrong
- Generator: Rule-driven: version suffix library

#### Abbreviated vs Full Identifiers
- 'PO 1234' vs 'PO No. 0001234' vs '1234/2024-25'
- Fiscal year suffix variants
- Leading zeros dropped
- Example: 'Our PO: 1234' on invoice; DB stores '0001234/FY24-25'
- Failure mode: Exact-match DB query returns null; model must normalise before query
- Generator: Rule-driven: ID normalisation noise injector

### Weak & Probabilistic Linking Signals

#### Amount-Only Linking (No Reference Number)
- Small vendors don't quote PO numbers
- Link only via vendor + amount + approximate date
- Multiple POs for same vendor with same value
- Example: Invoice ₹45,000 from Vendor XYZ; 3 open POs of ₹45,000 in DB
- Failure mode: Ambiguous link — model picks first match; wrong PO linked
- Generator: Rule-driven: ambiguous multi-PO scenario generator

#### Description-Based Linking
- Item description on invoice must semantically match PO item description
- Synonyms, abbreviations, brand names vs generic names
- Example: Invoice: 'HP LaserJet M404'; PO: 'Laser Printer, monochrome'
- Failure mode: Exact-match fails; semantic match needed; model must propose match with confidence
- Generator: Rule-driven: item description synonym generator

#### Temporal Linking Constraints
- Invoice date must be after PO date and on/after GRN date
- Service invoices may precede GRN (no goods)
- Retro-invoicing for services already rendered
- Example: Invoice dated 15 Jan; GRN dated 20 Jan; service period 1-14 Jan
- Failure mode: Strict date-order validation incorrectly fails legitimate service invoice
- Generator: Rule-driven: date-ordering constraint engine

---

## PART 7 — Industry & Domain Specialisation (Extended)

Industry-specific field presence, terminology, and regulatory requirements are the primary drivers of domain variation. This part adds Construction, Education, Agriculture, and Government/Public Sector to the Version 1 industries, with emphasis on India-specific regulatory and business formats unique to each sector.

### Construction & Real Estate

#### Running Account (RA) Bills
- Cumulative billed to date vs current bill
- Retention amount withheld %
- Variation order references
- Example: RA Bill #3: Cumulative ₹45L; billed last time ₹30L; this bill ₹15L; retention 5%
- Failure mode: Model extracts current bill amount as total contract value
- Generator: Rule-driven: RA bill progression engine

#### Work Order / Labour Contract Invoice
- Labour charges separate from material
- EPF/ESI compliance fields
- Subcontractor details
- Example: Civil work invoice: Labour ₹50K + Material ₹30K; EPF @ 12% on labour
- Failure mode: Labour and material amounts merged → EPF calculation wrong
- Generator: Rule-driven: work order billing calculator

### Healthcare & Pharmaceuticals

#### Hospital Bill (Inpatient / Outpatient)
- Per-day room charges
- Procedure codes (ICD-10/CPT)
- Insurance pre-auth number
- Co-pay / deductible fields
- Example: 5-day IPD bill: Room 5x ₹3000 + Procedures ₹45000 + Pharmacy ₹8000
- Failure mode: Per-day charges summed incorrectly if table has date column
- Generator: Rule-driven: hospital billing engine

#### Pharma Distributor Invoice
- Drug license number (DL No.) mandatory
- Batch number + expiry date per item
- Schedule H/H1/X drug flags
- MRP vs PTR vs PTS pricing
- Example: 10 drug items each with batch no., expiry date, schedule code, MRP
- Failure mode: Batch number confused with invoice number; expiry date confused with invoice date
- Generator: Rule-driven: pharma item catalog + batch generator

### Agriculture & Agri-Processing

#### Mandi (APMC) Invoice / Bill
- Lot number and weightment slip reference
- Commission (arthiya) charge
- Cess and market fee
- Farmer vs trader as seller
- Example: Wheat lot invoice from APMC Amritsar: 200 qtl @ ₹2100 + 2.5% mandi fee
- Failure mode: Commission charged not recognised as deduction from farmer's net
- Generator: Template-driven: APMC invoice format

#### Agri-Input Invoice (Seeds/Fertiliser/Pesticide)
- Batch / lot number regulatory requirement
- Exempted from GST (most agri produce)
- State-specific subsidy fields
- Example: Fertiliser invoice with nil GST, govt subsidy deduction line
- Failure mode: NIL GST misread as missing GST; subsidy deduction missed in total calc
- Generator: Rule-driven: agri-input template

### Government & Public Sector

#### Government Purchase Order (GeM / DGS&D)
- GeM order ID format (GeM-2024-B-XXXXXX)
- Ministry/department budget head code
- Consignee vs Paying Authority distinction
- Example: GeM order from Ministry of Education with consignee in Delhi, payer in Mumbai
- Failure mode: Model confuses consignee address with billing address
- Generator: Template-driven: GeM PO format

#### Works Contract / PWD Bill
- Measurement book (MB) reference
- Schedule of rates (SOR) line items
- Earnest money / security deposit deductions
- Example: PWD road work bill with MB No. 42, item rates from 2023-24 SOR
- Failure mode: SOR item codes not found in general item DB; model must extract as-is
- Generator: Template-driven: PWD bill format

#### Government Grant / Subsidy Disbursement Voucher
- Beneficiary account details
- Scheme code and component
- Aadhaar-linked payment
- Example: PM-KISAN disbursement order with beneficiary Aadhaar (masked)
- Failure mode: Masked Aadhaar extracted as full; scheme code confused with invoice number
- Generator: Rule-driven: govt disbursement template

### Education

#### Fee Receipt / Tuition Invoice
- Academic year field
- Fee components (tuition/hostel/transport)
- Student ID as key identifier
- Installment indicator
- Example: Semester 1 fee receipt: Tuition ₹45K + Hostel ₹30K; Student ID 2024MBA042
- Failure mode: Student ID confused with receipt number
- Generator: Template-driven: education fee structure

---

## PART 8 — Tool-Calling & System Interaction Diversity

This part is entirely new: it covers diversity in how the VLM interacts with the four allowed tools (Crop, Rotate/Deskew, DB Query, Document Retrieval, Deterministic Validation). Each dimension creates different tool-call sequences, argument formats, and result-handling challenges that must be covered in training data.

### Crop Tool Usage Scenarios

#### Multi-Document Frame Segmentation
- 2 invoices on flat surface → crop each individually
- Invoice + GRN in same photo → crop to get invoice only
- Partial document visible → crop to maximise visible area
- Example: Photo contains Invoice (top-left) + Delivery Note (bottom-right)
- Failure mode: Wrong crop coordinates → includes content from other document
- Generator: Rule-driven: multi-doc layout + crop coordinate ground truth

#### Crop for Table Region Isolation
- Crop to line-item table before detailed extraction
- Crop to total section for validation focus
- Example: Model crops to rows 5-18 of table before extracting line items
- Failure mode: Over-tight crop clips table borders → column alignment ambiguous
- Generator: Rule-driven: table bounding box ground truth

### Rotate / Deskew Tool Usage Scenarios

#### Upside-Down Documents
- Full 180° rotation required
- Partial upside-down (second page rotated)
- Landscape document that needs 90° rotation
- Example: Scanned PO where page 2 is upside-down
- Failure mode: Model attempts extraction without rotation → all fields wrong
- Generator: Augmentation: random 90/180/270° rotation flag

#### Skew Angle Estimation
- Small skew (1-3°) from slight mis-alignment
- Large skew (10-20°) from handheld capture
- Trapezoidal perspective distortion (not pure rotation)
- Example: Phone photo at 15° angle; text lines converge toward vanishing point
- Failure mode: Rotation tool called with wrong angle → residual skew persists
- Generator: Augmentation: parametric skew + perspective transform

### DB Query Tool Interaction Diversity
**HIGH**

#### Query Construction from Ambiguous Extracted Fields
- Query by exact vendor name vs fuzzy name
- Query by normalised invoice number vs raw string
- Query by GSTIN vs name when both present
- Example: Extracted vendor: 'Sharma & Sons Ltd'; DB needs: 'Sharma and Sons Limited'
- Failure mode: Exact-match query returns null; model must retry with normalised form
- Generator: Rule-driven: query normalisation failure scenarios

#### Multi-Table Query Chaining
- First query vendor table → get vendor ID → query PO table by vendor ID
- Query item master for HSN → query GST rate table by HSN
- Example: Get vendor GSTIN from vendor table; then validate against invoice GSTIN
- Failure mode: Model skips intermediate query → tries to validate without full context
- Generator: Rule-driven: query dependency graph

#### DB Query with No Result / Null Response
- New vendor not in DB
- PO number not found (possible typo)
- Item code discontinued
- Example: Vendor GSTIN query returns 0 results — new vendor scenario
- Failure mode: Model hallucinates a DB result rather than flagging 'not found'
- Generator: Rule-driven: null-result injection with expected behaviour label

### Deterministic Validation Tool Diversity

#### Arithmetic Validation with Complex Structures
- Multi-rate GST: some items 5%, some 18%, some exempt
- Discount applied before tax on some lines, after on others
- Rounding conventions (round-off line item)
- Example: Invoice with 3 GST slabs; round-off ₹0.12 shown as line item
- Failure mode: Validation tool called with wrong tax base → false fail
- Generator: Rule-driven: multi-slab GST calculator

#### Three-Way Match Validation
- Exact quantity match (GRN qty = PO qty = Invoice qty)
- GRN under-delivery (90 of 100)
- Price tolerance (±2% acceptable)
- PO unit vs invoice unit mismatch (kg vs g)
- Example: GRN: 90 units; Invoice: 90 units; PO: 100 units (partial delivery — should PASS)
- Failure mode: Validation incorrectly fails because model compares against original PO qty not delivery qty
- Generator: Rule-driven: three-way match scenario matrix

#### Policy Rule Validation
- Payment terms compliance (30-day standard; 90-day for MSME)
- Mandatory field presence per document type
- Spending limit per category
- Dual-approval threshold checks
- Example: Invoice >₹1L requires two approvals; validation checks approval field presence
- Failure mode: Approval field present but blank; model extracts blank as 'approved'
- Generator: Rule-driven: policy rule library

---

## PART 9 — Dataset Generation Strategy & Anti-Patterns

This part consolidates implementation guidance: parameterisation strategy for each dimension, balancing methodology for 1M+ samples, anti-patterns to avoid, and interaction-weighted sampling for high-impact compound scenarios.

### Parameterisation Strategy

#### Randomised (Continuous Parameters)
- Skew angle: Uniform[-20°, 20°]
- Blur sigma: LogNormal(0, 0.5)
- JPEG quality: Uniform[25, 95]
- Font size: Uniform[7, 14]pt
- Example: Each sample draws independently from these distributions
- Failure mode: Anti-pattern: clamping to discrete levels (only 0°/5°/10°) → model learns discrete artifacts
- Generator: Continuous random sampling

#### Template-Driven (Categorical Parameters)
- Document type: stratified sample from 15 types
- Industry: stratified per target distribution
- Language: conditional on industry/region
- Layout template: sampled from 500+ base templates
- Example: 10% of samples from healthcare; 20% from retail; 15% from construction
- Failure mode: Anti-pattern: uniform sampling → over-represents simple invoice, under-represents complex docs
- Generator: Stratified categorical sampler

#### Rule-Driven (Semantically Constrained)
- GSTIN checksum must be valid unless error-injection flag set
- Invoice total = sum of line items ± round-off
- Date ordering: GRN ≥ PO date; Invoice ≥ GRN date (with exceptions)
- Example: All amounts and tax calculations validated by rule engine before image render
- Failure mode: Anti-pattern: random field values without constraint → impossible invoices (negative tax, future PO for past invoice)
- Generator: Constraint satisfaction engine

### Compound Scenario Sampling

#### High-Impact Compound Scenarios (Must Oversample)
- Low-light + crumple + handwritten correction: ~2% of dataset
- Multi-language + complex table + partial page: ~3%
- Credit note chain + amended PO + null DB record: ~1%
- Thermal receipt + fade + narrow layout: ~2%
- e-Invoice + IRN + GSTIN OCR confusion: ~3%
- Example: Explicitly schedule these compound scenarios as named scenario classes
- Failure mode: If not oversampled, rare compounds appear <10 times in 1M samples — insufficient for learning
- Generator: Scenario class scheduler + weight table

#### Interaction Matrix for Visual + Semantic Compounds
- Visual factor (capture quality) x Semantic factor (field ambiguity) grid
- 16 quadrants: easy-visual/easy-semantic to hard-visual/hard-semantic
- Target: 5% in hardest quadrant
- Example: Hard-visual (low-light, crumpled) + Hard-semantic (credit note, TDS deduction)
- Failure mode: Without explicit grid, most samples fall in easy-visual/easy-semantic → poor edge-case coverage
- Generator: Difficulty grid sampler

### Avoiding Fake Diversity (Anti-Pattern Catalogue)

#### Font-Only Variation (Superficial)
- Changing only font face without semantic or structural change
- 100 different fonts on same template = 100 very similar samples
- Example: Invoice template with only font changed across samples
- Failure mode: Model trains to be font-invariant but gains no new reasoning capability
- Generator: EXCLUDE: do not generate font-only batches

#### Random Colour Changes (Useless)
- Random header background colour on otherwise identical template
- Colour variation with no impact on text contrast
- Example: Green header vs blue header on same invoice
- Failure mode: No impact on extraction or linking; wastes sample budget
- Generator: EXCLUDE: colour variation must co-occur with contrast change

#### Floating / Impossible Layouts
- Randomly positioning fields without business logic
- Amount field appearing before description without reason
- Example: Template with random field positions that no real invoice would have
- Failure mode: Model learns no real layout priors; hallucination risk increases
- Generator: EXCLUDE: all layouts must have a plausible real-world counterpart

#### Over-Augmented Images
- Applying 10+ augmentations simultaneously creating unrecognisable images
- Noise so extreme that no human could read the document
- Example: Heavy blur + heavy noise + extreme rotation + heavy JPEG compression
- Failure mode: Ground truth becomes meaningless; model learns to predict on unreadable images
- Generator: CONSTRAINT: maximum augmentation difficulty = human-readable threshold

### Ground Truth Labelling Strategy
**HIGH**

#### Confidence-Graded Ground Truth
- Label: CERTAIN (field clearly readable)
- Label: AMBIGUOUS (two plausible values)
- Label: ABSENT (field not present)
- Label: CORRUPT (field present but unreadable)
- Example: Crumpled + faded amount → label as CORRUPT; model should output 'unreadable'
- Failure mode: Binary present/absent labels don't capture degrees of difficulty → model over-confidently extracts corrupted fields
- Generator: Rule-driven: confidence grader based on augmentation parameters

#### Linking Ground Truth with Ambiguity Flags
- CERTAIN LINK: explicit PO number matches exactly
- PROBABLE LINK: vendor + amount matches one PO (no reference)
- AMBIGUOUS: multiple equal-probability links
- NO LINK: no matching record
- Example: Label AMBIGUOUS when 3 open POs of same amount from same vendor
- Failure mode: Binary match/no-match labels miss the ambiguous case → model forced into wrong binary output
- Generator: Rule-driven: link confidence scorer

#### Validation Result Labels with Reason Codes
- PASS
- FAIL:AMOUNT_MISMATCH
- FAIL:DATE_LOGIC
- FAIL:MISSING_FIELD
- FAIL:TAX_CALCULATION
- WARN:DUPLICATE_CANDIDATE
- Example: Invoice amount ≠ PO amount → FAIL:AMOUNT_MISMATCH with delta value
- Failure mode: Binary PASS/FAIL labels don't teach the model which validation check failed
- Generator: Rule-driven: multi-reason validation engine

---

## PART 10 — Dimension Interaction & Compound Scenario Guide

Compound scenarios arise when two or more dimensions co-occur. The difficulty of a sample is not additive but multiplicative — a moderately hard visual condition combined with a moderately hard semantic challenge produces a disproportionately hard sample. The following table identifies the highest-impact pairings and their expected failure modes.

| Compound Scenario | Dim A | Dim B | Impact | Primary Failure |
|-------------------|-------|-------|--------|-----------------|
| Thermal Fade + Narrow Layout | Visual | Layout | HIGH | Amount digits fade precisely where narrow columns compress them; no redundant signal |
| Low-Light + Handwritten Correction | Capture | Human Artefact | HIGH | Both reduce legibility independently; combined = near-zero extraction confidence |
| Multi-Script + Complex Table | Language | Structure | HIGH | Column header in English; cell values in Tamil; model must switch script per cell |
| Credit Note + Amended PO + Null DB | Doc Type | Cross-Doc Linking | CRITICAL | Three simultaneous linking failures; highest audit risk |
| Perspective Distortion + PAID Stamp | Capture | Branding/Artefact | HIGH | Stamp position shifts due to perspective; may occlude different field depending on angle |
| IRN + GSTIN OCR Confusion + DB Stale | Semantic | DB Quality | HIGH | IRN has O/0 confusion; DB has old GSTIN; both linking signals fail simultaneously |
| Blanket PO + Split Delivery + Amount-Only Link | Doc Type | Linking | CRITICAL | No explicit PO reference; multiple open deliveries; amount alone is ambiguous |
| Backdated Invoice + Draft Status + Missing Field | Temporal | Lifecycle | HIGH | Multiple validation rules triggered simultaneously; risk of false PASS |
| Multi-Currency + Indian Numbering + Missing Symbol | Numeric | Language | HIGH | '1,20,000' without ₹ symbol in USD-context document; normalization impossible without context |
| Multi-Doc Frame + Rotated + Overlapping | Layout | Capture | HIGH | Crop + Rotate must both be called correctly in sequence; wrong order breaks extraction |
| Subsidy Deduction + TDS + Advance + Round-off | Arithmetic | Domain | CRITICAL | Four simultaneous deduction types; any missed layer causes wrong net payable |
| Mandi Bill + Vernacular Script + Non-Gregorian Date | Domain | Language | MEDIUM | Three India-specific challenges combined; rare but important for completeness |

---

## APPENDIX — Master Dimension Index (Priority Summary)

| Part | Dimension | Sub-Dimension | Priority |
|------|-----------|---------------|----------|
| PART 1 | Invoice Variants | Tax Invoice (GST-compliant) | HIGH |
| PART 1 | Invoice Variants | Proforma / Quotation Invoice | HIGH |
| PART 1 | Invoice Variants | Credit Note / Debit Note | HIGH |
| PART 1 | Invoice Variants | Recurring / Subscription Invoice | MEDIUM |
| PART 1 | Invoice Variants | Self-Billing Invoice | MEDIUM |
| PART 1 | Receipt Variants | Point-of-Sale (POS) / Thermal Receipt | HIGH |
| PART 1 | Receipt Variants | E-Commerce Order Receipt | HIGH |
| PART 1 | Receipt Variants | Payment Acknowledgement Receipt | MEDIUM |
| PART 1 | Receipt Variants | Petty Cash Voucher / Expense Receipt | MEDIUM |
| PART 1 | Purchase Order (PO) | Standard PO | HIGH |
| PART 1 | Purchase Order (PO) | Blanket / Standing PO | HIGH |
| PART 1 | Purchase Order (PO) | Amended PO | HIGH |
| PART 1 | Delivery & Logistics Documents | Goods Receipt Note (GRN) / Delivery Challan | HIGH |
| PART 1 | Delivery & Logistics Documents | E-Way Bill | MEDIUM |
| PART 1 | Delivery & Logistics Documents | Airway Bill / Bill of Lading | MEDIUM |
| PART 1 | Other Financial Documents | Bank Statement | HIGH |
| PART 1 | Other Financial Documents | Expense Claim / Reimbursement Form | HIGH |
| PART 1 | Other Financial Documents | Contract / Service Agreement | MEDIUM |
| PART 1 | Other Financial Documents | Salary Slip / Payroll Document | MEDIUM |
| PART 1 | Other Financial Documents | Insurance Policy / Premium Notice | LOW |
| PART 2 | Multi-Column & Newspaper-Style Layouts | Two-Column Document Body | HIGH |
| PART 2 | Multi-Column & Newspaper-Style Layouts | Sidebar / Marginalia | MEDIUM |
| PART 2 | Form-Based & Structured Field Layouts | Box-Form / Grid Entry | HIGH |
| PART 2 | Form-Based & Structured Field Layouts | Checkboxes & Radio Buttons | MEDIUM |
| PART 2 | Form-Based & Structured Field Layouts | Signature & Stamp Blocks | HIGH |
| PART 2 | Pagination & Multi-Page Continuity | Carry-Forward / Continued Tables | HIGH |
| PART 2 | Pagination & Multi-Page Continuity | Page Number vs Field Number Confusion | MEDIUM |
| PART 2 | Pagination & Multi-Page Continuity | Attachments & Annexures | HIGH |
| PART 2 | Digital-Native Document Artifacts | Screenshot of Web Invoice / Portal | MEDIUM |
| PART 2 | Digital-Native Document Artifacts | Email Forward Artefacts | MEDIUM |
| PART 2 | Digital-Native Document Artifacts | Embedded Hyperlinks & QR Codes | LOW |
| PART 3 | Device Class & Sensor Diversity | Entry-Level Smartphone (Low-end) | HIGH |
| PART 3 | Device Class & Sensor Diversity | Document Scanner (Flatbed / Sheet-fed) | HIGH |
| PART 3 | Device Class & Sensor Diversity | Overhead Document Camera (Office Kiosk) | MEDIUM |
| PART 3 | Device Class & Sensor Diversity | Fax / Scanned Fax | MEDIUM |
| PART 3 | Environmental Capture Conditions | Outdoor / Field Capture | HIGH |
| PART 3 | Environmental Capture Conditions | Warehouse / Godown (Low Light) | HIGH |
| PART 3 | Environmental Capture Conditions | Monsoon / Humidity Damage | MEDIUM |
| PART 3 | Compound Physical Degradation Patterns | Crumple + Perspective + Low-Light (Triple Compound) | HIGH |
| PART 3 | Compound Physical Degradation Patterns | Thermal Paper Fade | HIGH |
| PART 3 | Compound Physical Degradation Patterns | Inkjet Smear / Wet Print | MEDIUM |
| PART 4 | Script-Level Diversity | Devanagari (Hindi / Marathi / Sanskrit) | HIGH |
| PART 4 | Script-Level Diversity | Dravidian Scripts (Kannada, Tamil, Telugu, Malayalam) | HIGH |
| PART 4 | Script-Level Diversity | Perso-Arabic / Urdu Script | MEDIUM |
| PART 4 | Script-Level Diversity | Gujarati / Punjabi (Gurmukhi) | MEDIUM |
| PART 4 | Script-Level Diversity | Mixed-Script Within Single Field | HIGH |
| PART 4 | Date, Number & Cultural Format Variation | Date Format Ambiguity | HIGH |
| PART 4 | Date, Number & Cultural Format Variation | Indian Numbering System | HIGH |
| PART 4 | Date, Number & Cultural Format Variation | Regional Calendar Systems | LOW |
| PART 4 | Code-Switching & Transliteration | Romanised Transliteration of Indian Names | HIGH |
| PART 4 | Code-Switching & Transliteration | English-Hindi Code-Mixed Item Descriptions | MEDIUM |
| PART 5 | Regulatory Identifier Diversity (India-Specific) | GSTIN Format Variations | HIGH |
| PART 5 | Regulatory Identifier Diversity (India-Specific) | HSN / SAC Code Representation | HIGH |
| PART 5 | Regulatory Identifier Diversity (India-Specific) | PAN / TAN in Documents | HIGH |
| PART 5 | Regulatory Identifier Diversity (India-Specific) | IRN / e-Invoice Reference Number | HIGH |
| PART 5 | Temporal & Lifecycle Reasoning | Date Field Role Proliferation | HIGH |
| PART 5 | Temporal & Lifecycle Reasoning | Backdated & Forward-Dated Documents | HIGH |
| PART 5 | Temporal & Lifecycle Reasoning | Document Age & Retention Period | MEDIUM |
| PART 5 | Implicit Financial Logic Chains | Tax Inclusive vs Exclusive Ambiguity | HIGH |
| PART 5 | Implicit Financial Logic Chains | Cascading Discount Chains | HIGH |
| PART 5 | Implicit Financial Logic Chains | Advance Adjustment & TDS Deduction | HIGH |
| PART 5 | Implicit Financial Logic Chains | Split Invoice / Partial Billing | HIGH |
| PART 5 | Error-Injected & Adversarial Content | Intentional Typographic Errors in Key Fields | HIGH |
| PART 5 | Error-Injected & Adversarial Content | Conflicting Field Values Within Document | HIGH |
| PART 5 | Error-Injected & Adversarial Content | Invisible / Hidden Text (Digital Documents) | MEDIUM |
| PART 6 | Multi-Hop Document Chains | Invoice → Credit Note → Replacement Invoice Chain | HIGH |
| PART 6 | Multi-Hop Document Chains | PO → Split Deliveries → Multiple Invoices → One Payment | HIGH |
| PART 6 | Multi-Hop Document Chains | Contract → SOW → PO → Invoice Chain | HIGH |
| PART 6 | Identifier Normalisation Challenges | Cross-System ID Mapping | HIGH |
| PART 6 | Identifier Normalisation Challenges | Version / Amendment Suffix Patterns | HIGH |
| PART 6 | Identifier Normalisation Challenges | Abbreviated vs Full Identifiers | HIGH |
| PART 6 | Weak & Probabilistic Linking Signals | Amount-Only Linking (No Reference Number) | HIGH |
| PART 6 | Weak & Probabilistic Linking Signals | Description-Based Linking | HIGH |
| PART 6 | Weak & Probabilistic Linking Signals | Temporal Linking Constraints | HIGH |
| PART 7 | Construction & Real Estate | Running Account (RA) Bills | HIGH |
| PART 7 | Construction & Real Estate | Work Order / Labour Contract Invoice | HIGH |
| PART 7 | Healthcare & Pharmaceuticals | Hospital Bill (Inpatient / Outpatient) | HIGH |
| PART 7 | Healthcare & Pharmaceuticals | Pharma Distributor Invoice | HIGH |
| PART 7 | Agriculture & Agri-Processing | Mandi (APMC) Invoice / Bill | MEDIUM |
| PART 7 | Agriculture & Agri-Processing | Agri-Input Invoice (Seeds/Fertiliser/Pesticide) | MEDIUM |
| PART 7 | Government & Public Sector | Government Purchase Order (GeM / DGS&D) | HIGH |
| PART 7 | Government & Public Sector | Works Contract / PWD Bill | HIGH |
| PART 7 | Government & Public Sector | Government Grant / Subsidy Disbursement Voucher | MEDIUM |
| PART 7 | Education | Fee Receipt / Tuition Invoice | LOW |
| PART 8 | Crop Tool Usage Scenarios | Multi-Document Frame Segmentation | HIGH |
| PART 8 | Crop Tool Usage Scenarios | Crop for Table Region Isolation | MEDIUM |
| PART 8 | Rotate / Deskew Tool Usage Scenarios | Upside-Down Documents | HIGH |
| PART 8 | Rotate / Deskew Tool Usage Scenarios | Skew Angle Estimation | HIGH |
| PART 8 | DB Query Tool Interaction Diversity | Query Construction from Ambiguous Extracted Fields | HIGH |
| PART 8 | DB Query Tool Interaction Diversity | Multi-Table Query Chaining | HIGH |
| PART 8 | DB Query Tool Interaction Diversity | DB Query with No Result / Null Response | HIGH |
| PART 8 | Deterministic Validation Tool Diversity | Arithmetic Validation with Complex Structures | HIGH |
| PART 8 | Deterministic Validation Tool Diversity | Three-Way Match Validation | HIGH |
| PART 8 | Deterministic Validation Tool Diversity | Policy Rule Validation | HIGH |
| PART 9 | Parameterisation Strategy | Randomised (Continuous Parameters) | HIGH |
| PART 9 | Parameterisation Strategy | Template-Driven (Categorical Parameters) | HIGH |
| PART 9 | Parameterisation Strategy | Rule-Driven (Semantically Constrained) | HIGH |
| PART 9 | Compound Scenario Sampling | High-Impact Compound Scenarios (Must Oversample) | HIGH |
| PART 9 | Compound Scenario Sampling | Interaction Matrix for Visual + Semantic Compounds | HIGH |
| PART 9 | Avoiding Fake Diversity (Anti-Pattern Catalogue) | Font-Only Variation (Superficial) | HIGH |
| PART 9 | Avoiding Fake Diversity (Anti-Pattern Catalogue) | Random Colour Changes (Useless) | HIGH |
| PART 9 | Avoiding Fake Diversity (Anti-Pattern Catalogue) | Floating / Impossible Layouts | HIGH |
| PART 9 | Avoiding Fake Diversity (Anti-Pattern Catalogue) | Over-Augmented Images | HIGH |
| PART 9 | Ground Truth Labelling Strategy | Confidence-Graded Ground Truth | HIGH |
| PART 9 | Ground Truth Labelling Strategy | Linking Ground Truth with Ambiguity Flags | HIGH |
| PART 9 | Ground Truth Labelling Strategy | Validation Result Labels with Reason Codes | HIGH |
