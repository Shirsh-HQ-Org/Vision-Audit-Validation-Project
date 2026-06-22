# Non-Content Diversity Taxonomy for Financial Document VLM

**Physical Capture · Camera & Device · Background & Environment · Paper Condition · Lighting · Human Artefacts · Location · Image Degradation**

---

**Purpose of this taxonomy:** Financial document images arrive in audit pipelines through channels that have nothing to do with the document's content: a worker photographs an invoice with a ₹3,000 phone in a dimly-lit godown; a petty-cash voucher is retrieved from a crumpled pile; a delivery note is photographed outdoors in harsh noon sunlight with a thumb partially covering a corner. None of these issues change what the document *says*, but all of them change what the VLM *sees*. This taxonomy systematically enumerates every non-content axis of variation — the physical, optical, environmental, and human-handling dimensions — so that synthetic training data can realistically replicate real-world capture conditions encountered across India's diverse business landscape.

⚠ **Scope:** This taxonomy covers only **non-content** variation — factors that are independent of what the document says. Content-level variation (field semantics, language, layout, arithmetic) is covered in the companion Content Taxonomy. Both taxonomies must be combined to produce fully realistic training samples.

| 12 Dimension Categories | 80+ Sub-Dimensions | 300+ Named Variation Types | 4 Augmentation Approaches |
|:---:|:---:|:---:|:---:|

---

## Table of Contents

**CAT 01 — 📱 Mobile Camera Capture Characteristics**
  › Camera Sensor & Hardware Tier
  › Shooting Posture & Handheld Stability
  › Autofocus & Depth-of-Field Artefacts

**CAT 02 — 🖼 Background & Surface Diversity**
  › Surface Texture & Pattern
  › Background Scene Complexity

**CAT 03 — 💡 Lighting Conditions & Optical Effects**
  › Ambient Light Source Type
  › Glare, Reflection & Specular Artefacts

**CAT 04 — 📄 Paper & Physical Document Condition**
  › Mechanical Deformation
  › Surface Contamination & Staining
  › Paper Age & Degradation Over Time

**CAT 05 — ✍ Handwriting & Human Annotation Artefacts**
  › Handwritten Field Values
  › Signatures & Authorisation Marks

**CAT 06 — 🖨 Scanner, Reproduction & Digital Artefacts**
  › Scanner-Specific Artefacts
  › Photocopy & Fax Artefacts
  › Digital Image Processing Artefacts

**CAT 07 — 🗺 Geographic & Location Diversity**
  › Business Environment Type
  › Climate & Seasonal Conditions

**CAT 08 — 🗂 Multi-Document Composition & Frame Artefacts**
  › Multiple Documents in Single Frame
  › Document Boundary & Edge Artefacts

**CAT 09 — 🖨 Print Quality & Ink/Toner Conditions**
  › Inkjet Print Conditions
  › Laser / Toner Print Conditions
  › Dot-Matrix & Typewriter Print

**CAT 10 — 🎨 Colour, Contrast & Tonal Artefacts**
  › Exposure & Dynamic Range Issues
  › Colour Casts & White Balance Failures

**CAT 11 — 🗃 Document Encapsulation, Wrapping & Protective Covering**
  › Transparent Enclosures
  › Physical Binding & Filing Artefacts

**CAT 12 — ⚛ Compound Capture Condition Combinations**
  › Tier-1 Critical Compound Scenarios
  › Interaction Weighting Table

---

## CAT 01 — 📱 Mobile Camera Capture Characteristics

The vast majority of field-captured document images in India arrive via smartphone cameras. Each hardware generation, price segment, and shooting behaviour introduces a distinct signature of optical distortions, noise patterns, and focus artifacts. Unlike controlled scanner output, mobile captures carry the full fingerprint of the device class, the shooter's posture, and the camera firmware's processing pipeline.

### Camera Sensor & Hardware Tier ● HIGH
Different sensor sizes, pixel pitches, and ISP pipelines produce fundamentally different image signatures.

▸ **Budget Smartphone (Sub-₹8,000)** ● HIGH
• Small sensor (1/3.6" or smaller) → very limited light collection
• Fixed-focus or slow AF → frequent soft-focus on flat documents
• Aggressive JPEG compression (quality 40–60) → blocking and ringing artifacts
• Narrow dynamic range → clipped highlights on white paper, crushed darks in folds
• Strong sharpening halos applied in ISP → false edge outlines around characters
• Persistent color noise even in daylight
• Significant barrel distortion at wide-angle default
↳ *Real-world example:* Redmi 9A / Samsung Galaxy A03 photo of receipt: mosaic noise visible in shadow areas between characters
↳ *Real-world example:* Strong sharpening halo makes thin strokes like '1', 'l', 'I' appear fatter → misread as '|' or 'T'
✗ *Failure mode:* Blocking artifacts break character boundaries → '8' split into '0' or '3'
✗ *Failure mode:* Clipped white paper → portions of light-ink text disappear
✗ *Failure mode:* Ringing around high-contrast edges creates ghost strokes → '0' gains a serif → misread as 'Q'
🎛 *Parameters:* JPEG quality: Uniform[30,60]; noise sigma: LogNormal(1.5,0.4); barrel k1: Uniform[0.02,0.08]
🔧 *Augmentation:* OpenCV JPEG re-encode at random Q; add Gaussian + Poisson noise; barrel distortion transform

▸ **Mid-Range Smartphone (₹8,000–₹25,000)** ● HIGH
• 1/2" to 1/2.8" sensor → adequate in good light, noisy in low light
• Phase-detect AF → usually focuses correctly but motion blur if document moves during AF
• Computational photography: HDR merging can misalign if document shifts between frames
• JPEG quality 75–85: mild artifacts
• Some barrel distortion at wide; less than budget tier
• AI scene enhancement may alter text contrast unpredictably
↳ *Real-world example:* Redmi Note 12 / Realme 9: HDR merge ghosting — two slightly offset exposures → faint double-stroke on characters
↳ *Real-world example:* AI scene enhancer boosts saturation → blue ink on invoice becomes darker, red stamp becomes fluorescent
✗ *Failure mode:* HDR ghost double-strokes → character width ambiguous
✗ *Failure mode:* AI colour pop makes stamps/ink pop but changes hue → colour-based field detection fails
🎛 *Parameters:* JPEG quality: Uniform[70,85]; HDR ghost offset: Uniform[0,3] px at 5% probability
🔧 *Augmentation:* Subtle double-exposure blend at low alpha; colour saturation boost

▸ **Flagship / High-End Smartphone (₹25,000+)** ◑ MEDIUM
• Large sensor (1/1.7" or bigger) → clean low-light images
• Multiple focal lengths: ultra-wide (creates severe barrel distortion if chosen), telephoto (minimal distortion)
• Deep Fusion / computational sharpening → over-sharpened fine text
• Night mode: long multi-frame exposure → motion blur if handheld
• Portrait mode depth effect accidentally applied → bokeh blur on document edges
↳ *Real-world example:* iPhone 15 Pro in night mode: 1.5s multi-frame exposure → amount row slightly motion-blurred
↳ *Real-world example:* Ultra-wide (0.5×) shot of A4 invoice → extreme barrel warp; corners unreadable
✗ *Failure mode:* Over-sharpening creates artificial serifs on sans-serif fonts → font confusion
✗ *Failure mode:* Bokeh edge blur obscures fields near paper edges
🎛 *Parameters:* Over-sharpening USM amount: Uniform[50,150]%; bokeh edge at 10% prob, sigma: Uniform[2,6]
🔧 *Augmentation:* Unsharp mask; Gaussian blur radial gradient from centre

▸ **Dual / Triple Camera Lens Selection** ◑ MEDIUM
• User accidentally uses ultra-wide (0.5× or 0.6×): severe distortion
• Telephoto (2× or 3×): minimal distortion but heavy digital zoom noise if subject too far
• Macro mode activated close-up: shallow DOF blurs all but one plane of document
• Periscope telephoto (5×–10×): very clean but requires stable hold
↳ *Real-world example:* 5× periscope for a distant wall-posted notice: clean centre, diffraction blur at edges
✗ *Failure mode:* Ultra-wide: line items near edges converge → column alignment broken
🎛 *Parameters:* Lens FOV distribution: 20% ultra-wide, 60% main, 15% 2×, 5% macro
🔧 *Augmentation:* Lens profile correction / distortion; DOF simulation via depth map

### Shooting Posture & Handheld Stability ● HIGH
How the photographer holds the phone relative to the document determines geometry, focus, and motion blur.

▸ **Non-Perpendicular Shooting Angle** ● HIGH
• Camera tilted laterally: keystone (trapezoidal) distortion — top of document wider than bottom
• Camera tilted longitudinally: document appears to lean forward or backward
• Combination tilt: full affine/projective warp
• Extreme angle (>30°): severe foreshortening; one side of text nearly unreadable
• Rotation around z-axis (roll): simple rotation, recoverable by deskew tool
↳ *Real-world example:* Person photographs receipt held in left hand while pressing phone with right: ~20° lateral tilt
↳ *Real-world example:* Photographer standing over invoice on floor, phone not perfectly centred: combined tilt
✗ *Failure mode:* Keystone makes right-side amounts appear narrower → digits closer together → misread
✗ *Failure mode:* Extreme angle compresses one column entirely → values invisible
🎛 *Parameters:* Lateral tilt: Uniform[-25°,25°]; longitudinal: Uniform[-15°,15°]; roll: Uniform[-20°,20°]
🔧 *Augmentation:* Projective/homography transform with randomised vanishing point

▸ **Camera-to-Document Distance** ● HIGH
• Too close (< 15 cm): macro focus, only partial document visible, severe barrel distortion
• Optimal (20–40 cm): full document, minimal distortion
• Too far (> 60 cm): document is small fraction of frame; background dominates; text very small
• Variable distance across image: if document is not flat, near parts are in focus, far parts blurry
↳ *Real-world example:* Worker photographs A4 invoice from 8 cm: only top half visible, extreme barrel warp on corners
↳ *Real-world example:* Photo from 80 cm: invoice occupies 30% of frame, rest is floor/table
✗ *Failure mode:* Partial capture: some fields outside frame → absent without indication
✗ *Failure mode:* Small document fraction: text too small for reliable character extraction even at full image resolution
🎛 *Parameters:* Distance: LogNormal(30, 15) cm clipped to [8,100]
🔧 *Augmentation:* Scale document within frame; crop to simulate partial visibility

▸ **Motion Blur (Handheld Shake)** ● HIGH
• Uniform linear blur: single direction, from horizontal hand shake
• Rotational blur: phone rotating around z-axis during exposure
• Complex blur: combination of translation and rotation (real handheld)
• Partial blur: sharp at start of exposure, blurred at end (shutter-lag characteristic)
• Directional blur varies by hand dominance and shooting style
↳ *Real-world example:* Low-light interior → long exposure → linear motion blur along x-axis, magnitude 5–15 px
↳ *Real-world example:* One-handed photo while holding object in other hand: slight rotation blur
✗ *Failure mode:* Linear blur along text baseline: character tops and bottoms smear → height ambiguity
✗ *Failure mode:* Rotational blur: characters at document centre sharp, corners blurred
🎛 *Parameters:* Blur kernel length: LogNormal(4,1) px; angle: Uniform[0°,180°]; probability: 30% (low light), 8% (daylight)
🔧 *Augmentation:* Linear motion kernel convolution; rotational kernel for rotation-blur

▸ **One-Handed Capture Artefacts** ◑ MEDIUM
• Thumb or fingers partially in frame (edge occlusion)
• Phone case edge visible in frame corner
• Knuckle shadow falling across document
• Finger reflection on glossy paper surface
↳ *Real-world example:* Right thumb visible in bottom-right corner, covering invoice total area
↳ *Real-world example:* Index finger shadow diagonally across line-item table
✗ *Failure mode:* Thumb covers grand total field → extraction returns null or wrong value
✗ *Failure mode:* Finger shadow creates dark band that looks like a horizontal rule, splitting table
🎛 *Parameters:* Occlusion probability: 15%; position: corner-weighted; coverage: Uniform[2,20]% of image area
🔧 *Augmentation:* Synthetic hand/finger mask overlays from a hand-image dataset

### Autofocus & Depth-of-Field Artefacts ● HIGH

▸ **Missed Focus / Soft Focus** ● HIGH
• AF locks on background surface instead of document
• AF correct but diffraction softness at very small aperture
• Touch-to-focus not used: default centre focus misses off-centre document
• Continuous AF hunting during slow shutter: focus not settled at time of capture
↳ *Real-world example:* Document held above patterned floor: AF locks on floor pattern through transparent areas
✗ *Failure mode:* Uniform soft focus: all characters lose crisp edges → serif/sans confusion; small digits unreadable
🎛 *Parameters:* Defocus sigma: LogNormal(0.5,0.6) clipped to [0.3,8]
🔧 *Augmentation:* Gaussian blur; lens PSF simulation (Airy disk)

▸ **Shallow Depth-of-Field (Curved / Folded Document)** ● HIGH
• Curved document: centre row in focus, top and bottom rows in DOF blur
• Document folded at 90°: one half in focus, other half blurred
• Bound invoice book: pages near spine have downward curve causing DOF blur near binding
• Scroll-curl on thermal receipt: top and bottom edges curl away from flat surface
↳ *Real-world example:* Thermal receipt curled from storage: top 20% and bottom 20% blurred
↳ *Real-world example:* A4 invoice from ring binder: left 30% (near spine) progressively blurred
✗ *Failure mode:* Invoice number (often top-right) blurred → OCR-like character confusion
✗ *Failure mode:* Total row (often bottom) blurred from scroll-curl → critical amount field unreadable
🎛 *Parameters:* DOF blur: depth-map driven; maximum sigma at edges: Uniform[2,8]; curl probability: 40% for thermal
🔧 *Augmentation:* Depth-map based selective blur; cylindrical warp for curl simulation

---

## CAT 02 — 🖼 Background & Surface Diversity

The surface on which the document rests and the scene behind it are rarely controlled. Documents are photographed on desks, floors, vehicle bonnets, laps, and against walls. Background patterns and textures create false edges, contrast confusion, and segmentation challenges that directly impair the VLM's ability to isolate document content.

### Surface Texture & Pattern ● HIGH

▸ **High-Contrast Patterned Surface** ● HIGH
• Chequered floor tiles: strong grid pattern bleeds through thin/transparent document
• Wooden table grain: diagonal lines conflict with document text orientation
• Printed newspaper/cloth: text from background visible through thin paper
• Bubble wrap / corrugated surface: regular texture creates moiré with document print
↳ *Real-world example:* Invoice on chequered office floor: tile lines visible through 80gsm paper in thin margin areas
↳ *Real-world example:* Receipt placed on newspaper: newspaper headlines visible through receipt paper
✗ *Failure mode:* Background grid lines mistaken for table ruling → phantom columns detected
✗ *Failure mode:* Background text bleeds through → mixed into foreground text extraction
🎛 *Parameters:* Background texture type: categorical (20 types); bleed-through opacity: Uniform[0,0.3]
🔧 *Augmentation:* Background texture compositing at randomised alpha

▸ **Plain Dark Surface** ● HIGH
• Black desk surface: high contrast with white paper (good) but glare spots on paper
• Dark blue / green fabric: slight fringing on document edge
• Dark car interior: strong edge contrast but irregular shadows
↳ *Real-world example:* Invoice on black laptop surface: document white, background black — very high edge contrast, no bleed-through
✗ *Failure mode:* Edge detection trivial but glare hotspot on centre of paper may wash out a field
🎛 *Parameters:* Background luminance: Uniform[10,40]; surface material: categorical
🔧 *Augmentation:* Dark background mat + optional glare hotspot overlay

▸ **Plain Light / White Surface** ● HIGH
• White paper on white table: low contrast edge → document boundary ambiguous
• Off-white wall: very similar tone to document
• Marble / light granite: subtle pattern, generally low interference
↳ *Real-world example:* Receipt on white office table: only shadow distinguishes document from background
↳ *Real-world example:* Invoice against white wall: document edges nearly invisible
✗ *Failure mode:* Model cannot determine document boundary → includes background as part of document
✗ *Failure mode:* Crop tool cannot find correct crop rectangle
🎛 *Parameters:* Background luminance: Uniform[200,245]; edge contrast: computed from luminance delta
🔧 *Augmentation:* Low-contrast background mat; shadow-only edge definition

▸ **Transparent / Translucent Surface** ◑ MEDIUM
• Glass table: background scene fully visible through glass and document
• Plastic sheet: mild refractive distortion
• Laminated receipt on glass counter: reflections from above and below
↳ *Real-world example:* Document on glass counter in shop: floor tiles visible through glass behind document
✗ *Failure mode:* Background scene detail adds complex texture to document image
🎛 *Parameters:* Transparency: Uniform[0.2,0.7]; background scene complexity: categorical
🔧 *Augmentation:* Background compositing with blended scene

▸ **Fabric Surface (Lap / Bag / Clothing)** ◑ MEDIUM
• Document on lap (denim/fabric): fabric texture bleeds through very thin receipts
• Document on handbag interior: patterned lining visible
• Document resting on other papers: other documents' text partially visible underneath
↳ *Real-world example:* Petty cash voucher on jeans lap: denim weave texture visible at document edges
✗ *Failure mode:* Fabric texture adds regular noise similar to film grain
🎛 *Parameters:* Fabric type: categorical (10 types); bleed probability: 30% for paper <70gsm
🔧 *Augmentation:* Fabric texture at low alpha; edge contamination

### Background Scene Complexity ● HIGH

▸ **Cluttered Environment in Background** ● HIGH
• Office desk: keyboard, pen, stapler, phone, coffee cup partially in frame
• Shop counter: products, price tags, other papers surrounding document
• Vehicle interior: dashboard, steering wheel, seatbelt
• Floor: feet, shoes, other documents scattered
↳ *Real-world example:* Invoice photographed on busy accountant's desk: 3 other documents, calculator, coffee cup all visible
↳ *Real-world example:* GRN photographed in truck cab: steering wheel partially overlapping top edge
✗ *Failure mode:* Text on nearby documents creates false extraction candidates
✗ *Failure mode:* Price tags or labels in background contain numbers that confuse field extraction
🎛 *Parameters:* Background clutter objects: Poisson(3) per image; object types: categorical from scene type
🔧 *Augmentation:* Scene compositing; synthetic background object placement

▸ **Other Documents in Frame** ● HIGH
• Document stacked on or under other papers: edges visible
• Another invoice/PO partially visible alongside target document
• Envelope containing target document also captured
• Business cards or sticky notes adjacent to document
↳ *Real-world example:* Photo of invoice pile: target invoice on top but two other invoices visible at bottom
↳ *Real-world example:* GRN next to PO on the same desk surface: both in frame
✗ *Failure mode:* Numbers from adjacent document extracted as part of target document
✗ *Failure mode:* Model confuses which document is the target for extraction
🎛 *Parameters:* Adjacent document probability: 25%; overlap: Uniform[0,30]% edge overlap
🔧 *Augmentation:* Adjacent document layer compositing

---

## CAT 03 — 💡 Lighting Conditions & Optical Effects

Lighting is the single most impactful non-content variable. It determines whether text is readable at all, introduces colour casts that alter perceived ink colour, and creates glare that can mask entire field regions. Indian business environments span an enormous lighting range: fluorescent-lit offices, sodium-vapour warehouses, harsh outdoor noon sun, and dim shops with a single incandescent bulb.

### Ambient Light Source Type ● HIGH

▸ **Fluorescent / CFL (Office / Shop)** ● HIGH
• Cool white (6500K): blue-cast; slightly bleaches yellow/cream paper
• Warm white (3000K): yellow cast; dark ink appears brownish
• Flickering aging tube: horizontal banding artifact at certain shutter speeds
• Partial coverage: one side of document lit, other in relative shadow
• Diffused fluorescent ceiling: flat even lighting (ideal) — still included for baseline diversity
↳ *Real-world example:* Small kirana shop with single aging fluorescent tube: left half of receipt in good light, right half darker
↳ *Real-world example:* Corporate office fluorescent: uniform cool-white light, minimal challenge
✗ *Failure mode:* Flickering banding: horizontal dark bands at fixed pixel rows → characters in band partially obscured
✗ *Failure mode:* Warm cast: black ink on cream paper has reduced contrast → thin strokes fade
🎛 *Parameters:* Colour temp: Uniform[2800,6500]K; flicker probability: 10% for age>5yr; coverage uniformity: Beta(3,1)
🔧 *Augmentation:* White balance shift; horizontal banding mask

▸ **Sodium Vapour / Metal Halide (Warehouse / Factory)** ● HIGH
• Sodium vapour (1800–2000K): extreme yellow-orange monochromatic cast
• Black/blue ink appears dark olive under sodium light → reduced luminance contrast with yellow paper
• Red rubber stamps appear nearly black
• Metal halide (4000–5000K): neutral, occasional green tinge
• Harsh point-source shadows from racking or machinery
↳ *Real-world example:* Delivery challan photographed under sodium lamps in warehouse: entire image orange-tinted
↳ *Real-world example:* PAID rubber stamp appears brown-black instead of red under sodium light
✗ *Failure mode:* Reduced contrast between ink and paper: thin line characters lose definition
✗ *Failure mode:* Stamp colour desaturated: model cannot use colour as field indicator
🎛 *Parameters:* Sodium cast: shift R+60, G+20, B-80; point-source shadow: directional gradient
🔧 *Augmentation:* Colour matrix transform to simulate sodium spectrum

▸ **Direct Sunlight (Outdoor / Near Window)** ● HIGH
• Specular highlight (glare) on glossy paper: elliptical overexposed region
• Hard shadow from document edge, hand, or nearby object onto document
• Partial window shadow / shadow of window frame crossing document
• High-contrast shadow line (solar shadow) crossing text at angle
• IR-heavy outdoor light: subtle IR bleed on camera sensors without IR filter
↳ *Real-world example:* Invoice held in sunlight: circular glare hotspot on centre, wipes out total row
↳ *Real-world example:* Window grid shadow: 4 dark bars crossing invoice diagonally
✗ *Failure mode:* Glare hotspot: whitens out a circular region → all fields within that region lost
✗ *Failure mode:* Shadow bars: if crossing amount column, individual digits obscured
🎛 *Parameters:* Glare ellipse: Gaussian brightness, centre: Uniform(image area), sigma: Uniform[20,100]px; shadow bars: 0–4 per image
🔧 *Augmentation:* Additive Gaussian glare mask; hard shadow polygon overlay

▸ **Candlelight / Single Incandescent Bulb (Dim Interior)** ● HIGH
• Very low lux: high ISO required → extreme image noise
• Extreme warm cast (2000–2700K)
• Strong vignette: corners of image nearly black
• Point-source shadows: one strong shadow direction
• Flame flicker (candlelight): uneven exposure across fast shutter vs slow shutter
↳ *Real-world example:* Village shop / rural business: single 40W bulb; invoice barely lit
↳ *Real-world example:* Power-cut condition: mobile torch as only light source
✗ *Failure mode:* Noise at ISO 3200+: character strokes lost in noise floor
✗ *Failure mode:* Vignette darkens corners: fields at paper edges unreadable
🎛 *Parameters:* ISO equivalent: Uniform[1600,6400]; vignette: radial falloff, Uniform[0.4,0.9] gain at edge
🔧 *Augmentation:* Poisson noise at high intensity; radial vignette mask

▸ **Mixed Light Sources** ◑ MEDIUM
• Daylight from window (cool) + indoor lamp (warm): left half cool, right half warm
• Phone torch as supplement to dim ambient: creates hard shadow beyond torch beam
• Multiple colour temperature lights in same room: uneven colour across document
↳ *Real-world example:* Invoice on counter near window: left third cooler blue, right two-thirds warmer yellow
✗ *Failure mode:* Colour normalisation fails: extracting colour-coded fields gives wrong interpretation on each half
🎛 *Parameters:* Source 1 colour temp + Source 2 colour temp; spatial blend: linear gradient
🔧 *Augmentation:* Gradient colour temperature blend across document

### Glare, Reflection & Specular Artefacts ● HIGH

▸ **Glossy Paper Specular Reflection** ● HIGH
• Elliptical specular highlight from ceiling light: fully saturated white
• Diffuse sheen across entire page (glossy paper held at angle)
• Partial specular: affects only a strip of the page
• Multiple small specular points from textured glossy surface
↳ *Real-world example:* GST invoice on premium 120gsm glossy stock: large specular blob over logo and tax fields
✗ *Failure mode:* Specular region fully white → information completely lost in that zone
🎛 *Parameters:* Specular probability: 40% for glossy paper, 5% for matte; blob size: Uniform[3,25]% of image
🔧 *Augmentation:* Additive specular mask with super-Gaussian profile

▸ **Phone Screen Reflection on Document** ◑ MEDIUM
• Camera preview UI reflected onto glossy document (phone held very close)
• Rear camera module reflection (ring shape) on glossy receipt
↳ *Real-world example:* Receipt laminated in plastic: circular camera ring reflection visible over barcode
✗ *Failure mode:* Reflection pattern overlays barcode or QR code → code unreadable
🎛 *Parameters:* Circular ring at document centre; probability: 8% for laminated documents
🔧 *Augmentation:* Circular ring reflection overlay at low opacity

▸ **Venetian Blind / Grill Pattern Shadow** ◑ MEDIUM
• Horizontal stripe shadow from window blinds: regular dark bands across document
• Grid shadow from window grill: regular grid of dark patches
• Angular shadows from louvre vents
↳ *Real-world example:* Invoice on desk near venetian blind window: 8 dark horizontal stripes of varying width
✗ *Failure mode:* Stripe pattern creates periodic occlusion: every Nth line of text obscured
🎛 *Parameters:* Stripe width: Uniform[2,15]px; spacing: Uniform[10,40]px; intensity: Uniform[0.3,0.7]
🔧 *Augmentation:* Periodic stripe mask overlay

---

## CAT 04 — 📄 Paper & Physical Document Condition

Physical documents accumulate wear through handling, storage, and environmental exposure. Each type of wear creates a distinct visual artefact with a specific failure signature. This category goes far deeper than 'crumpled paper' to enumerate the full spectrum of paper conditions encountered in real audit document collections, including very old archived documents, heat-damaged thermal prints, and water-damaged records.

### Mechanical Deformation ● HIGH

▸ **Crumpling (Wadded and Re-flattened)** ● HIGH
• Light crumple: radial fold lines from a single wad event
• Heavy crumple: irregular crease mesh covering entire surface
• Re-flattened but still wavy: document not fully flat
• Crease lines running directly through text characters
• White stress marks along fold lines (paper fibre damage)
↳ *Real-world example:* Discarded receipt retrieved from dustbin: multiple heavy creases, white stress lines
↳ *Real-world example:* Invoice folded in wallet: 4 persistent fold lines, 2 running through amount column
✗ *Failure mode:* White stress marks on fold lines: black ink appears broken at crease
✗ *Failure mode:* Local surface normals at creases create micro-shadows even in good lighting
✗ *Failure mode:* Digit '8' creased across middle → looks like two separate characters
🎛 *Parameters:* Crumple intensity: [0=none, 1=light, 2=medium, 3=heavy]; crease count: Poisson(λ by intensity)
🔧 *Augmentation:* Crumple mesh warp (Augraphy BadV2 / custom TPS warp); white stress line overlay

▸ **Fold Lines (Tri-fold / Bi-fold / Mailing Fold)** ● HIGH
• Tri-fold (letter-size folded in thirds): 2 parallel fold lines
• Bi-fold: 1 central fold line
• Diagonal fold: one corner folded over
• Dog-eared corner: corner fold exposing blank back
• Binding-edge curl from notebook/register
↳ *Real-world example:* Invoice mailed in envelope: classic tri-fold with 2 fold lines crossing text
↳ *Real-world example:* Delivery challan corner dog-eared: top-right field partially folded behind
✗ *Failure mode:* Fold line through amount: digit at fold is obscured by shadow or mechanical stress
✗ *Failure mode:* Dog-eared corner hides field that was near paper edge
🎛 *Parameters:* Fold type: categorical; fold position: fractional along page; shadow width: Uniform[2,8]px
🔧 *Augmentation:* Thin dark line at fold position + slight brightness drop in fold shadow region

▸ **Rolled / Curled Document** ● HIGH
• Thermal receipt scroll-curl: top and bottom edges roll toward front face
• Rolled document stored in tube: cylindrical curvature when unrolled
• Page corner curl (bottom right most common)
• Multi-page curl from staple tension
↳ *Real-world example:* Petrol receipt from pocket: both ends curled up 15mm
↳ *Real-world example:* Banked cheque/instrument from storage roll
✗ *Failure mode:* Curled edges go out of focus → fields near edges blurred
✗ *Failure mode:* Curled edge reflects light differently → brightness gradient at edges
🎛 *Parameters:* Curl radius: Uniform[20,100]mm; affected edge length: Uniform[10,40]% of page length
🔧 *Augmentation:* Cylindrical warp at edges; corresponding DOF blur

▸ **Torn / Damaged Edges** ◑ MEDIUM
• Edge torn irregularly: content near torn edge partially missing
• Corner torn off: if invoice number or date in corner, field missing
• Punch holes through text (binder-punched)
• Staple rust mark + paper tear around staple
• Perforated edge (from register / cheque book): decorative tear pattern
↳ *Real-world example:* Receipt torn partially when removing from roll: bottom row of text missing
↳ *Real-world example:* Invoice three-hole punched: punch goes through rightmost column header
✗ *Failure mode:* Torn corner: if date or invoice number in corner → field absent
✗ *Failure mode:* Punch hole through digit: '8' becomes '0' or isolated arc
🎛 *Parameters:* Tear probability: 10%; tear position: edge-weighted; hole punch: 5% probability at binder margin
🔧 *Augmentation:* Irregular edge mask; circular occlusion mask for punch holes

### Surface Contamination & Staining ● HIGH

▸ **Liquid Stains (Water / Coffee / Oil)** ● HIGH
• Water stain: tide mark ring, paper warped within stain area
• Coffee / chai stain: brown translucent patch with darker ring
• Oil / ghee stain (common in food trade): translucent greasy patch, text shows through but contrast reduced
• Ink spill (pen exploded): solid opaque blot
• Paint or chemical splash (construction / manufacturing)
↳ *Real-world example:* Restaurant supply invoice: circular chai stain over item description column
↳ *Real-world example:* Construction materials invoice: cement dust + water stain across total area
✗ *Failure mode:* Oil stain: paper translucent in stain area → background shows through, contrast lost
✗ *Failure mode:* Ink blot: fully occludes characters in its footprint
✗ *Failure mode:* Water tide mark: appears as false horizontal line → confused with table rule
🎛 *Parameters:* Stain type: categorical; position: Uniform(image area); area: LogNormal(5,2)% of page
🔧 *Augmentation:* Stain texture overlay (from real stain image library); opacity: Uniform[0.3,0.9]

▸ **Dust, Dirt & Smudges** ◑ MEDIUM
• Fine dust layer: overall contrast reduction, especially in shadow areas
• Fingerprint smudge (oily): partial smear of ink, swirl pattern
• Rubber / eraser smear: grey streaky mark
• Coal dust / soot (industrial): heavy darkening in patches
• Sand / grit particles: appear as small dark dots on scanner
↳ *Real-world example:* Old stored invoice covered in fine dust: overall low contrast image
↳ *Real-world example:* Fingerprint smudge over vendor GSTIN: partial character occlusion
✗ *Failure mode:* Fingerprint swirl pattern adds textured noise to character region
✗ *Failure mode:* Soot patch fully obscures a field like a black rectangle
🎛 *Parameters:* Dust density: Uniform[0,0.02] per pixel; smudge probability: 20%; smudge area: Uniform[1,8]% of page
🔧 *Augmentation:* Random dot noise; Gaussian smear mask; soot patch overlay

▸ **Rubber Stamp Artefacts** ● HIGH
• PAID / CANCELLED / APPROVED stamps: solid ink over field areas
• Partial stamp (ink running out): faded or incomplete impression
• Rotated stamp: not aligned with document orientation
• Multiple overlapping stamps
• Stamp bleeding / feathering on absorbent paper
• Digital stamp (printed) vs physical stamp impression
↳ *Real-world example:* Invoice with PAID stamp in red, partially over total amount
↳ *Real-world example:* Customs cleared stamp rotated 30°, bleeding ink on cheap paper
✗ *Failure mode:* PAID stamp over amount field: critical field partially or fully occluded
✗ *Failure mode:* Ink bleed from stamp creates false strokes near adjacent characters
✗ *Failure mode:* Multiple stamps: layered opaque regions — ground truth field may be fully lost
🎛 *Parameters:* Stamp type: categorical (PAID/CANCELLED/APPROVED/RECEIVED/ORIGINAL); position: realistic (near total or top-right); rotation: Uniform[-15°,15°]
🔧 *Augmentation:* Stamp texture overlay from stamp image library; ink bleed: Gaussian blur at stamp edge

### Paper Age & Degradation Over Time ● HIGH

▸ **Yellowing / Browning (Acidic Paper)** ● HIGH
• Uniform yellowing: paper colour shifts from white toward cream/tan
• Edge yellowing faster than centre: gradient from edges inward
• Foxing spots: irregular brown spots (mold/oxidation), 2–15mm diameter
• Bleaching in light-exposed areas (window fade): horizontal fade band
↳ *Real-world example:* 5-year-old invoice from physical file: paper now cream-coloured, black ink contrast reduced
↳ *Real-world example:* Foxing on 8-year-old carbon copy: brown spots scattered across surface
✗ *Failure mode:* Reduced ink-paper contrast: thin strokes (commas, periods, decimal points) disappear
✗ *Failure mode:* Foxing spots overlay characters: spots >5mm can obscure a digit
🎛 *Parameters:* Age category: [new=0, 1-2yr, 3-5yr, 5-10yr, 10yr+]; yellowing: hue shift +Uniform[0,30] toward tan; foxing count: Poisson(age_factor)
🔧 *Augmentation:* Colour matrix toward yellowing tone; random elliptical brown spots at varying opacity

▸ **Thermal Paper Fade** ● HIGH
• Partial fade: bottom third fades first (heat exposure while stored)
• Full fade: extremely old thermal → entire print nearly invisible
• Reversed thermal: heat re-activated nearby area → black background, light text
• Selective fade: areas near creases fade faster
• Fade pattern from plastic bag contact (chemical reaction)
↳ *Real-world example:* 3-year-old petrol station receipt: bottom half almost blank
↳ *Real-world example:* Receipt stored in hot car glove box: reversed thermal, dark background with light text ghost
✗ *Failure mode:* Partial fade: lower fields (often total) unreadable → exactly the most important information
✗ *Failure mode:* Reversed thermal: model trained on dark-text-on-white fails completely
🎛 *Parameters:* Fade gradient direction: Uniform[top, bottom, all]; fade intensity: Uniform[0.1,0.9]; reversal probability: 5%
🔧 *Augmentation:* Brightness gradient mask; threshold inversion for reversed thermal

▸ **Carbon Copy / Manifold Paper** ◑ MEDIUM
• Third copy (often blue or faint purple): significantly lower contrast than original
• Misaligned carbon impression: text shifted relative to pre-printed form
• Smeared carbon: hand pressure during writing smears impression laterally
• Partial carbon transfer: some characters lighter than others
• Multiple copy colours: white (original) / yellow (copy 2) / pink (copy 3)
↳ *Real-world example:* Handwritten goods receipt: pink third copy, contrast very low
↳ *Real-world example:* Carbon invoice: writer pressed harder on upper half — lower half fields faint
✗ *Failure mode:* Low contrast carbon: entire document near threshold → small characters unreadable
✗ *Failure mode:* Misalignment: handwritten values not aligned with printed field boxes
🎛 *Parameters:* Copy tier: [original, 2nd, 3rd]; contrast multiplier: [1.0, 0.7, 0.45]; colour tint: categorical
🔧 *Augmentation:* Contrast reduction; tint application; slight shift offset

▸ **Water Damage & Mould** ◑ MEDIUM
• Warped / wavy paper from water exposure: non-flat surface in image
• Tide marks: ring stains from water soaking and drying
• Ink run / bleeding: water causes ink to bleed radially from characters
• Mould patches: fuzzy grey-green texture patches obscuring content
• Paper transparency: very wet areas become translucent → background visible
↳ *Real-world example:* Invoice from flooded warehouse: tide marks across middle third, ink bleed on all fields
↳ *Real-world example:* Old godown document: mould patches over two line items
✗ *Failure mode:* Ink bleed: character strokes spread outward → characters merge with neighbours
✗ *Failure mode:* Mould patches: opaque texture over arbitrary regions → information loss
🎛 *Parameters:* Damage type: categorical; affected area: Uniform[5,60]% of document
🔧 *Augmentation:* Warp mesh; ring stain overlay; ink bleed simulation; mould texture overlay

---

## CAT 05 — ✍ Handwriting & Human Annotation Artefacts

Human intervention leaves diverse ink traces on documents: corrections, annotations, signatures, stamps, and filled-in fields. Each type requires the VLM to distinguish original printed content from superimposed handwritten content, and to correctly identify which value is authoritative.

### Handwritten Field Values ● HIGH

▸ **Fully Handwritten Document (No Print)** ● HIGH
• Ruled/lined paper: lines interfere with handwritten text baseline detection
• Blank plain paper: no visual structure cues
• Preprinted form partially filled by hand: hybrid content
• Writing quality spectrum: clear neat → fast casual → hurried illegible
• Multiple writers in same document (passed between people)
↳ *Real-world example:* Small kirana shop: fully handwritten bill on ruled notebook paper
↳ *Real-world example:* Labour contractor: handwritten muster roll with different people's names in different handwritings
✗ *Failure mode:* Ruling lines create false baselines → model misreads line as character stroke
✗ *Failure mode:* Multiple writers: inconsistent character forms for same digit → normalisation failure
🎛 *Parameters:* Handwriting quality: [neat, moderate, hurried]; writer count: Poisson(1.5); paper type: categorical
🔧 *Augmentation:* Handwriting synthesis (IAM/Hindi HTR datasets); ruling line overlay

▸ **Handwritten Corrections / Overwriting** ● HIGH
• Single digit crossed out and corrected above/beside it
• Entire row struck through with horizontal line; new row written nearby
• Amount overwritten: original printed amount crossed out, new amount written
• Correction fluid (Whitener / Tipp-Ex) applied: white patch over original, new value on top
• Pencil amendment: lighter, erasable, sometimes partially erased
• Ink pen amendment with initialling (authorised correction)
↳ *Real-world example:* Invoice: printed total ₹45,000 crossed out; ₹47,500 written in pen beside it
↳ *Real-world example:* Whitener applied over wrong date; new date written in blue ballpoint
✗ *Failure mode:* Two values for same field: model must choose the correction, not the original
✗ *Failure mode:* Correction fluid patch appears as white rectangle → if under-exposed looks like blank field
✗ *Failure mode:* Crossed-out value still partially readable → model may extract wrong (original) value
🎛 *Parameters:* Correction type: categorical; correction position: adjacent/above/in-place; original visibility: Uniform[0,0.6]
🔧 *Augmentation:* Strikethrough overlay; whitener patch; handwritten value synthesis at correction location

▸ **Margin Annotations & Notes** ◑ MEDIUM
• Reviewer notes in margin ('Check this', 'Query raised')
• Account code written in margin next to line items
• Arrowed annotation pointing to a specific field
• Circled amounts with query marks
• Sticky note attached to document edge (partially covering content)
↳ *Real-world example:* Auditor's red pen: circles around disputed amount, '?' in margin
↳ *Real-world example:* Finance team: GL code 4001 written next to each line item
✗ *Failure mode:* Margin annotation '4001' extracted as part of amount column
✗ *Failure mode:* Sticky note covers vendor name area
🎛 *Parameters:* Annotation probability: 25%; position: margin (70%) or on-document (30%); ink colour: categorical
🔧 *Augmentation:* Handwritten text synthesis at margin positions; sticky note overlay

### Signatures & Authorisation Marks ● HIGH

▸ **Signature Over or Near Fields** ● HIGH
• Signature in designated signature box: no content interference
• Signature spills outside box: overlaps adjacent field
• Signature directly over authorised amount or date
• Digital signature block: distinct visual style
• Initials (monogram) rather than full signature
• Multiple signature blocks (approver 1, approver 2)
↳ *Real-world example:* Purchase manager signature that extends left into 'Authorised Amount' field
↳ *Real-world example:* CFO initial 'RK' written in blue ink directly over printed date
✗ *Failure mode:* Signature strokes add cursive noise over character regions
✗ *Failure mode:* Signature interpreted as part of field value → corrupted extraction
🎛 *Parameters:* Signature style: [simple, complex, illegible]; overflow probability: 30%; ink colour: blue (60%), black (35%), red (5%)
🔧 *Augmentation:* Signature synthesis; spatial placement with controlled overflow

▸ **Rubber Stamp vs Handwritten Overlap Distinction** ● HIGH
• Both stamp and handwritten value in same region
• Stamp ink and handwritten ink same colour → visually inseparable
• Stamp over printed field, handwritten value beside it
↳ *Real-world example:* RECEIVED stamp in black ink, below which date written in same black ink: model must separate
✗ *Failure mode:* Model cannot distinguish stamp text from handwritten text → may extract stamp text as field value
🎛 *Parameters:* Co-occurrence probability: 20%; ink colour match: 40%
🔧 *Augmentation:* Layered stamp + handwriting synthesis

---

## CAT 06 — 🖨 Scanner, Reproduction & Digital Artefacts

Documents reach the VLM not just from direct camera capture but through flatbed scanners, photocopiers, fax machines, and digital re-imaging pipelines. Each introduces a distinct class of artefacts that differ fundamentally from camera capture artefacts.

### Scanner-Specific Artefacts ● HIGH

▸ **Scan Line Artefacts** ● HIGH
• Horizontal white or dark line from CCD sensor failure
• Periodic scan lines from dirty scanner glass (horizontal streaks)
• Scan glitch band: random-noise horizontal strip from CCD read error
↳ *Real-world example:* Periodic faint horizontal lines every 50px from dust on scanner glass
✗ *Failure mode:* Dark scan line crosses text row → characters in that row partially occluded
🎛 *Parameters:* Line frequency: Poisson(0.5) per image; line width: Uniform[1,4]px; intensity: Uniform[0.2,0.8]
🔧 *Augmentation:* Horizontal line overlay at random y-positions

▸ **Bleed-Through (Thin Paper)** ● HIGH
• Text from document back visible at low opacity
• Reversed (mirrored) text appearing through from back
• Bleed-through intensity varies with paper weight (50gsm vs 90gsm)
• Bleed-through from adjacent page in book scanner
↳ *Real-world example:* Thin 60gsm invoice paper: back side amounts bleed through at ~25% opacity (reversed)
↳ *Real-world example:* Multi-page delivery book: page N+1 text bleeds into page N scan
✗ *Failure mode:* Reversed bleed text creates mirror-image characters → mistaken for real characters
✗ *Failure mode:* Bleed-through numbers near field regions create false digit candidates
🎛 *Parameters:* Bleed opacity: Uniform[0.05,0.35] (conditional on paper weight <70gsm); horizontal flip applied
🔧 *Augmentation:* Flipped document overlay at low alpha

▸ **Moiré Pattern** ◑ MEDIUM
• High-frequency moiré from scanning printed halftone documents
• Low-frequency colour moiré from RGB misalignment
• Directional moiré aligned with document content angle
↳ *Real-world example:* Newspaper cutting attached to invoice: halftone pattern creates moiré with scanner
✗ *Failure mode:* Moiré pattern creates regular texture that breaks character boundaries in affected regions
🎛 *Parameters:* Moiré frequency: Uniform[0.03,0.1] cycles/px; angle: Uniform[0°,90°]; amplitude: Uniform[10,40]
🔧 *Augmentation:* Sine wave amplitude modulation of brightness

▸ **Flatbed Lid Not Closed (Open-Lid Scan)** ◑ MEDIUM
• Ambient light enters: uneven illumination from sides
• Heavy dark region from open lid over parts of document
• If hand-held for thick document: hand and arm visible
↳ *Real-world example:* Thick invoice book scanned without pressing lid: pages bulge; ambient light on right side
✗ *Failure mode:* Dark region from open lid on right side reduces contrast of rightmost column
🎛 *Parameters:* Open-lid probability: 10%; shadow region: Gaussian falloff from right or top edge
🔧 *Augmentation:* Radial dark gradient from one edge

### Photocopy & Fax Artefacts ● HIGH

▸ **Photocopy Generation Loss** ● HIGH
• 1st generation copy: slight contrast increase, minor noise
• 2nd generation copy (copy of copy): significant character thickening/thinning
• 3rd+ generation: severe degradation, halftone dithering, character merging
• Misaligned copy: document skewed on copier glass
• Reverse-side show-through on copy (thinner paper used)
↳ *Real-world example:* 3rd-generation photocopy of old invoice: characters almost touching, bold strokes bleed together
↳ *Real-world example:* Slightly skewed copy: text lines not horizontal
✗ *Failure mode:* Char thickening (2nd gen): '1' becomes wider → looks like 'l' or 'I'
✗ *Failure mode:* Char merging (3rd gen): 'rn' looks like 'm'; adjacent digits merge
🎛 *Parameters:* Generation: [1,2,3,4]; threshold shift per generation; dithering for gen 3+
🔧 *Augmentation:* Successive threshold + noise pipeline; character erosion/dilation

▸ **Fax Transmission Artefacts** ◑ MEDIUM
• Binary (black/white only) image at 200 DPI
• Horizontal transmission noise bands
• Character dropout: random pixel inversion in noise bands
• Fax header/footer bar (sender ID, date, page number) from receiving machine
• Multiple fax pages with varying quality
↳ *Real-world example:* Old invoice sent by fax: binary image, horizontal noise bands in mid-section
↳ *Real-world example:* Fax header: 'From: VENDOR FAX 044-XXXX  14/03/2024  Page 1 of 2' at top of image
✗ *Failure mode:* Fax header extracted as document header → date field extracts fax date not invoice date
✗ *Failure mode:* Noise band pixel inversions: black character stroke becomes white gap
🎛 *Parameters:* DPI: 200; binary threshold: Otsu; noise band count: Poisson(2); header probability: 70%
🔧 *Augmentation:* Binary thresholding; horizontal noise bands; fax header text overlay

▸ **Colour Copier / MFP Artefacts** ○ LOW
• Cyan/Magenta/Yellow registration misalignment: colour fringing on character edges
• Drum streaks: faint vertical line every N pixels
• Low toner: grey fade in patches
• Toner clumping: small black specks near characters
↳ *Real-world example:* Office MFP copy of invoice: faint drum streak line every 90mm on the page
✗ *Failure mode:* Low toner patches reduce contrast in affected areas; drum streaks resemble column rules
🎛 *Parameters:* Drum streak: periodic vertical line at 90mm intervals; probability 15% for MFP copies
🔧 *Augmentation:* Periodic vertical line; local contrast reduction patch

### Digital Image Processing Artefacts ◑ MEDIUM

▸ **Screenshot / Screen Capture Artefacts** ◑ MEDIUM
• Monitor pixel grid visible at high magnification (RGB sub-pixel layout)
• Anti-aliasing on screen text: grey fringe around characters
• Screen glare from photographer's own reflection
• Multiple monitors: bezel visible between two document sections
• HiDPI / Retina: very fine subpixel rendering
↳ *Real-world example:* Invoice management portal screenshot: text anti-aliasing creates light grey halo
✗ *Failure mode:* Anti-aliasing halos reduce sharpness; grey fringe may break thin strokes
🎛 *Parameters:* Anti-alias sigma: Uniform[0.3,0.8]px; sub-pixel RGB fringe: probability 20%
🔧 *Augmentation:* Sub-pixel RGB offset; slight Gaussian blur for AA simulation

▸ **Lossy Compression Cascade (WhatsApp / Email)** ● HIGH
• WhatsApp image compression: quality aggressively reduced (50–70%)
• Multiple re-compression events: forwarded WhatsApp → screenshot → WhatsApp
• HEIC to JPEG conversion loss
• Email inline image compression
• Telegram high-quality mode vs compressed mode
↳ *Real-world example:* Invoice photographed → sent via WhatsApp → recipient screenshots → forwards again: 3× compression
↳ *Real-world example:* Vendor emails JPEG invoice at 72 DPI for screen viewing: prints at very low resolution
✗ *Failure mode:* Cascaded compression: DCT block artifacts become severe; character strokes break at 8×8 block boundaries
✗ *Failure mode:* 72 DPI JPEG: if printed text was 8pt, this becomes ~5px tall → unreadable
🎛 *Parameters:* Compression chain length: Poisson(1.5); quality per step: Uniform[50,75]
🔧 *Augmentation:* Sequential JPEG re-encode at random quality values

---

## CAT 07 — 🗺 Geographic & Location Diversity

Where in India a document is captured determines the ambient lighting spectrum, common background surfaces, typical environmental hazards, and even what the document looks like (local vendors use local format conventions). Location diversity is often overlooked in synthetic data but critically determines generalization across the country's enormous range of business environments.

### Business Environment Type ● HIGH

▸ **Rural / Village Business (Kirana / Mandi)** ● HIGH
• Single-room shop or open-air stall: harsh outdoor or minimal indoor light
• Documents often handwritten on notebook paper or pre-printed pads
• Shared surfaces: documents placed on sacks, crates, weighing scale platform
• Phone used: entry-level, often single-camera, older model
• Environmental: dust, humidity, outdoor noise in image (wind blur)
↳ *Real-world example:* Kirana shop daily delivery challan: hand-written on NCR pad, photographed on jute sack
↳ *Real-world example:* Mandi invoice photographed on corrugated iron sheet background
✗ *Failure mode:* Sack/jute texture bleeds through thin NCR paper
✗ *Failure mode:* Entry-level phone + dim light: high noise, soft focus
🎛 *Parameters:* Light level: Uniform[50,300] lux; background: rural surface set; phone tier: budget

▸ **Small Urban Shop / SME Office** ● HIGH
• Cramped space: documents photographed with clutter in background
• Fluorescent tube lighting (often aging)
• Mix of printed invoices and handwritten additions
• Documents may be fan-folded and stored in small spaces
• Phone: mid-range, 1-3 years old
↳ *Real-world example:* Fabric shop invoice: photographed on glass counter with fabric rolls visible behind
↳ *Real-world example:* Auto parts shop: invoice on steel shelf, parts catalogue visible in background
✗ *Failure mode:* Glass counter: reflection from overhead tube light creates glare on document
✗ *Failure mode:* Patterned fabric behind document bleeds through if thin paper
🎛 *Parameters:* Light level: Uniform[150,600] lux; background: urban shop surface set

▸ **Large Enterprise / Corporate Office** ◑ MEDIUM
• Well-lit (LED panels): good capture conditions
• Document scanner available: flatbed scan likely
• Printed invoices on high-quality paper
• Phone: flagship or mid-high range
• Documents may have been digitally generated (PDF printed) — high print quality
↳ *Real-world example:* MNC procurement team: A4 printed invoice scanned on HP MFP
↳ *Real-world example:* Finance controller: iPhone photograph of document on white desk
✗ *Failure mode:* Primarily scanner artefacts; glossy paper glare in phone capture
🎛 *Parameters:* Light level: Uniform[400,800] lux; scanner probability: 40%; phone tier: mid-high

▸ **Outdoor / Field Capture (Logistics / Construction)** ● HIGH
• Direct sunlight: harsh glare, deep shadows
• Documents on vehicle: bonnet, seat, dashboard
• Documents held by hand: finger occlusion likely
• Wind movement: slight motion blur
• Dusty / muddy environment: document may be dirty
• Varied background: road surface, vehicle, cargo, site hoardings
↳ *Real-world example:* Truck driver photographs challan on vehicle bonnet in midday sun
↳ *Real-world example:* Construction site supervisor photographs work order against site fence
✗ *Failure mode:* Specular hotspot from sunlight on white paper: wipes out fields
✗ *Failure mode:* Finger covering corner while holding document in wind
🎛 *Parameters:* Outdoor light: Uniform[5000,80000] lux; wind blur probability: 20%; background: outdoor set

▸ **Warehouse / Cold Storage / Industrial** ● HIGH
• Sodium or high-pressure sodium vapour lighting: orange cast
• Forklift / rack shadows: irregular dark regions
• Damp or cold environment: condensation on document
• Heavy dust: document and air both dusty
• Documents may be laminated for durability
• Confined space: wide-angle forced, distortion present
↳ *Real-world example:* Cold storage delivery note: condensation on document surface creating specular sheen
↳ *Real-world example:* Godown under sodium lamps: entire image in orange monochrome
✗ *Failure mode:* Condensation creates small refractive lenses on document surface → local distortions
✗ *Failure mode:* Sodium cast: monochromatic effectively → colour-based field cues useless
🎛 *Parameters:* Light type: sodium (60%) or LED (40%) for industrial; condensation probability: 30% cold storage

### Climate & Seasonal Conditions ◑ MEDIUM

▸ **Monsoon / Rainy Season Effects** ◑ MEDIUM
• High humidity: paper swells, ink may smear
• Water droplets on document surface: refractive lenses
• Camera lens fogging: slight overall blur + reduced contrast
• Water-stained documents from brief rain exposure
• Dampness-induced paper curl
↳ *Real-world example:* Outdoor delivery receipt in Mumbai monsoon: water droplets on paper, slight lens fog
✗ *Failure mode:* Water droplets: 2–5mm refractive distortions → characters under droplets appear magnified/distorted
✗ *Failure mode:* Lens fog: general contrast reduction across image
🎛 *Parameters:* Droplet count: Poisson(monsoon season factor × 10); fog probability: 15%
🔧 *Augmentation:* Refractive droplet distortion map; contrast reduction for lens fog

▸ **Extreme Heat / Desert Conditions** ○ LOW
• Mirages / heat shimmer if document photographed from distance outdoors
• Thermal paper activated by heat: darkening
• Paper dry-brittle: more prone to cracking at fold lines
↳ *Real-world example:* Rajasthan transport challan: thermal paper partially activated from heat in truck cab
✗ *Failure mode:* Partially activated thermal: dark background regions where heat affected

---

## CAT 08 — 🗂 Multi-Document Composition & Frame Artefacts

Real capture events frequently include more than one document in the frame. This creates segmentation challenges that are strictly non-content: the VLM must correctly identify which document is the target and what constitutes its boundary, independent of what any document says.

### Multiple Documents in Single Frame ● HIGH

▸ **Side-by-Side (Adjacent, Non-Overlapping)** ● HIGH
• Two invoices placed side by side on flat surface
• Invoice adjacent to PO on same desk
• Multiple receipts fanned out
• Document stack where each document's edge is visible
↳ *Real-world example:* Accountant photographs invoice + supporting PO together for single submission
✗ *Failure mode:* Fields from adjacent document near edge → extracted as part of target document
✗ *Failure mode:* Crop tool must identify target correctly
🎛 *Parameters:* Adjacent doc count: Poisson(0.5); gap: Uniform[0,30]mm
🔧 *Augmentation:* Second document layer placement

▸ **Partially Overlapping Documents** ● HIGH
• One document partially on top of another
• Envelope partially covering lower part of invoice
• Delivery note slid under invoice, edges sticking out
↳ *Real-world example:* Payment advice resting on top of invoice: covers bottom 30% of invoice
✗ *Failure mode:* Top document obscures fields on bottom document; segmentation needed
🎛 *Parameters:* Overlap fraction: Uniform[0.05,0.35]; position: edge-weighted
🔧 *Augmentation:* Overlapping layer compositing with correct occlusion

▸ **Document in Envelope or Folder** ◑ MEDIUM
• Invoice partially removed from envelope: envelope edge visible
• Document in plastic sleeve: reflection + slight colour shift
• Document in file folder: folder binding/colour visible at edges
• Poly bag wrapping: plastic distortion and glare
↳ *Real-world example:* Invoice half-pulled from envelope: left half of document obscured by envelope interior
✗ *Failure mode:* Envelope obscures left or right half of document: fields in that region absent
🎛 *Parameters:* Envelope obscured fraction: Uniform[0,0.4]
🔧 *Augmentation:* Envelope interior layer overlay

### Document Boundary & Edge Artefacts ● HIGH

▸ **Missing / Out-of-Frame Document Edges** ● HIGH
• One edge of document outside camera frame: fields near that edge missing
• Two edges outside frame: severely cropped
• Document tilted so corners are outside frame
• Panoramic partial capture: only middle section in frame
↳ *Real-world example:* Rushing to photograph large A3 document with phone: right edge not in frame
✗ *Failure mode:* Right edge missing: rightmost column (often amount/tax) absent
✗ *Failure mode:* Top edge missing: header fields (invoice number, date) absent
🎛 *Parameters:* Missing edge probability per side: 15%; missing fraction: Uniform[0.02,0.25]
🔧 *Augmentation:* Crop-frame simulation; partial document compositing

▸ **Document Shadow on Adjacent Surface** ◑ MEDIUM
• Document casts hard shadow onto adjacent document
• Shadow of document edge creates dark band across neighbouring content
• Self-shadow of curled document edge
↳ *Real-world example:* Invoice casts sharp shadow onto adjacent PO: PO fields in shadow area darker
✗ *Failure mode:* Shadow band reduces contrast on adjacent document fields
🎛 *Parameters:* Shadow direction: from ambient light direction; shadow density: Uniform[0.3,0.7]
🔧 *Augmentation:* Hard shadow polygon from document geometry

---

## CAT 09 — 🖨 Print Quality & Ink/Toner Conditions

The quality of the original document print — independent of how it is captured — introduces the baseline legibility challenge. Poor print quality is extremely common in India's SME sector where documents are printed on aging inkjet printers, dot-matrix machines, or typewriters.

### Inkjet Print Conditions ● HIGH

▸ **Low Ink / Empty Cartridge** ● HIGH
• Horizontal banding: alternating printed and blank stripes from depleted nozzles
• Colour shift: when one colour cartridge depleted in colour printer
• Partial text: alternating printed/blank rows within a line of text
• Faded print in one colour: amount in black fine, table borders missing (blue depleted)
↳ *Real-world example:* Invoice from vendor with dying black cartridge: every alternate pixel row missing in text
✗ *Failure mode:* Banding through text: characters appear dashed (as if dot pattern) → individual strokes unclear
🎛 *Parameters:* Nozzle dropout probability: 20% (aging printer); stripe width: Uniform[1,3]px
🔧 *Augmentation:* Horizontal banding mask (alternating rows)

▸ **Ink Smear / Wet Print** ● HIGH
• Immediate handling after print: lateral smear in direction of hand movement
• Inkjet bleed on absorbent paper: ink spreads radially from characters
• Colour inkjet on glossy: beads up instead of absorbing → irregular coverage
↳ *Real-world example:* Invoice printed at maximum speed on cheap paper: ink not dry, bottom row smeared by picker
✗ *Failure mode:* Ink bleed: digit strokes widen; adjacent digits may touch
🎛 *Parameters:* Smear direction and magnitude: Uniform[0,8]px; bleed radius: Uniform[0,2]px
🔧 *Augmentation:* Directional motion smear; radial Gaussian expansion of ink pixels

### Laser / Toner Print Conditions ◑ MEDIUM

▸ **Toner Density Variation** ◑ MEDIUM
• Low toner: faded uniform print, especially in solid fill areas
• Toner clumping: small dark specks adjacent to characters
• Ghosting: faint repeated print at regular vertical interval (drum memory)
• Toner scatter: micro-specks around characters from static
↳ *Real-world example:* Old laser printer: ghosting of previous page content visible faintly below current content
✗ *Failure mode:* Ghosting: previous page's amounts appear as faint values near current fields
✗ *Failure mode:* Toner clumps: small dots near characters create false strokes
🎛 *Parameters:* Toner level: Uniform[20,100]%; ghost offset: 2cm below original; ghost opacity: Uniform[0.05,0.2]
🔧 *Augmentation:* Faded print simulation; ghost overlay at offset; speckle noise

### Dot-Matrix & Typewriter Print ● HIGH

▸ **Dot-Matrix / Impact Printer** ● HIGH
• Visible dot matrix: characters are grids of ink dots, not solid strokes
• Worn ribbon: reduced ink density, lighter print
• Multi-part form: dots thinner on 3rd/4th copy
• Pin misalignment: occasional character appears slightly double-struck
• Tractor-feed perforations at margins
↳ *Real-world example:* Old wholesale distributor still uses dot-matrix for multi-part invoices
↳ *Real-world example:* Bank challan from rural branch: dot-matrix on pre-printed form
✗ *Failure mode:* Low-res dot matrix characters: '8' and '9' may look similar at small sizes
✗ *Failure mode:* Tractor perforations at page margins: round holes along edge
🎛 *Parameters:* DPI: Uniform[72,144]; dot visibility: explicit dot grid for low DPI; ribbon wear: Uniform[0,0.5]
🔧 *Augmentation:* Dot-matrix character rendering at low effective DPI

▸ **Typewriter Print** ◑ MEDIUM
• Uniform character width (monospace): all characters same width including narrow ones
• Uneven key pressure: some characters darker, some lighter
• Character alignment: slight vertical misalignment between characters
• Ribbon age: fading across document (top to bottom as ribbon advances)
• Typed values on pre-printed form: typed text must align with form fields
• Over-typed correction: character typed twice → double-impression
↳ *Real-world example:* Government form filled on typewriter: typed values slightly misaligned with pre-printed boxes
✗ *Failure mode:* Over-typed correction: two character impressions overlapping → unreadable
✗ *Failure mode:* Misalignment with form boxes: typed value outside expected region
🎛 *Parameters:* Pressure variation: Uniform[0.6,1.0] per character; alignment jitter: Uniform[-3,3]px
🔧 *Augmentation:* Per-character contrast variation; vertical jitter

---

## CAT 10 — 🎨 Colour, Contrast & Tonal Artefacts

Tonal characteristics of the captured image — independent of lighting conditions — determine the baseline contrast available for text extraction. Colour casts, exposure errors, and gamma issues are among the most common reasons a visually 'acceptable' image still fails automated extraction.

### Exposure & Dynamic Range Issues ● HIGH

▸ **Overexposure (Blown Highlights)** ● HIGH
• Uniform overexposure: entire document too bright, light ink invisible
• Local overexposure: specific area near window or light source blown out
• HDR failure: bright window in background forces underexposure of document
↳ *Real-world example:* Invoice photographed against bright window: document silhouette, no text visible
✗ *Failure mode:* Blown highlights: white paper + light ink (pencil, light blue) both saturate → total loss
✗ *Failure mode:* HDR background priority: document 2-3 stops underexposed
🎛 *Parameters:* Exposure offset: Uniform[-2, +2] EV; bloom on saturated regions: Gaussian spread
🔧 *Augmentation:* Gamma curve manipulation; additive white channel saturation

▸ **Underexposure (Dark Image)** ● HIGH
• Overall dark image: all tones shifted down
• Shadow crushing: dark areas go fully black → any dark ink on dark background lost
• Loss of detail in already-dark areas (handwritten black on grey paper)
↳ *Real-world example:* Low ambient light + phone did not activate flash: invoice 2 stops underexposed
✗ *Failure mode:* Shadow crushed: ink in fold shadows completely lost
✗ *Failure mode:* Dark stamp on dark-paper background: invisible
🎛 *Parameters:* Exposure offset: Uniform[-1.5, 0]; shadows crushed at < Uniform[10,40]/255
🔧 *Augmentation:* Gamma darkening; shadow crush (clamp low values to 0)

▸ **Colour Channel Clipping** ◑ MEDIUM
• Red channel saturated: red stamps / inks appear as solid filled rectangles
• Blue channel saturated: blue ink pen values clipped → loss of thin strokes
• Green channel noise dominant in low light
↳ *Real-world example:* Red-ink handwritten correction: red channel clipped → large red region, no internal detail
✗ *Failure mode:* Clipped red channel: handwritten correction is solid red blob → content unreadable
🎛 *Parameters:* Channel clip point: Uniform[200,255] per channel; probability: 20% for strong-coloured objects
🔧 *Augmentation:* Per-channel saturation clipping

### Colour Casts & White Balance Failures ● HIGH

▸ **Auto White Balance Failure** ● HIGH
• AWB locks on coloured background: document gets wrong tint
• AWB overcorrects for warm light: cold blue cast on document
• AWB fooled by large coloured logo: entire image shifted to compensate for logo colour
↳ *Real-world example:* Red banner behind document: AWB shifts blue to compensate → document appears cyan-tinted
✗ *Failure mode:* Cyan cast: red ink stamps appear dull; yellow paper looks green → ink-paper contrast changes
🎛 *Parameters:* Cast hue: Uniform[0°,360°]; cast saturation: Uniform[5,30]%; AWB failure probability: 15%
🔧 *Augmentation:* Hue rotation; saturation push in one direction

▸ **Manual White Balance Set for Wrong Scene** ○ LOW
• White balance set for daylight used indoors (tungsten): orange cast
• White balance set for tungsten used outdoors: blue cast
🎛 *Parameters:* Colour temperature error: Uniform[-2000,+2000]K
🔧 *Augmentation:* Colour temperature matrix transform

---

## CAT 11 — 🗃 Document Encapsulation, Wrapping & Protective Covering

Documents often reach the camera inside protective or organisational wrappers: plastic sleeves, lamination, folders, and poly bags all add a layer between the camera and the document surface, introducing their own optical artefacts.

### Transparent Enclosures ● HIGH

▸ **Lamination (PVC / Thermal)** ● HIGH
• Thick lamination: prismatic Newton's ring interference patterns
• Bubbles in lamination: small lens distortions at each bubble
• Scratched lamination surface: fine white scratches across document
• Yellowed old lamination: overall yellow-brown tint
• Lamination with specular reflection: strong glare across entire page
↳ *Real-world example:* Laminated vendor registration card: rainbow Newton's rings across GSTIN field
↳ *Real-world example:* Old laminated certificate: yellowed + scratched surface
✗ *Failure mode:* Newton's rings: colour fringe interferes with colour-coded fields
✗ *Failure mode:* Bubbles: local refractive distortion at each bubble location
✗ *Failure mode:* Scratches: white lines crossing text strokes
🎛 *Parameters:* Lamination type: categorical; bubble count: Poisson(3); scratch count: Poisson(5)
🔧 *Augmentation:* Newton's ring overlay; refractive bubble map; scratch lines

▸ **Plastic Sleeve / Poly Bag** ◑ MEDIUM
• Smooth poly bag: slight overall haze, small specular patches
• Crinkled poly bag: strong irregular refraction across document
• Green/tinted poly bag: colour cast
• Condensation inside poly bag: water droplets between bag and document
↳ *Real-world example:* Invoice in crinkled plastic file sleeve: text visible but with irregular warp
✗ *Failure mode:* Crinkled bag: irregular small distortions across text → characters appear wavy
🎛 *Parameters:* Bag crinkle level: [smooth, light, heavy]; tint: categorical; condensation probability: 20%
🔧 *Augmentation:* Irregular warp mesh; colour tint; condensation droplet map

▸ **Glass / Acrylic Cover** ○ LOW
• Document under glass paperweight: refraction at glass edge
• Framed document: document visible through glass frame with reflection
✗ *Failure mode:* Edge refraction of glass curves text near paperweight edge

### Physical Binding & Filing Artefacts ◑ MEDIUM

▸ **Binder / File Clip Shadow** ◑ MEDIUM
• Binder ring casting circular shadow on page near hole
• Bulldog clip shadow along top edge
• Pin/tack shadow if document pinned to wall
↳ *Real-world example:* Invoice in 3-ring binder: circular ring-holes and ring-shadow on left margin
✗ *Failure mode:* Ring hole occludes leftmost column in margin; ring shadow reduces contrast near holes
🎛 *Parameters:* Clip type: categorical; shadow width: Uniform[2,10]mm
🔧 *Augmentation:* Geometric shadow overlay near binding edge

▸ **Typewritten / Printed on Register (Bound Pages)** ◑ MEDIUM
• Gutter shadow near binding spine: inner margin darker
• Page curve near spine: text near spine goes slightly out of focus
• Adjacent pages visible if book not fully flat on scanner
↳ *Real-world example:* Bound invoice book photographed: inner margin shadowed, page curves near spine
✗ *Failure mode:* Gutter shadow: reduces contrast of leftmost column near binding
✗ *Failure mode:* Curve DOF: fields near spine blurred
🎛 *Parameters:* Spine shadow width: Uniform[10,30]mm; shadow intensity: Uniform[0.3,0.6]
🔧 *Augmentation:* Radial shadow gradient from one edge; gentle warp toward spine

---

## CAT 12 — ⚛ Compound Capture Condition Combinations

Real-world capture conditions never occur in isolation. A warehouse capture combines sodium-vapour cast, low light, handheld shake, and background clutter simultaneously. This category defines the most impactful compound scenarios that must be explicitly represented in training data as named scenario classes.

### Tier-1 Critical Compound Scenarios ● HIGH

▸ **Budget Phone + Low Light + Patterned Background** ● HIGH
• High ISO noise + JPEG compression + background texture bleed-through
↳ *Real-world example:* Entry-level phone, dim shop, document on chequered counter
✗ *Failure mode:* Noise + texture: no clean signal available; even human readers struggle
🎛 *Parameters:* Sample 3% of dataset from this compound
🔧 *Augmentation:* Budget phone model + ISO noise + background texture composite

▸ **Direct Sunlight Glare + Handheld Angle + Finger Occlusion** ● HIGH
• Specular hotspot + perspective distortion + corner/edge occlusion
↳ *Real-world example:* Field delivery staff: outdoor midday, tilted phone, thumb in corner
✗ *Failure mode:* Glare wipes out centre; distortion corrupts edges; thumb blocks corner
🎛 *Parameters:* Sample 2% of dataset
🔧 *Augmentation:* Glare mask + projective warp + finger overlay

▸ **Old Thermal Receipt + Fade + Curl + Crease** ● HIGH
• Thermal fade (partial) + scroll curl + fold crease across amount
↳ *Real-world example:* 2-year-old petrol receipt retrieved from wallet
✗ *Failure mode:* Three simultaneous content-obscuring mechanisms at critical field locations
🎛 *Parameters:* Sample 2% of dataset; conditional: only for receipt document type
🔧 *Augmentation:* Fade gradient + cylindrical curl warp + fold line overlay

▸ **Photocopy (3rd Gen) + Fax Header + Scanner Bleed-Through** ● HIGH
• Severe generation loss + fax transmission noise + reverse-side show-through
↳ *Real-world example:* Old invoice: photocopied, faxed, scanned back
✗ *Failure mode:* Characters nearly merged; fax header provides wrong date; mirror text adds noise
🎛 *Parameters:* Sample 1% of dataset
🔧 *Augmentation:* 3-stage pipeline: photocopy degradation → fax encode → scan with bleed

▸ **WhatsApp Cascade + Screenshot + Budget Phone Original** ● HIGH
• Original captured on budget phone → WhatsApp compressed → forwarded twice → screenshot
↳ *Real-world example:* Vendor sends invoice via WhatsApp; employee screenshots and forwards
✗ *Failure mode:* 4× compression cascade; final image extremely blocky with character-level artefacts
🎛 *Parameters:* Sample 3% of dataset
🔧 *Augmentation:* Sequential JPEG re-encode pipeline: Q=60 → Q=70 → Q=65 → Q=75

### Interaction Weighting Table ● HIGH

▸ **Sampling Weight Guidance for Compound Scenarios** ● HIGH
• Single non-content factor (baseline): 40% of dataset
• Two-factor compound (e.g., low-light + motion blur): 35% of dataset
• Three-factor compound: 18% of dataset
• Four or more factors (critical edge cases): 7% of dataset
💡 Within each tier, sample factors independently from their respective distributions. Ensure all 12 categories appear in at least 10% of samples. No sample should have zero non-content factors applied.
⚙ *Generator note:* Factor count sampled from: P(1)=0.40, P(2)=0.35, P(3)=0.18, P(4+)=0.07

---

## APPENDIX — Master Sub-Dimension Index

| Cat | Dimension | Sub-Dimension | Pri | Augmentation Approach |
|:---:|:---|:---|:---:|:---|
| C01 | Camera Sensor & Hardware Tier | Budget Smartphone (Sub-₹8,000) | HIGH | OpenCV JPEG re-encode at random Q; add Gaussian + Poisson noise; barrel distortion transform |
| C01 | Camera Sensor & Hardware Tier | Mid-Range Smartphone (₹8,000–₹25,000) | HIGH | Subtle double-exposure blend at low alpha; colour saturation boost |
| C01 | Camera Sensor & Hardware Tier | Flagship / High-End Smartphone (₹25,000+) | MEDIUM | Unsharp mask; Gaussian blur radial gradient from centre |
| C01 | Camera Sensor & Hardware Tier | Dual / Triple Camera Lens Selection | MEDIUM | Lens profile correction / distortion; DOF simulation via depth map |
| C01 | Shooting Posture & Handheld Stability | Non-Perpendicular Shooting Angle | HIGH | Projective/homography transform with randomised vanishing point |
| C01 | Shooting Posture & Handheld Stability | Camera-to-Document Distance | HIGH | Scale document within frame; crop to simulate partial visibility |
| C01 | Shooting Posture & Handheld Stability | Motion Blur (Handheld Shake) | HIGH | Linear motion kernel convolution; rotational kernel for rotation-blur |
| C01 | Shooting Posture & Handheld Stability | One-Handed Capture Artefacts | MEDIUM | Synthetic hand/finger mask overlays from a hand-image dataset |
| C01 | Autofocus & Depth-of-Field Artefacts | Missed Focus / Soft Focus | HIGH | Gaussian blur; lens PSF simulation (Airy disk) |
| C01 | Autofocus & Depth-of-Field Artefacts | Shallow Depth-of-Field (Curved / Folded Document) | HIGH | Depth-map based selective blur; cylindrical warp for curl simulation |
| C02 | Surface Texture & Pattern | High-Contrast Patterned Surface | HIGH | Background texture compositing at randomised alpha |
| C02 | Surface Texture & Pattern | Plain Dark Surface | HIGH | Dark background mat + optional glare hotspot overlay |
| C02 | Surface Texture & Pattern | Plain Light / White Surface | HIGH | Low-contrast background mat; shadow-only edge definition |
| C02 | Surface Texture & Pattern | Transparent / Translucent Surface | MEDIUM | Background compositing with blended scene |
| C02 | Surface Texture & Pattern | Fabric Surface (Lap / Bag / Clothing) | MEDIUM | Fabric texture at low alpha; edge contamination |
| C02 | Background Scene Complexity | Cluttered Environment in Background | HIGH | Scene compositing; synthetic background object placement |
| C02 | Background Scene Complexity | Other Documents in Frame | HIGH | Adjacent document layer compositing |
| C03 | Ambient Light Source Type | Fluorescent / CFL (Office / Shop) | HIGH | White balance shift; horizontal banding mask |
| C03 | Ambient Light Source Type | Sodium Vapour / Metal Halide (Warehouse / Factory) | HIGH | Colour matrix transform to simulate sodium spectrum |
| C03 | Ambient Light Source Type | Direct Sunlight (Outdoor / Near Window) | HIGH | Additive Gaussian glare mask; hard shadow polygon overlay |
| C03 | Ambient Light Source Type | Candlelight / Single Incandescent Bulb (Dim Interior) | HIGH | Poisson noise at high intensity; radial vignette mask |
| C03 | Ambient Light Source Type | Mixed Light Sources | MEDIUM | Gradient colour temperature blend across document |
| C03 | Glare, Reflection & Specular Artefacts | Glossy Paper Specular Reflection | HIGH | Additive specular mask with super-Gaussian profile |
| C03 | Glare, Reflection & Specular Artefacts | Phone Screen Reflection on Document | MEDIUM | Circular ring reflection overlay at low opacity |
| C03 | Glare, Reflection & Specular Artefacts | Venetian Blind / Grill Pattern Shadow | MEDIUM | Periodic stripe mask overlay |
| C04 | Mechanical Deformation | Crumpling (Wadded and Re-flattened) | HIGH | Crumple mesh warp (Augraphy BadV2 / custom TPS warp); white stress line overlay |
| C04 | Mechanical Deformation | Fold Lines (Tri-fold / Bi-fold / Mailing Fold) | HIGH | Thin dark line at fold position + slight brightness drop in fold shadow region |
| C04 | Mechanical Deformation | Rolled / Curled Document | HIGH | Cylindrical warp at edges; corresponding DOF blur |
| C04 | Mechanical Deformation | Torn / Damaged Edges | MEDIUM | Irregular edge mask; circular occlusion mask for punch holes |
| C04 | Surface Contamination & Staining | Liquid Stains (Water / Coffee / Oil) | HIGH | Stain texture overlay (from real stain image library); opacity: Uniform[0.3,0.9] |
| C04 | Surface Contamination & Staining | Dust, Dirt & Smudges | MEDIUM | Random dot noise; Gaussian smear mask; soot patch overlay |
| C04 | Surface Contamination & Staining | Rubber Stamp Artefacts | HIGH | Stamp texture overlay from stamp image library; ink bleed: Gaussian blur at stamp edge |
| C04 | Paper Age & Degradation Over Time | Yellowing / Browning (Acidic Paper) | HIGH | Colour matrix toward yellowing tone; random elliptical brown spots at varying opacity |
| C04 | Paper Age & Degradation Over Time | Thermal Paper Fade | HIGH | Brightness gradient mask; threshold inversion for reversed thermal |
| C04 | Paper Age & Degradation Over Time | Carbon Copy / Manifold Paper | MEDIUM | Contrast reduction; tint application; slight shift offset |
| C04 | Paper Age & Degradation Over Time | Water Damage & Mould | MEDIUM | Warp mesh; ring stain overlay; ink bleed simulation; mould texture overlay |
| C05 | Handwritten Field Values | Fully Handwritten Document (No Print) | HIGH | Handwriting synthesis (IAM/Hindi HTR datasets); ruling line overlay |
| C05 | Handwritten Field Values | Handwritten Corrections / Overwriting | HIGH | Strikethrough overlay; whitener patch; handwritten value synthesis at correction location |
| C05 | Handwritten Field Values | Margin Annotations & Notes | MEDIUM | Handwritten text synthesis at margin positions; sticky note overlay |
| C05 | Signatures & Authorisation Marks | Signature Over or Near Fields | HIGH | Signature synthesis; spatial placement with controlled overflow |
| C05 | Signatures & Authorisation Marks | Rubber Stamp vs Handwritten Overlap Distinction | HIGH | Layered stamp + handwriting synthesis |
| C06 | Scanner-Specific Artefacts | Scan Line Artefacts | HIGH | Horizontal line overlay at random y-positions |
| C06 | Scanner-Specific Artefacts | Bleed-Through (Thin Paper) | HIGH | Flipped document overlay at low alpha |
| C06 | Scanner-Specific Artefacts | Moiré Pattern | MEDIUM | Sine wave amplitude modulation of brightness |
| C06 | Scanner-Specific Artefacts | Flatbed Lid Not Closed (Open-Lid Scan) | MEDIUM | Radial dark gradient from one edge |
| C06 | Photocopy & Fax Artefacts | Photocopy Generation Loss | HIGH | Successive threshold + noise pipeline; character erosion/dilation |
| C06 | Photocopy & Fax Artefacts | Fax Transmission Artefacts | MEDIUM | Binary thresholding; horizontal noise bands; fax header text overlay |
| C06 | Photocopy & Fax Artefacts | Colour Copier / MFP Artefacts | LOW | Periodic vertical line; local contrast reduction patch |
| C06 | Digital Image Processing Artefacts | Screenshot / Screen Capture Artefacts | MEDIUM | Sub-pixel RGB offset; slight Gaussian blur for AA simulation |
| C06 | Digital Image Processing Artefacts | Lossy Compression Cascade (WhatsApp / Email) | HIGH | Sequential JPEG re-encode at random quality values |
| C07 | Business Environment Type | Rural / Village Business (Kirana / Mandi) | HIGH | — |
| C07 | Business Environment Type | Small Urban Shop / SME Office | HIGH | — |
| C07 | Business Environment Type | Large Enterprise / Corporate Office | MEDIUM | — |
| C07 | Business Environment Type | Outdoor / Field Capture (Logistics / Construction) | HIGH | — |
| C07 | Business Environment Type | Warehouse / Cold Storage / Industrial | HIGH | — |
| C07 | Climate & Seasonal Conditions | Monsoon / Rainy Season Effects | MEDIUM | Refractive droplet distortion map; contrast reduction for lens fog |
| C07 | Climate & Seasonal Conditions | Extreme Heat / Desert Conditions | LOW | — |
| C08 | Multiple Documents in Single Frame | Side-by-Side (Adjacent, Non-Overlapping) | HIGH | Second document layer placement |
| C08 | Multiple Documents in Single Frame | Partially Overlapping Documents | HIGH | Overlapping layer compositing with correct occlusion |
| C08 | Multiple Documents in Single Frame | Document in Envelope or Folder | MEDIUM | Envelope interior layer overlay |
| C08 | Document Boundary & Edge Artefacts | Missing / Out-of-Frame Document Edges | HIGH | Crop-frame simulation; partial document compositing |
| C08 | Document Boundary & Edge Artefacts | Document Shadow on Adjacent Surface | MEDIUM | Hard shadow polygon from document geometry |
| C09 | Inkjet Print Conditions | Low Ink / Empty Cartridge | HIGH | Horizontal banding mask (alternating rows) |
| C09 | Inkjet Print Conditions | Ink Smear / Wet Print | HIGH | Directional motion smear; radial Gaussian expansion of ink pixels |
| C09 | Laser / Toner Print Conditions | Toner Density Variation | MEDIUM | Faded print simulation; ghost overlay at offset; speckle noise |
| C09 | Dot-Matrix & Typewriter Print | Dot-Matrix / Impact Printer | HIGH | Dot-matrix character rendering at low effective DPI |
| C09 | Dot-Matrix & Typewriter Print | Typewriter Print | MEDIUM | Per-character contrast variation; vertical jitter |
| C10 | Exposure & Dynamic Range Issues | Overexposure (Blown Highlights) | HIGH | Gamma curve manipulation; additive white channel saturation |
| C10 | Exposure & Dynamic Range Issues | Underexposure (Dark Image) | HIGH | Gamma darkening; shadow crush (clamp low values to 0) |
| C10 | Exposure & Dynamic Range Issues | Colour Channel Clipping | MEDIUM | Per-channel saturation clipping |
| C10 | Colour Casts & White Balance Failures | Auto White Balance Failure | HIGH | Hue rotation; saturation push in one direction |
| C10 | Colour Casts & White Balance Failures | Manual White Balance Set for Wrong Scene | LOW | Colour temperature matrix transform |
| C11 | Transparent Enclosures | Lamination (PVC / Thermal) | HIGH | Newton's ring overlay; refractive bubble map; scratch lines |
| C11 | Transparent Enclosures | Plastic Sleeve / Poly Bag | MEDIUM | Irregular warp mesh; colour tint; condensation droplet map |
| C11 | Transparent Enclosures | Glass / Acrylic Cover | LOW | — |
| C11 | Physical Binding & Filing Artefacts | Binder / File Clip Shadow | MEDIUM | Geometric shadow overlay near binding edge |
| C11 | Physical Binding & Filing Artefacts | Typewritten / Printed on Register (Bound Pages) | MEDIUM | Radial shadow gradient from one edge; gentle warp toward spine |
| C12 | Tier-1 Critical Compound Scenarios | Budget Phone + Low Light + Patterned Background | HIGH | Budget phone model + ISO noise + background texture composite |
| C12 | Tier-1 Critical Compound Scenarios | Direct Sunlight Glare + Handheld Angle + Finger Occlusion | HIGH | Glare mask + projective warp + finger overlay |
| C12 | Tier-1 Critical Compound Scenarios | Old Thermal Receipt + Fade + Curl + Crease | HIGH | Fade gradient + cylindrical curl warp + fold line overlay |
| C12 | Tier-1 Critical Compound Scenarios | Photocopy (3rd Gen) + Fax Header + Scanner Bleed-Through | HIGH | 3-stage pipeline: photocopy degradation → fax encode → scan with bleed |
| C12 | Tier-1 Critical Compound Scenarios | WhatsApp Cascade + Screenshot + Budget Phone Original | HIGH | Sequential JPEG re-encode pipeline: Q=60 → Q=70 → Q=65 → Q=75 |
| C12 | Interaction Weighting Table | Sampling Weight Guidance for Compound Scenarios | HIGH | Factor count sampled from: P(1)=0.40, P(2)=0.35, P(3)=0.18, P(4+)=0.07 |

---

## APPENDIX — Recommended Augmentation Pipeline Order

Augmentations must be applied in a physically motivated order. Applying glare before perspective warp is wrong (glare is a camera-plane effect, not a scene-plane effect). The following pipeline order ensures physical consistency:

**Stage 1 — Document Render**  
Generate clean synthetic document image (or use real scan). Apply: print quality (dot-matrix, toner, inkjet artefacts), paper type, paper colour/yellowing.

**Stage 2 — Physical Document Condition**  
Apply: paper deformation (crumple, fold, curl), surface contamination (stains, stamps, dirt), thermal fade, water damage, bleed-through from back. These modify the document surface before capture.

**Stage 3 — Handwriting & Annotation Layer**  
Overlay: handwritten corrections, signatures, rubber stamps, margin notes. These are physically present on the document surface at time of capture.

**Stage 4 — Encapsulation / Wrapping**  
If applicable: apply lamination artefacts (Newton's rings, bubbles, scratches), plastic sleeve warp, file/binder effects. These are between document and camera.

**Stage 5 — Scene Composition**  
Place document in scene: choose background surface, place adjacent documents if multi-doc scenario, set document pose (flat, slightly angled, curled edge).

**Stage 6 — Lighting Simulation**  
Apply: ambient light type (colour temperature, intensity), directional glare/specular, shadows from objects, venetian blind pattern, vignette. This simulates the light field at the scene.

**Stage 7 — Camera & Capture Simulation**  
Apply: perspective/projective warp (camera angle), lens distortion (barrel/pincushion), focus blur (DOF, defocus), motion blur (handheld shake). These model the camera optics and motion.

**Stage 8 — Sensor & ISP Pipeline**  
Apply: sensor noise (Gaussian + Poisson), colour cast from ISP white balance failure, dynamic range clipping (over/underexposure), HDR ghosting, AI scene enhancement artefacts.

**Stage 9 — Post-Capture Compression**  
Apply: JPEG compression (single or cascaded), format conversion artefacts. This is the final step in the capture pipeline before the image is transmitted.

**Stage 10 — Transmission & Sharing**  
Apply: WhatsApp/email re-compression, screenshot artefacts, fax header overlay if applicable. This models what happens after capture before the image reaches the VLM.

⚠ **Critical Rule:** Never apply Stage N+k effects before Stage N. Specifically: do not apply JPEG compression before perspective warp; do not apply noise before lighting; do not apply motion blur before sensor noise.