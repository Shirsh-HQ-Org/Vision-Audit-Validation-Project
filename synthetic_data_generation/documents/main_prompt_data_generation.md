You are an expert software engineer and ML systems builder. Your task is to **implement a complete, modular, and scalable synthetic data generation pipeline in Python**, based on multiple provided design documents.

---

# **🎯 Problem Context**

We are building a **Vision-Language Model (VLM) with tool-calling capability** for **financial audit automation**.

The system will:

* Take **images of transaction documents** (invoices, receipts, etc.)  
* Extract relevant information using the VLM itself (no separate OCR tools)  
* Use **tool-calling** to:  
  * Preprocess images (crop, rotate/deskew only)  
  * Query internal databases (ERP/accounting systems)  
  * Retrieve related documents (e.g., Purchase Orders)  
  * Run deterministic validation checks

---

# **⚙️ System Constraints (IMPORTANT)**

The system is intentionally **minimal and controlled**:

## **✅ Allowed Tools**

* Crop tool  
* Rotate/deskew tool  
* Database query tool (ERP, vendor, PO, etc.)  
* Document retrieval tool (for cross-document reasoning)  
* Deterministic validation tool (rule-based checks)

## **❌ Explicitly Excluded**

* No anomaly/fraud detection  
* No behavioral analytics  
* No external APIs (GST, PAN, etc.)  
* No OCR tools (VLM must handle perception)  
* No layout parsing tools (VLM handles this)  
* No reporting tools in scope

---

# **🧠 Core Capabilities of the VLM**

The VLM must:

* Perform **visual understanding directly from raw images**  
* Extract fields (invoice number, vendor, amount, etc.)  
* Handle layout variability without explicit tools  
* Perform reasoning across:  
  * Image content  
  * Database records  
  * Related documents

---

# **📦 Dataset Requirements**

We want to generate a **synthetic dataset of 10,00,000+ samples (1 million)** with:

* Extremely high diversity  
* Almost every sample is different (at least minor variations)  
* Strong emphasis on **real-world complexity**  
* Focus on **audit-relevant challenges**, not just visual variation

Each data sample includes:

* Document image (e.g., invoice, receipt, etc.)  
* Ground truth structured data  
* Simulated database records  
* Related documents (e.g., PO)  
* Validation labels (pass/fail \+ reasons)

---

# **📚 Provided Documents**

You will be given the following documents:

1. **Pipeline Plan Document**  
   * Contains architecture, modules, and overall system design  
2. **Diversity Taxonomy Document**  
   * Defines all required diversity dimensions and variations  
   * This is the **most important document**  
3. **Synthetic Document Generation Pipeline: Tools & Frameworks Survey**  
   * Contains possible tools, libraries, and frameworks (Python and non-Python)

---

# **⚠️ Critical Instructions**

## **1\. DO NOT blindly follow the plan document**

* The plan is a **guideline**, not a strict contract  
* You are allowed to:  
  * Modify architecture  
  * Replace tools  
  * Simplify or improve modules

## **2\. PRIORITIZE diversity requirements above all**

When making decisions:

Always prioritize:  
**Diversity Coverage \> Tool Choice \> Plan Fidelity**

* If a tool in the plan is insufficient → replace it  
* If another tool better supports diversity → use it  
* Combine tools if needed

---

## **3\. Use the Tools Survey intelligently**

* Do NOT just list tools—**use them**  
* Select the best tools for:  
  * Realism  
  * Performance  
  * Scalability  
* You may:  
  * Use multiple tools together  
  * Call non-Python tools via subprocess/CLI  
  * Integrate external engines if open source

---

# **🎯 Objective**

Build a **fully working synthetic data generation pipeline** that:

* Generates **highly diverse document images**  
* Produces **structured ground truth**  
* Produces **validation labels (PASS/FAIL \+ reasons)**  
* Produces **database records**  
* Produces **oriented bounding boxes (OBB)** for document placement

---

# **🧠 Core Requirements**

## **1\. Modular Architecture**

Implement clean modules such as:

* Data generation (content)  
* Template/layout rendering  
* Image rendering  
* Background compositing  
* Noise/distortion engine  
* Ground truth generator  
* Database simulator  
* Validation engine

Each module must:

* Be independent  
* Have clear inputs/outputs  
* Be easily replaceable

---

## **2\. Config-Driven Design**

All parameters must be configurable via:

* YAML / JSON config

Examples:

* Number of samples  
* Diversity toggles  
* Noise levels  
* Tool selection  
* Background usage

---

## **3\. Background Handling**

* Accept a folder path of background images  
* Randomly use these backgrounds

When exhausted or insufficient:

* Generate synthetic backgrounds using open-source tools

Ensure:

* Realistic blending  
* Lighting consistency  
* Perspective alignment

---

## **4\. Diversity Implementation (CRITICAL)**

You MUST implement diversity from the taxonomy document, including:

* Layout variations  
* Language/script variations  
* Industry-specific formats  
* Camera/capture artifacts  
* Paper condition (crumpled, stained, etc.)  
* Handwritten overlays  
* Multi-document scenarios  
* Structural complexity

---

## **5\. Tool Usage**

* Use open-source tools (Python or external)  
* You may integrate:  
  * Rendering engines  
  * Image processing tools  
  * Graphics libraries  
  * CLI tools  
* Clearly structure tool usage inside modules

---

## **6\. Scalability**

The pipeline must support:

* Parallel processing (multiprocessing / Ray / Dask)  
* Batch generation  
* Resume capability  
* Logging

---

## **7\. Code Quality**

* Clean, readable, production-style code  
* Proper module separation  
* Type hints (preferred)  
* Minimal but useful comments

---

# **🚀 Implementation Expectations**

You must provide:

1. **Full Python codebase (multi-file or well-structured single file)**  
2. Module-wise implementation  
3. Example config file  
4. Example usage script

---

# **⚠️ Important Notes**

* Do NOT skip difficult parts (e.g., OBB, compositing, validation logic)  
* Do NOT oversimplify diversity  
* Do NOT hardcode values—use configuration  
* Ensure internal consistency between:  
  * Document  
  * Database  
  * Validation labels

---

# **🎯 Goal**

Produce a **robust, extensible, and realistic synthetic data generation pipeline** that can scale to **1M+ diverse samples** and support training of a Vision-Language Model for audit validation.

Think like a system builder. Optimise for realism, diversity, and correctness.
