# Synthetic Data Pipeline for Financial Audit VLM

We propose a modular pipeline that programmatically generates **realistic, diverse document images** (invoices, receipts, etc.) paired with full ground truth for vision–language training. The pipeline is divided into stages (data simulation, rendering, augmentation, compositing, etc.), each using open-source tools. Below, we detail each module, tool choices with justification, and example code snippets. Citations support key design and tool selections.

## 1. Structured Data Generation (Content Simulation)

We begin by synthesizing the *logical content* of each document and its related records. We use Python-based libraries (e.g. [Faker](https://github.com/joke2k/faker)) to create realistic names, addresses, dates, amounts, and item lists. For example, `Faker()` can generate company names, addresses, invoice numbers, line-item descriptions and quantities【38†L339-L347】【38†L374-L382】. We maintain consistency across related entities: each invoice is linked to a vendor and (optionally) a purchase order (PO). We simulate databases as simple JSON/Parquet tables (vendor list, PO list, invoice registry) so that every invoice’s fields (e.g. vendor_id, PO_id, amounts) are coherent. 

- **Tools:** [Faker](https://faker.readthedocs.io/) for fake names/addresses; NumPy/Pandas for numeric data; custom Python code to enforce business rules (e.g. invoice amount = sum of line items).  
- **Structure:** We output, for each sample, a JSON with `"fields"` (invoice_number, date, vendor, items, total, etc.), `"document_type"`, and `"linked_entities"` (IDs of vendor/PO). Databases (vendor master, PO lines, invoices) are stored as JSON or [Apache Parquet](https://arrow.apache.org/) snapshots. Parquet is columnar and compact for large-scale storage.  

```python
from faker import Faker
import random, json
fake = Faker()
# Simulate vendor
vendor = {"vendor_id": fake.unique.random_int(1000,9999), 
          "name": fake.company(), 
          "address": fake.address()}
# Simulate a purchase order
po = {"po_id": fake.unique.random_int(5000,9999), 
      "vendor_id": vendor["vendor_id"], 
      "date": fake.date_between(start_date='-1y', end_date='today')}
# Simulate invoice fields
items = [{"desc": fake.bs(), "qty": random.randint(1,10), "price": round(random.uniform(10,100),2)} 
         for _ in range(random.randint(1,5))]
total = sum(i["qty"]*i["price"] for i in items)
invoice = {
    "fields": {
        "invoice_number": f"INV-{fake.unique.random_int(10000,99999)}",
        "vendor": vendor["name"],
        "date": fake.date_between(start_date=po["date"], end_date='today').isoformat(),
        "items": items, "total": total
    },
    "document_type": "invoice",
    "linked_entities": {"vendor_id": vendor["vendor_id"], "po_id": po["po_id"]}
}
print(json.dumps(invoice, indent=2))
```

*Justification:* This approach guarantees internally consistent structured labels. Using libraries like Faker ensures realistic variability in text. The relationships ensure the validation module (below) can check consistency (e.g. invoice belongs to existing PO/vendor).

## 2. Template Layout Rendering

Given each data record, we render it into a document image using **HTML/CSS templates** or other layout tools. Templates are parameterized (via Jinja2) so that fields fill into invoice or receipt layouts. We then convert HTML to an image. Two viable tools are:

- **WeasyPrint**: a Python library to convert HTML+CSS to PDF. It supports modern CSS (flexbox, grid)【14†L201-L205】, making it suitable for complex invoice layouts. WeasyPrint is MIT-licensed and easily scriptable. Example: 

```python
from weasyprint import HTML
html_content = render_jinja_template("invoice_template.html", context)  # user-defined
HTML(string=html_content).write_pdf("invoice.pdf")
```

- **Playwright (Headless Chromium)**: automates a browser to render HTML and take a high-resolution screenshot. The [Playwright docs](https://playwright.dev/python/docs/screenshots) show it can screenshot a full page easily【16†L75-L83】. Example: 

```python
from playwright.sync_api import sync_playwright
html_file = "invoice.html"
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.goto(f"file://{os.path.abspath(html_file)}")
    page.screenshot(path="invoice.png", full_page=True)
    browser.close()
```

Both methods produce crisp vector-based text and layout. We choose HTML+CSS because it allows easily varying fonts, logos, and layouts. We prepare **multiple templates** (varying in style, table structures, header/footer, fonts) to maximize diversity. 

*Alternatives:* PDF libraries like ReportLab (programmatic) exist, but HTML/CSS offers easier design flexibility. Some pipelines use inpainting/LLM to fill existing invoices【3†L31-L40】, but we prefer full generation for control. Template engines guarantee exact ground truth labels【3†L128-L133】 (unlike GANs which struggle with legibility【3†L119-L125】). However, we address GAN literature concerns by applying **post-render augmentations** (below) to introduce realistic imperfections.

## 3. Image Transformations & Augmentations

To mimic camera or scanner capture, we apply geometric and photometric distortions to the rendered document image. Key transformations:

- **Perspective/Skew:** Use OpenCV’s `getPerspectiveTransform` and `warpPerspective`. Given four corner points of the document and a random projective perturbation, we compute a new transform matrix and warp the image. For example:

```python
import cv2, numpy as np
# Assume original doc image size (w,h) and corners pts (ordered tl, tr, br, bl)
h, w = doc_img.shape[:2]
src = np.float32([[0,0],[w,0],[w,h],[0,h]])
# Random destination within plausible shifts
dst = src + np.random.uniform(-0.1*w, 0.1*w, src.shape).astype(np.float32)
M = cv2.getPerspectiveTransform(src, dst)
warped = cv2.warpPerspective(doc_img, M, (w, h))
```
This simulates any camera tilt or skew. (As shown in PyImageSearch【33†L261-L269】, we compute `M = cv2.getPerspectiveTransform(src, dst)` and then `warpPerspective` for the new image.)

- **Rotation/Deskew:** After perspective, we may apply small random rotations. This can be done with OpenCV or Pillow’s `rotate`.

- **Blur/Noise:** We add realistic imperfections: 
  - **Gaussian blur**: `cv2.GaussianBlur(img,(k,k),sigma)` (OpenCV’s GaussianBlur) to simulate out-of-focus or motion blur【35†L150-L157】.  
  - **Motion blur:** convolve with a line kernel.  
  - **Noise:** Add Gaussian or Poisson noise (e.g. NumPy random) to simulate sensor noise.  
  - **JPEG compression:** Re-encode the image at a random quality (e.g. 70–100) to mimic compression artifacts.

- **Lighting/Contrast:** Randomly vary brightness/contrast, or overlay a vignette. Albumentations library (MIT-licensed) provides many such transforms.

These augmentations leverage OpenCV or Python imaging. For example, Gaussian blur:

```python
blurred = cv2.GaussianBlur(warped, (5,5), sigmaX=1.5)
```
As OpenCV docs note, `cv2.GaussianBlur` uses a Gaussian kernel to remove noise【35†L150-L157】. We also use `cv2.medianBlur`, `cv2.bilateralFilter`, etc., to simulate different noise-reduction or edge-preserving effects【35†L148-L156】. 

*Justification:* Applying these augmentations introduces variability and realism. The pipeline’s *diversity taxonomy* calls for camera artifacts and distortions; these tools cover that. Using content-agnostic augmentations here builds on the sharp template rendering. 

## 4. Background Composition

Next, we overlay the document onto a background. We have a pool of real background images (e.g. desk surfaces, office clutter) provided by the user. For each document:

- **Choose Background:** Randomly pick a real background (or synthetic one if exhausted). Resize or crop to match desired scene size.

- **Overlay Document:** We treat the (possibly rotated/skewed) document image as a foreground “plane” and composite it onto the background. With Pillow or OpenCV: 

```python
from PIL import Image
bg = Image.open("background.jpg").convert("RGBA")
doc = Image.fromarray(warped).convert("RGBA")
# Create a mask for the document (white paper on some transparent mask)
mask = Image.new("L", doc.size, 0)
ImageDraw.Draw(mask).rectangle([0,0,w,h], fill=255)
doc.putalpha(mask)
composite = Image.alpha_composite(bg, doc)
composite.save("scene.png")
```

This simple alpha-composite puts the document flat on the background. For realism:

- **Shadows:** We create a drop-shadow by offsetting a blurred, semi-transparent copy of the document shape. For instance, convert the doc mask to black, blur it (cv2.GaussianBlur), and overlay slightly offset under the document. This simulates a shadow cast by overhead light.

- **Lighting consistency:** Optionally adjust overall scene lighting. If the document is on a desk, one side might be brighter. This can be faked by gradient overlays or per-channel color jitter.

*Alternatives:* A full 3D approach (e.g. using Blender to place a 3D paper plane in a scene with lighting and rendering shadows) yields highly realistic results, but is complex and slow for 1M images. Instead, 2D compositing with manual shadow via OpenCV/Pillow is practical. 

*Tools:*  
- **Pillow** (PIL) for RGBA compositing.  
- **OpenCV** for advanced blending and shadow (e.g. `cv2.addWeighted`). For example, a semi-transparent blurred shadow:  

```python
shadow = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
shadow = cv2.threshold(shadow, 200, 255, cv2.THRESH_BINARY_INV)[1]
shadow = cv2.GaussianBlur(shadow, (21,21), sigmaX=10)
mask = (shadow>50).astype(np.uint8)*255
shaded = cv2.merge([shadow,shadow,shadow])
# Overlay onto background before placing doc
bg2 = cv2.addWeighted(bg_img, 1.0, shaded, 0.5, 0)
```

By compositing this way, we simulate a document lying on varied surfaces (with shadows) to enhance realism.

## 5. Synthetic Background Generation

If the provided real backgrounds are insufficient or to add diversity, we generate procedural backgrounds:

- **Perlin/Fractal Noise Textures:** Libraries like [noise](https://pypi.org/project/noise/) can create seamless Perlin or Simplex noise patterns. We can treat these as desk textures or blurred patterns.  
- **Synthetic Clutter:** Using Python and graphics libraries (e.g. Pillow or OpenCV), one can draw random shapes (papers, stationery). For example, randomly place semi-transparent rectangles or use PIL’s drawing to mimic wrinkles.  
- **3D Rendering:** Optionally, use Blender’s Python API to generate desk scenes with random items. Blender (GPL) supports scripting textures (wood grain, concrete, etc.)【36†L1-L4】. A simple Blender script can output a rendered image of a plane with a material. This adds realistic lighting and shadows but at higher computational cost.

We likely rely on **2D procedural** methods for scale. For example, generate a base color plus tiled noise:

```python
import numpy as np
h,w = 800, 1200
base = np.full((h,w,3), 200, dtype=np.uint8)  # light grey
noise = np.random.normal(0, 10, (h,w,3)).astype(np.uint8)
bg_synthetic = cv2.add(base, noise)
cv2.imwrite("synthetic_bg.png", bg_synthetic)
```

This creates a bland but varying background; more complex algorithms (fractal noise) can be added. The goal is to ensure the pipeline isn’t limited by background count.

## 6. Bounding Box Calculation

For each composed image, we record the **oriented bounding box (OBB)** of the document in the scene. Since we know the document corners after transformation, we can compute the OBB. If the document’s original corners were `[(0,0),(w,0),(w,h),(0,h)]` and transformed by matrix `M`, the new corners are:

```python
pts = np.float32([[0,0],[w,0],[w,h],[0,h]]).reshape(-1,1,2)
transformed = cv2.perspectiveTransform(pts, M)  # M from warpPerspective
corners = transformed.reshape(4,2)
```

The OBB can be stored as the four `(x,y)` pairs or as (cx, cy, width, height, angle). We choose to save the four corner points for precision (in JSON or annotation file). This meets the requirement for arbitrary rotation. No external tool is needed beyond basic NumPy and the perspective matrix used above.

## 7. Validation Label Generation

We assign each invoice a deterministic PASS/FAIL label based on simulated audit rules. Rules might include:

- **Amount Matching:** Check if `invoice_total == sum(item_totals)`. If not, mark FAIL (“Amount mismatch”).
- **PO Consistency:** If the invoice references a PO, verify vendor_id matches and total isn’t over the PO value.
- **Vendor Exists:** If the invoice’s vendor_id is not in the vendor DB, FAIL (“Unknown vendor”).
- **Date Checks:** e.g. invoice date should be after PO date; else FAIL (“Date inconsistency”).

These rules are codified in our generation script. For example:

```python
errors = []
if abs(invoice['fields']['total'] - total) > 1e-3:
    errors.append("Total mismatch")
if invoice['linked_entities']['vendor_id'] != vendor['vendor_id']:
    errors.append("Vendor ID mismatch")
status = "PASS" if not errors else "FAIL"
validation = {"status": status, "reasons": errors}
```

We store this under `"validation_ground_truth"` for each sample. This ensures every label is justified by generated data. Because all fields and DB records are synthetic, the process is fully deterministic.

## 8. Configurability

The pipeline is driven by configuration files (YAML or JSON). Key parameters include:

- **Scale:** `num_samples: 1000000`.  
- **Document distribution:** e.g. proportions of invoices/receipts/POs.  
- **Augmentation toggles and intensities:** ranges for rotation angle, blur sigma, noise level.  
- **Background usage:** probability of using real vs. synthetic background.  
- **Tools selection:** flags to enable/disable steps (e.g. skip shadow, use WeasyPrint or Playwright).  
- **Paths:** directories for templates, backgrounds, output.

*Example YAML snippet:*

```yaml
num_samples: 1000000
doc_types:
  invoice: 0.7
  receipt: 0.3
augmentations:
  rotation_deg: [-5, 5]
  perspective_pct: 0.1
  blur_sigma: [0, 2]
  jpeg_quality: [75, 100]
backgrounds:
  real_path: "/data/backgrounds/"
  use_synthetic: true
database:
  num_vendors: 5000
  num_pos: 20000
```

This makes the pipeline flexible and reproducible. All modules read from the config to know how to execute.

## 9. Parallelization and Scalability

Generating 1M samples demands parallel processing. We design the pipeline to run tasks in parallel workers:

- **Task model:** Each sample is independent, so we can map generation across workers. We consider frameworks like **Ray** and **Dask**. Ray is a Python-native distributed framework that can run tasks asynchronously on a cluster【26†L86-L94】. For example, we could annotate a function with `@ray.remote` so it runs on any node:

```python
import ray
@ray.remote
def create_sample(sample_id):
    # steps: simulate data, render, augment, etc.
    return result
ray.init()
futures = [create_sample.remote(i) for i in range(1_000_000)]
results = ray.get(futures)
```

Ray’s model lets “multiple tasks run in parallel beyond the limit of processors on one machine”【21†L915-L922】. Alternatively, **Dask** could be used if dataframes or task graphs fit better, but Ray is simpler for arbitrary Python code. The Domino blog notes Ray’s advantage in general parallelization of Python code【26†L86-L94】. We could also use Python’s `multiprocessing` for a single machine or distribute via cloud batch jobs.

To handle scale, we design for batch processing: generate in chunks (e.g. 10k at a time), save intermediate outputs, and allow resume on failure. We use logging (Python `logging` module) to track progress. For monitoring, Ray’s dashboard or custom logs can report throughput and errors.

## 10. Output Formats & Directory Layout

We organize outputs clearly:

```
dataset/
  images/                # final composite images (e.g. PNG or JPEG)
  annotations/           # JSON or JSONL with fields, bboxes, validation
  metadata/              # any per-sample metadata (e.g. config used)
  database_snapshots/    # JSON/Parquet dumps of vendor, PO, invoice tables
```

- **Images:** store as PNG or high-quality JPEG.  
- **Annotations:** For each image (named `000001.png`), we save `000001.json` containing: 
  ```json
  {
    "fields": {...},
    "doc_type": "...",
    "linked_entities": {...},
    "validation": {"status": "PASS", "reasons": []},
    "bounding_box": [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
  }
  ```
- **Database:** Save the entire simulated vendor/PO lists used for that batch in `database_snapshots/`. These can be Parquet (for compression) or JSON.

Using Parquet allows fast reads/writes for large tables (Apache Arrow). JSON (or JSONL) is human-readable but larger. We might store the *first copy* in Parquet, and also keep a JSON summary per image in annotations.

## 11. Pipeline Flow (Step-by-Step)

1. **Generate Structured Data:** Randomly choose a document type (invoice/receipt). Use Faker and business logic to create content (fields, vendor, PO, etc.) and update the simulated DB tables.  
2. **Render Document:** Fill an HTML/LaTeX template with the generated fields. Convert to PDF/image via WeasyPrint or Playwright.  
3. **Apply Transforms:** Use OpenCV/PIL to apply perspective warp, rotation, blur, noise, etc., as per config. Compute the post-transform corner points for OBB.  
4. **Compose Background:** Select a background image (real or synthetic). Overlay the document image, apply shadows and lighting adjustments.  
5. **Save Image:** Write the final composite image to `images/`.  
6. **Generate Ground Truth:** Record all structured fields, links, validation status, and bounding box in a JSON annotation file.  
7. **Repeat in Parallel:** Loop over or parallelize for all samples.

Each module is a function or class, taking input (e.g. data dict, image) and producing output. This modular design allows independent testing (e.g. test the perspective warp function on known inputs).

## 12. Tools & Alternatives Overview

- **Document Rendering:** *WeasyPrint* (HTML→PDF)【14†L201-L205】 or *Playwright* (HTML→PNG screenshot) are preferred. WeasyPrint supports CSS layouts out-of-box【14†L201-L205】. Alternatives: wkhtmltopdf (older QtWebKit), LaTeX (typesetting but less flexible for varied layouts).
- **Templating:** *Jinja2* for HTML templating.  
- **Image Processing:** *OpenCV* (BSD license) and *Pillow* for image ops. Albumentations (MIT) offers many augmentations. Alternatives: scikit-image; however OpenCV is fastest for large scale.
- **Background Generation:** Use *Pillow/OpenCV* + noise libs for procedural textures. Optionally *Blender* (GPL) for 3D renders. We avoid GANs due to control needs.  
- **Parallel Execution:** *Ray* (Apache License) scales arbitrary Python code【26†L86-L94】【21†L915-L922】. *Dask* (BSD) is an alternative if we needed DataFrame-like parallelism. Python’s built-in `multiprocessing` can work on one node. We choose Ray for ease of use and proven speedup (Ray can be ~10% faster than multiprocessing even single-node【26†L154-L162】).  
- **Storage:** JSON/JSONL for annotations (standard in ML datasets), Parquet for bulk tables (efficient for 1M records).  
- **Monitoring/Logging:** Python logging plus Ray’s dashboard for task status.

## Output Directory Example

```
dataset/
├── images/             # 000001.png, 000002.png, ...
├── annotations/        # 000001.json, 000002.json, ...
├── metadata/           # pipeline_config.yaml, stats/logs
└── database_snapshots/ # vendors.parquet, pos.parquet, invoices.parquet
```

Each JSON in `annotations/` includes the fields shown earlier plus the validation label.

---

**References:** We used open-source tools for each pipeline stage. For instance, WeasyPrint is highlighted as a solid open-source HTML-to-PDF engine【14†L201-L205】, OpenCV provides robust perspective and blur operations【33†L261-L269】【35†L150-L157】, and Ray is a scalable Python parallel framework【26†L86-L94】【21†L915-L922】. Prior work notes that template-based synthesis yields perfect labels but limited layout diversity【3†L128-L133】, so our heavy augmentation and multiple templates explicitly aim for *extreme* diversity. The plan above is sufficiently detailed that an engineer can begin implementing each module immediately. Each component is configurable and replaceable, ensuring the pipeline can evolve with future needs.