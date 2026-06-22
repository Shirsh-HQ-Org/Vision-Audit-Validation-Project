# Dataset Diversity Taxonomy for Invoice VLM

## Document Layout & Structure (Priority: High)  
Invoices exhibit **tremendous variability in layout** across domains【3†L65-L72】. This includes the arrangement of tables, headers, and sections. Variations here can cause core *extraction ambiguities* (misaligned values, wrong field mapping). For example, complex table structures or non-standard sectioning can confuse field association. Addressing these is crucial for robust extraction.【3†L65-L72】【42†L129-L136】

### Tables & Grids  
- **Merged/Irregular Cells:** Tables may use merged headers or irregular cell spans.  
  - *Example:* An invoice where a “Description” column spans two sub-columns of a multi-row header.  
  - *Failure:* The model may mis-align values (e.g., reading a quantity under the wrong header), causing extraction errors.  
  - *Priority:* High.  
- **Missing/Unlabeled Columns:** Some tables lack explicit headers for all columns.  
  - *Example:* A “Qty” column without a label, or a blank column implied as “Tax”.  
  - *Failure:* Without labels, the model may misidentify columns (field misidentification).  
  - *Priority:* Medium.  
- **Non-Tabular Itemization:** Line items presented outside tables or as free-form lists.  
  - *Example:* A receipt that lists items and prices in a paragraph or separate text blocks.  
  - *Failure:* The model may fail to group related values into structured items (extraction ambiguity).  
  - *Priority:* High.  

### Headers, Footers & Sections  
- **Header/Footer Fields Misplaced:** Fields like totals, dates, or addresses can appear in unusual sections.  
  - *Example:* A “Total Amount” printed at the top or middle of a page instead of bottom.  
  - *Failure:* The model may overlook or mis-associate the field (extraction ambiguity or misidentification).  
  - *Priority:* High.  
- **Multiple or Nested Headers:** Documents may have multiple heading levels or side-by-side sections.  
  - *Example:* An invoice with separate billing and shipping address blocks, or two-column layouts.  
  - *Failure:* The model may mix up which address or field belongs to which party (field misassignment).  
  - *Priority:* Medium.  
- **Orientation & Page Breaks:** Multi-column or landscape pages and multi-page documents.  
  - *Example:* A PDF invoice where items continue on page 2 with a new header.  
  - *Failure:* If not all pages are processed/sequentially understood, line items or totals may be missed (extraction error).  
  - *Priority:* Medium.  

## Content & Semantic Variation (Priority: High)  
Invoice content varies widely in **language, terminology, and format**. Key fields can be worded differently or implied. These variations cause *extraction ambiguity* (misreading fields), *linking confusion* (mismatch with DB), or *validation errors*. For example, synonyms (“Bill To” vs “Sold To”), implicit currency, or differing tax representations require robust semantic handling【10†L113-L117】【42†L129-L136】.

### Language & Terminology  
- **Multilingual & Script Diversity:** Indian invoices often mix English with Hindi, Tamil, Kannada etc.【42†L76-L79】.  
  - *Example:* Vendor address in English, item descriptions in Kannada.  
  - *Failure:* Mixed scripts can cause OCR/LlM errors (garbled extraction) and linking mismatches if transliteration fails【42†L129-L136】【42†L154-L160】.  
  - *Priority:* High.  
- **Synonyms and Field Labels:** Same concept expressed differently.  
  - *Example:* “Invoice No.” vs “Bill ID”, or “Amount Due” vs “Total Payable”.  
  - *Failure:* The model may treat them as distinct or choose the wrong label (field misidentification).  
  - *Priority:* Medium.  
- **Industry Jargon:** Domain-specific terms vary by sector.  
  - *Example:* A hospital invoice uses “OPD No.” or “Patient ID”, a retail receipt uses “SKU” or “Barcode”.  
  - *Failure:* Unrecognized terms may lead to missing extraction of relevant fields.  
  - *Priority:* Medium.  

### Numeric & Currency Representation  
- **Numeric Formats:** Indian numbering (lakhs, separators) vs international.  
  - *Example:* “1,20,000” vs “120000” vs “1.2L” vs “One Lakh Twenty Thousand”.  
  - *Failure:* Extraction may capture the text correctly, but normalization fails (validation confusion). For instance, mis-comparing sums with the database.  
  - *Priority:* High.  
- **Currency Symbols & Notation:** Inconsistent currency markers.  
  - *Example:* “₹1000”, “Rs. 1,000.00”, “INR1000”, or no symbol when implied.  
  - *Failure:* Amount linking to DB can break if currencies are mismatched or missing (linking confusion).  
  - *Priority:* High.  
- **Mixed Currencies:** Rare cross-border cases.  
  - *Example:* One invoice shows USD totals but database expects INR, or a mix of ₹ and $.  
  - *Failure:* Validation logic may mis-compare or flag false errors.  
  - *Priority:* Medium.  

### Identifiers & References  
- **Reference Number Variability:** Invoice, PO, or reference numbers with inconsistent formatting.  
  - *Example:* “INV-000123” vs “123” or “PO# 4567” vs “004567”. OCR confusion (O vs 0, I vs 1) also.  
  - *Failure:* Causes *linking ambiguity* – the model might fail to match the invoice to its database record【10†L113-L117】.  
  - *Priority:* High.  
- **Vendor/Entity Ambiguity:** Same vendor named differently.  
  - *Example:* “ABC Traders”, “A.B.C. Traders Pvt Ltd”, or branch-specific names.  
  - *Failure:* Can break database linking (linking error) and lead to wrong vendor match.  
  - *Priority:* Medium.  
- **Redundant/Conflicting Fields:** Multiple fields for one concept.  
  - *Example:* An invoice showing two “Total” values or a header total and footer total that differ.  
  - *Failure:* The model must choose or flag inconsistency (extraction ambiguity, potential validation confusion).  
  - *Priority:* Medium.  

### Implicit & Missing Information  
- **Implied Fields:** Some data are not explicitly labeled.  
  - *Example:* Currency not mentioned (e.g., values in INR by context), or tax included without label.  
  - *Failure:* Requires inference; missing explicit cues can cause extraction or normalization errors (extraction ambiguity).  
  - *Priority:* High.  
- **Missing Fields:** Key fields omitted.  
  - *Example:* No invoice number or missing due date.  
  - *Failure:* The model must handle absence (validation confusion) and maybe rely on other cues.  
  - *Priority:* High.  

### Document State & Versioning  
- **Lifecycle Status:** Draft, cancelled, revised versions.  
  - *Example:* An invoice marked “CANCELLED” or a reissued copy with a new date.  
  - *Failure:* Should not be treated as valid – affects *validation* and whether to link in DB.  
  - *Priority:* Medium.  
- **Duplicate/Version Variants:** Near-duplicate invoices (slight edits).  
  - *Example:* Same invoice reissued with minor date or amount change.  
  - *Failure:* The system must detect duplicates (linking ambiguity) and avoid double-processing (validation logic).  
  - *Priority:* Medium.  

## Visual & Physical Conditions (Priority: High)  
The **capture and physical quality** of the document image adds major variation. Photos or scans can introduce skew, blur, lighting issues【30†L105-L113】. Physical wear or background clutter further complicate perception. These primarily cause *extraction errors* (text unreadable) and segmentation issues. Real-world examples: a crumpled receipt, a dark or angled phone photo, or two receipts in one image. All such distortions must be included for robustness【30†L105-L113】【42†L76-L79】.

### Capture Quality (Camera/Scan)  
- **Lighting & Exposure:** Over/under-exposed images, glare or shadows.  
  - *Example:* A phone-captured invoice under a desk lamp causing glare.  
  - *Failure:* Parts of text may be washed out or in shadow (extraction failure).  
  - *Priority:* High.  
- **Skew & Perspective:** Tilted or rotated capture.  
  - *Example:* An invoice photographed at an angle (not flat).  
  - *Failure:* Text lines may skew, breaking alignment; the model might misread characters (extraction ambiguity)【42†L76-L79】【42†L131-L134】.  
  - *Priority:* High.  
- **Blur & Focus:** Out-of-focus or motion-blur images.  
  - *Example:* A blurred handheld shot or shake.  
  - *Failure:* Unreadable text (extraction error).  
  - *Priority:* High.  
- **Image Compression/Noise:** Low-quality JPEG, color noise.  
  - *Example:* Screenshot with moiré pattern or heavy JPEG artifacts.  
  - *Failure:* Characters may degrade (extraction ambiguity) and OCR may misrecognize (as noted by Augraphy degradations【4†L37-L45】).  
  - *Priority:* Medium.  
- **Resolution & DPI:** Very low or very high resolution scans.  
  - *Example:* A 100 DPI scan where text is small.  
  - *Failure:* Small text unreadable, extra speckles (extraction error).  
  - *Priority:* High.  
- **Multiple Documents in Frame:** Two or more documents captured together.  
  - *Example:* Two receipts overlapping in one photo.  
  - *Failure:* Model must segment correctly; otherwise fields from different docs may mix (extraction/linking ambiguity)【35†L53-L61】.  
  - *Priority:* Medium.  

### Physical Document Condition  
- **Paper Degradation:** Wrinkles, folds, tears.  
  - *Example:* A crumpled invoice or one with a tear obscuring text.  
  - *Failure:* Missing pieces of information (extraction failure) or distorted characters (extraction ambiguity).  
  - *Priority:* Medium.  
- **Stains & Marks:** Coffee stains, dirt smudges.  
  - *Example:* A receipt with a coffee spill partially covering amounts.  
  - *Failure:* Localized text loss (extraction error).  
  - *Priority:* Medium.  
- **Human Handling Artifacts:**  
  - *Finger or hand blocking text:* A finger over part of the document.  
    - *Example:* A thumb in the corner covering the invoice number.  
    - *Failure:* Occluded text leads to missing or incorrect field extraction.  
    - *Priority:* Low.  
  - *Staple/Holes/Punches:* Staples or punched holes that overlap content.  
    - *Example:* A stapled stack where the staple pinches invoice text.  
    - *Failure:* Minor occlusion, but could disconnect lines (extraction confusion).  
    - *Priority:* Low.  
  - *Handwritten Corrections:* Handwritten edits or notes.  
    - *Example:* A crossed-out price and a new price written by hand.  
    - *Failure:* The model may read the wrong value (extraction ambiguity) or misinterpret a note as part of a field.  
    - *Priority:* Medium.  

### Visual Noise & Branding  
【38†embed_image】 *Figure: An invoice with heavy colored graphics and watermark patterns. Such branding can overlap text or distract the model.*  
- **Logos & Watermarks:** Large logos or background images.  
  - *Example:* An invoice with a big translucent company logo covering text areas.  
  - *Failure:* Portions of fields may be masked by graphics (extraction error) or trigger false positives.  
  - *Priority:* Medium.  
- **Colored Backgrounds & Design:** Non-white paper or colored print.  
  - *Example:* Pink-tinted or patterned invoice paper.  
  - *Failure:* Color inversion or pattern noise can confuse text detection (extraction error).  
  - *Priority:* Low.  

## Cross-Document & Data Linking (Priority: High)  
Invoice understanding relies on linking to other data (ERP, purchase orders, vendor DB). Variations here affect *linking ambiguity* and *validation accuracy*. Key challenges include inconsistent references, ambiguous vendor identities, and currency mismatches. For example, missing PO numbers or multiple vendor aliases can break matching【10†L113-L117】.

- **PO/Invoice Link Variability:** Weak or ambiguous cross-references.  
  - *Example:* Invoice that only shows a vendor name and amount but no explicit PO number, or refers to a shorthand code.  
  - *Failure:* The system may fail to match the invoice to the correct PO (linking ambiguity) or choose the wrong one (validation error).  
  - *Priority:* High.  
- **Vendor Identity Mismatch:** DB vs document name discrepancies.  
  - *Example:* The invoice says “XYZ Co.” but the vendor master has “XYZ Corporation”.  
  - *Failure:* Incorrect vendor linking (linking error).  
  - *Priority:* High.  
- **Database Inconsistency:** Outdated or partial DB records.  
  - *Example:* The invoice has a new branch address not in DB.  
  - *Failure:* Model cannot validate the vendor location (validation confusion).  
  - *Priority:* Medium.  
- **Multi-Currency Transactions:** Invoice currency differs from DB baseline.  
  - *Example:* Invoice issued in a foreign currency but company DB expects INR.  
  - *Failure:* Cross-document amount comparison may fail (validation error) unless properly normalized.  
  - *Priority:* Medium.  
- **Duplicate/Conflicting Documents:** Same reference in multiple invoices.  
  - *Example:* Two invoices each claiming to be original for the same PO.  
  - *Failure:* The system must detect duplication (validation check) to avoid double approval (validation confusion).  
  - *Priority:* Medium.  

## Industry/Domain Variation (Priority: Medium)  
Different industries use specialized formats and terminology, affecting field presence and layout. While less critical to base extraction, it is **highly relevant to validation** (which fields matter). For example, a healthcare bill has patient details; retail receipts use barcodes and discounts; logistics invoices include freight terms. Missing industry-specific fields or misunderstanding terms can lead to extraction misses or incorrect validation.

- **Healthcare & Medical Bills:** Include patient/insurance fields, diagnostic codes.  
  - *Example:* A hospital invoice with “Patient ID” and “ICD Code”.  
  - *Failure:* If not modeled, these fields are missed (extraction gap), affecting reconciliation (validation).  
  - *Priority:* Low.  
- **Retail/E-commerce:** Many small line items, coupon/discount fields.  
  - *Example:* An online order invoice with “Promo Code” and multiple item entries.  
  - *Failure:* The model must aggregate many lines; missing a discount causes mismatched totals (validation error).  
  - *Priority:* Medium.  
- **Manufacturing/Wholesale:** Bill of materials, batch numbers, long item lists.  
  - *Example:* An invoice listing raw materials with item codes.  
  - *Failure:* Complex tables can lead to misalignment of quantity/price (extraction error).  
  - *Priority:* Low.  
- **Logistics/Transportation:** Freight charges, tracking numbers.  
  - *Example:* A freight invoice including “Bill of Lading” or “Weight” columns.  
  - *Failure:* Unrecognized field names can be ignored (extraction gap), breaking total cost calculation (validation confusion).  
  - *Priority:* Low.  
- **Hospitality & Services:** Room nights, service charges.  
  - *Example:* A hotel bill listing “Room Charge” vs “Service Tax”.  
  - *Failure:* Partial tax fields can confuse total computation (validation confusion).  
  - *Priority:* Low.  

## Arithmetic & Business Logic Complexity (Priority: High)  
Invoices often involve **complex calculations** (tax breakdowns, discounts, subtotals). Variations in arithmetic structure directly impact *validation*. For example, different tax schemes or discount order can make an otherwise correct extraction appear wrong if interpreted rigidly. Capturing these variations ensures the deterministic validation tool works correctly.

- **Tax Components:** Multiple or combined taxes.  
  - *Example:* An Indian GST invoice with CGST and SGST instead of a single tax.  
  - *Failure:* Misreading or summing taxes incorrectly breaks total amount validation (validation error).  
  - *Priority:* High.  
- **Discounts & Surcharges:** Applied before or after tax.  
  - *Example:* A discount percentage applied on net vs gross.  
  - *Failure:* Validation logic must correctly apply discount sequence; errors cause wrong totals (validation confusion).  
  - *Priority:* Medium.  
- **Hidden Charges:** Miscellaneous fees (shipping, service) not always labeled.  
  - *Example:* A “Delivery Fee” included in total without line item.  
  - *Failure:* Without explicit fields, model may leave out or misattribute the amount (extraction/validation error).  
  - *Priority:* Medium.  
- **Partial Payments/Credits:** Invoices marked “Advance Paid” or partially settled.  
  - *Example:* An invoice showing “Advance Received” reducing the net due.  
  - *Failure:* If unhandled, the validation may flag an amount mismatch (validation confusion).  
  - *Priority:* Low.  

---

## Interactions Between Dimensions  
Variations can **compound** each other, creating edge cases: for example, a low-light photograph of a crumpled invoice with handwritten corrections (lighting + physical + handwriting) can make extraction extremely difficult. Mixed-language text in a complex table layout further amplifies difficulty【42†L76-L79】【42†L129-L136】. High-impact combos include: *poor lighting* + *angled capture*, *heavy branding* + *overlapping text*, *multi-document photo* + *skew*, and *multiple languages* + *ambiguous field naming*. Recognizing these intersections helps target robust augmentation (e.g., simulate a shadow over watermarked text) and identify rare but critical cases.

## Dataset Generation Parameterization and Best Practices  
Each dimension should be parameterized systematically:  
- **Randomized vs Rule-Driven:** Low-level noise (blur, skew, lighting) can be *randomized* via augmentation (e.g., random rotations, brightness). Layout variations (tables, fields) often require *template-driven* or *probabilistic rules* to remain realistic. Content variations (names, numbers, synonyms) can use *LLM-driven or database-driven generators*.  
- **Ranges & Probabilities:** Use statistical sampling for capture artifacts (skew angles, blur levels). For semantic variation, sample from real-world distributions of invoice numbers, vendor names (including O vs 0 confusions)【4†L37-L45】【22†L338-L342】.  
- **Contextual Constraints:** Ensure fields still make sense together (e.g., tax rates aligned with country). Control combinations to simulate correlations (e.g., certain industries use specific terminologies).  
- **Validation Labels:** Generate ground-truth totals and flag fields as “ambiguous” when induced (e.g., mark linking uncertain for missing PO).  
- **Synthetic Realism:** Apply degradation (Augraphy, Albumentations) to avoid overly clean images【4†L37-L45】. Balance synthetic templates with real scans to cover texture and noise.  

## Avoiding Fake Diversity and Pitfalls  
Not all variation is helpful. **Superficial randomness** (e.g. shifting fields arbitrarily) can hurt realism【22†L338-L342】. Common mistakes include:  
- Simply *jittering* template positions: random offsets may create impossible layouts (e.g. floating text)【22†L338-L342】.  
- Over-emphasizing trivial randomness (random font colors) that doesn’t affect extraction or linking.  
- Ignoring joint structure: applying degradations too independently (e.g., random noise that obliterates text) can confuse learning.  
Instead, focus on *meaningful diversity* that impacts model reasoning (language mix, real photograph distortions, plausible template changes). Validate synthetic samples against domain rules (e.g. invoice sums must add up) to ensure they test model logic rather than create noise.【4†L37-L45】【42†L154-L160】

---

**Sources:** We based this taxonomy on real-world invoice benchmarks and synthetic data research【3†L65-L72】【8†L201-L208】【10†L113-L117】【18†L31-L39】【22†L338-L342】【30†L105-L113】【42†L76-L84】, combined with domain experience in audit systems. These references highlight the need to cover layout diversity, capture degradations, multilingual content, and realistic synthetic augmentation in training data.