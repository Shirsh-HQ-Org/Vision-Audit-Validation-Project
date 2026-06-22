"""
orchestrator.py
---------------
Coordinates the full synthetic audit VLM dataset pipeline:
content -> render -> augment -> composite -> validate -> ground truth -> disk.
"""

from __future__ import annotations

import json
import logging
import multiprocessing as mp
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pipeline.anomaly_injector import AnomalyConfig, AnomalyInjector
from pipeline.artifact_simulator import ArtifactConfig, ArtifactSimulator
from pipeline.augmentation_engine import AugmentationEngine
from pipeline.background_compositor import BackgroundCompositor
from pipeline.content_generator import ContentGenerator
from pipeline.database_simulator import DatabaseSimulator
from pipeline.diversity_sampler import DiversitySampler
from pipeline.entity_graph import EntityGraph, EntityGraphConfig, EntityGraphGenerator
from pipeline.environment_simulator import EnvironmentConfig, EnvironmentSimulator
from pipeline.font_manager import FontManager, FontManagerConfig
from pipeline.ground_truth_generator import GroundTruthContext, GroundTruthGenerator
from pipeline.industry_schema import IndustrySchemaConfig, IndustrySchemaGenerator
from pipeline.readability_validator import ReadabilityValidator
from pipeline.template_library import TemplateLibrary, TemplateLibraryConfig
from pipeline.template_renderer import TemplateRenderer
from pipeline.temporal_regional import TemporalRegionalConfig, TemporalRegionalGenerator
from pipeline.tracer import TraceBatch, Tracer
from pipeline.validation_engine import ValidationEngine

# Content Enhancement Modules (12 advanced features)
try:
    from pipeline.print_tech_simulator import PrintTechConfig, PrintTechSimulator
except ImportError:
    PrintTechSimulator = PrintTechConfig = None

try:
    from pipeline.handwriting_overlay import HandwritingConfig, HandwritingRenderer
except ImportError:
    HandwritingRenderer = HandwritingConfig = None

try:
    from pipeline.indian_stamps import IndianStampConfig, IndianStampGenerator
except ImportError:
    IndianStampGenerator = IndianStampConfig = None

try:
    from pipeline.multi_document_compositor import ClipGenerator, MultiDocConfig, StapleGenerator, StickyNoteGenerator
except ImportError:
    StapleGenerator = StickyNoteGenerator = ClipGenerator = MultiDocConfig = None

try:
    from pipeline.barcode_generator import BarcodeConfig, BarcodeFactory
except ImportError:
    BarcodeFactory = BarcodeConfig = None

try:
    from pipeline.data_patterns import DataPatternConfig, VendorPatternGenerator
except ImportError:
    VendorPatternGenerator = DataPatternConfig = None

try:
    from pipeline.bilingual_renderer import BilingualConfig, BilingualDocumentRenderer
except ImportError:
    BilingualDocumentRenderer = BilingualConfig = None

try:
    from pipeline.security_features import SecurityConfig, SecurityFeatureApplicator
except ImportError:
    SecurityFeatureApplicator = SecurityConfig = None

try:
    from pipeline.photography_context import PhotographyConfig, PhotographyContextSimulator
except ImportError:
    PhotographyContextSimulator = PhotographyConfig = None

try:
    from pipeline.wear_storytelling import WearConfig, WearStoryGenerator
except ImportError:
    WearStoryGenerator = WearConfig = None

try:
    from pipeline.time_period_authenticity import TimePeriodAuthenticityGenerator, TimePeriodConfig
except ImportError:
    TimePeriodAuthenticityGenerator = TimePeriodConfig = None

try:
    from pipeline.field_level_variations import FieldLevelVariationGenerator, VariationConfig
except ImportError:
    FieldLevelVariationGenerator = VariationConfig = None

LOGGER = logging.getLogger("synthetic_audit_pipeline")
_WORKER: SampleGenerator | None = None


def load_config(path: str | Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("PyYAML is required to load YAML config files. Install requirements.txt first.") from exc
    with Path(path).open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _init_worker(cfg: dict[str, Any]) -> None:
    global _WORKER
    _WORKER = SampleGenerator(cfg)


def _generate_worker(index: int) -> dict[str, Any]:
    if _WORKER is None:
        raise RuntimeError("Worker not initialized")
    return _WORKER.generate(index)


@dataclass
class PipelineDirs:
    root: Path
    images: Path
    annotations: Path
    metadata: Path
    database: Path
    logs: Path
    traces: Path

    @classmethod
    def create(cls, root: Path) -> PipelineDirs:
        dirs = cls(
            root=root,
            images=root / "images",
            annotations=root / "annotations",
            metadata=root / "metadata",
            database=root / "database_snapshots",
            logs=root / "logs",
            traces=root / "traces",
        )
        for path in dirs.__dict__.values():
            path.mkdir(parents=True, exist_ok=True)
        return dirs


class SampleGenerator:
    """Owns module instances needed to generate individual samples."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.pipeline_cfg = cfg.get("pipeline", {})
        self.render_cfg = cfg.get("rendering", {})
        self.tracing_cfg = cfg.get("tracing", {})
        self.seed = int(self.pipeline_cfg.get("seed", 42))
        self.output_dir = Path(self.pipeline_cfg.get("output_dir", "outputs"))
        self.dirs = PipelineDirs.create(self.output_dir)
        self.resume = bool(self.pipeline_cfg.get("resume", True))
        self.tracing_enabled = bool(self.tracing_cfg.get("enabled", True))
        self.db = DatabaseSimulator(cfg.get("database", {}), seed=self.seed)
        self.validator = ValidationEngine(cfg)
        self.gt = GroundTruthGenerator(cfg)
        self.readability = ReadabilityValidator(cfg)
        self._renderer = None
        self._use_factory = self.render_cfg.get("renderer") == "factory"

        self._init_extended_modules()

    def _init_extended_modules(self):
        """Initialize extended pipeline modules based on config."""
        template_lib_cfg = self.cfg.get("template_library", {})
        if template_lib_cfg.get("enabled", False):
            self.template_library = TemplateLibrary(
                TemplateLibraryConfig(
                    logo_cache_size=template_lib_cfg.get("logos", {}).get("cache_size", 100),
                    stamp_cache_size=template_lib_cfg.get("stamps", {}).get("cache_size", 50),
                    seed=self.seed,
                )
            )
        else:
            self.template_library = None

        font_cfg = self.cfg.get("font_manager", {})
        if font_cfg.get("enabled", False):
            self.font_manager = FontManager(
                FontManagerConfig(
                    regional_fonts_enabled=True,
                    handwriting_enabled=font_cfg.get("handwriting", {}).get("enabled", True),
                    seed=self.seed,
                )
            )
        else:
            self.font_manager = None

        artifact_cfg = self.cfg.get("artifact_simulator", {})
        if artifact_cfg.get("enabled", False):
            self.artifact_simulator = ArtifactSimulator(
                ArtifactConfig(
                    staple_probability=artifact_cfg.get("staples", {}).get("probability", 0.08),
                    paper_clip_probability=artifact_cfg.get("paper_clips", {}).get("probability", 0.06),
                    hole_punch_probability=artifact_cfg.get("hole_punches", {}).get("probability", 0.05),
                    ink_bleeding_probability=artifact_cfg.get("ink_bleeding", {}).get("probability", 0.04),
                    liquid_stain_probability=0.08,
                    fold_probability=artifact_cfg.get("folds", {}).get("probability", 0.10),
                    tape_probability=artifact_cfg.get("tape_marks", {}).get("probability", 0.04),
                    seed=self.seed,
                )
            )
        else:
            self.artifact_simulator = None

        temporal_cfg = self.cfg.get("temporal_regional", {})
        if temporal_cfg.get("enabled", False):
            era_probs = {}
            for era_name, era_data in temporal_cfg.get("eras", {}).items():
                era_probs[era_name] = era_data.get("probability", 0.25)
            self.temporal_generator = TemporalRegionalGenerator(
                TemporalRegionalConfig(
                    era_probabilities=era_probs if era_probs else None,
                    fiscal_year_edge_cases=temporal_cfg.get("fiscal_year", {}).get("boundary_edge_cases", True),
                    seasonal_enabled=temporal_cfg.get("seasonal", {}).get("enabled", True),
                    seed=self.seed,
                )
            )
        else:
            self.temporal_generator = None

        anomaly_cfg = self.cfg.get("anomaly_injector", {})
        if anomaly_cfg.get("enabled", False):
            fraud_cfg = anomaly_cfg.get("fraud_patterns", {})
            self.anomaly_injector = AnomalyInjector(
                AnomalyConfig(
                    fraud_enabled=fraud_cfg.get("enabled", True),
                    fraud_probability=fraud_cfg.get("overall_probability", 0.08),
                    inconsistency_enabled=anomaly_cfg.get("inconsistencies", {}).get("enabled", True),
                    inconsistency_probability=anomaly_cfg.get("inconsistencies", {}).get("probability", 0.10),
                    partial_doc_enabled=anomaly_cfg.get("partial_documents", {}).get("enabled", True),
                    partial_doc_probability=anomaly_cfg.get("partial_documents", {}).get("probability", 0.05),
                    seed=self.seed,
                )
            )
        else:
            self.anomaly_injector = None

        industry_cfg = self.cfg.get("industry_schema", {})
        if industry_cfg.get("enabled", False):
            self.industry_schema = IndustrySchemaGenerator(
                IndustrySchemaConfig(
                    construction_enabled=industry_cfg.get("construction", {}).get("enabled", True),
                    pharma_enabled=industry_cfg.get("pharma", {}).get("enabled", True),
                    agriculture_enabled=industry_cfg.get("agriculture", {}).get("enabled", True),
                    healthcare_enabled=industry_cfg.get("healthcare", {}).get("enabled", True),
                    logistics_enabled=industry_cfg.get("logistics", {}).get("enabled", True),
                    complex_calculations_enabled=industry_cfg.get("complex_calculations", {}).get("enabled", True),
                    seed=self.seed,
                )
            )
        else:
            self.industry_schema = None

        entity_cfg = self.cfg.get("entity_graph", {})
        if entity_cfg.get("enabled", False):
            vendor_cfg = entity_cfg.get("vendors", {})
            customer_cfg = entity_cfg.get("customers", {})
            product_cfg = entity_cfg.get("products", {})
            self.entity_graph = EntityGraph(
                EntityGraphConfig(
                    num_vendors=vendor_cfg.get("num_vendors", 100),
                    num_customers=customer_cfg.get("num_customers", 200),
                    num_products=product_cfg.get("num_products", 300),
                    vendor_hierarchy_depth=vendor_cfg.get("hierarchy_depth", 3),
                    max_subsidiaries_per_vendor=vendor_cfg.get("max_subsidiaries", 5),
                    customer_credit_limit_range=tuple(customer_cfg.get("credit_limit_range", [50000, 5000000])),
                    payment_delay_probability=customer_cfg.get("payment_delay_probability", 0.3),
                    msme_probability=vendor_cfg.get("msme_probability", 0.4),
                    b2b_customer_probability=customer_cfg.get("b2b_probability", 0.7),
                    seed=self.seed,
                )
            )
            self.entity_graph.generate_vendor_hierarchy()
            self.entity_graph.generate_customer_base()
            self.entity_graph.generate_product_catalog()
        else:
            self.entity_graph = None

        env_cfg = self.cfg.get("environment_simulator", {})
        if env_cfg.get("enabled", False):
            self.environment_simulator = EnvironmentSimulator(
                EnvironmentConfig(
                    time_of_day_weights=env_cfg.get("time_of_day", {}),
                    weather_weights=env_cfg.get("weather", {}),
                    location_weights=env_cfg.get("locations", {}),
                    vehicle_capture_probability=env_cfg.get("vehicle_capture", {}).get("probability", 0.1),
                    seasonal_variation=env_cfg.get("seasonal_weather", True),
                    seed=self.seed,
                )
            )
        else:
            self.environment_simulator = None

        # Initialize Content Enhancement Modules (12 advanced features)
        self._init_content_enhancement_modules()

    def _init_content_enhancement_modules(self):
        """Initialize the 12 content enhancement modules."""
        # 1. Print Technology Simulator
        print_cfg = self.cfg.get("print_tech_simulator", {})
        if print_cfg.get("enabled", False) and PrintTechSimulator is not None:
            self.print_tech_simulator = PrintTechSimulator(
                PrintTechConfig(
                    dot_matrix_probability=print_cfg.get("dot_matrix", {}).get("probability", 0.08),
                    thermal_probability=print_cfg.get("thermal", {}).get("probability", 0.12),
                    carbon_copy_probability=print_cfg.get("carbon_copy", {}).get("probability", 0.05),
                    inkjet_probability=print_cfg.get("inkjet", {}).get("probability", 0.15),
                    laser_probability=print_cfg.get("laser", {}).get("probability", 0.25),
                    photocopy_probability=print_cfg.get("photocopy", {}).get("probability", 0.10),
                    seed=self.seed,
                )
            )
        else:
            self.print_tech_simulator = None

        # 2. Handwriting Overlay
        hw_cfg = self.cfg.get("handwriting_overlay", {})
        if hw_cfg.get("enabled", False) and HandwritingRenderer is not None:
            self.handwriting_renderer = HandwritingRenderer(
                HandwritingConfig(
                    margin_calc_probability=hw_cfg.get("margin_calculations", {}).get("probability", 0.15),
                    strikethrough_probability=hw_cfg.get("strikethroughs", {}).get("probability", 0.10),
                    whiteout_probability=hw_cfg.get("whiteout", {}).get("probability", 0.06),
                    circle_probability=hw_cfg.get("circle_amounts", {}).get("probability", 0.12),
                    checkmark_probability=hw_cfg.get("checkmarks", {}).get("probability", 0.18),
                    initials_probability=hw_cfg.get("initials", {}).get("probability", 0.15),
                    seed=self.seed,
                )
            )
        else:
            self.handwriting_renderer = None

        # 3. Indian Stamps
        stamp_cfg = self.cfg.get("indian_stamps", {})
        if stamp_cfg.get("enabled", False) and IndianStampGenerator is not None:
            self.indian_stamp_generator = IndianStampGenerator(
                IndianStampConfig(
                    oval_stamp_probability=stamp_cfg.get("company_oval", {}).get("probability", 0.20),
                    round_stamp_probability=stamp_cfg.get("round_stamp", {}).get("probability", 0.15),
                    rectangular_probability=stamp_cfg.get("rectangular", {}).get("probability", 0.12),
                    revenue_stamp_probability=stamp_cfg.get("revenue_stamp", {}).get("probability", 0.08),
                    notary_emboss_probability=stamp_cfg.get("notary_emboss", {}).get("probability", 0.03),
                    bank_stamp_probability=stamp_cfg.get("bank_stamp", {}).get("probability", 0.05),
                    seed=self.seed,
                )
            )
        else:
            self.indian_stamp_generator = None

        # 4. Multi-Document Compositor (uses multiple generators)
        multi_cfg = self.cfg.get("multi_document_compositor", {})
        if multi_cfg.get("enabled", False) and StapleGenerator is not None:
            self.multi_doc_compositor = {
                "staple": StapleGenerator() if StapleGenerator else None,
                "sticky_note": StickyNoteGenerator() if StickyNoteGenerator else None,
                "clip": ClipGenerator() if ClipGenerator else None,
                "config": multi_cfg,
            }
        else:
            self.multi_doc_compositor = None

        # 5. Barcode/QR Generator
        barcode_cfg = self.cfg.get("barcode_generator", {})
        if barcode_cfg.get("enabled", False) and BarcodeFactory is not None:
            self.barcode_generator = BarcodeFactory
        else:
            self.barcode_generator = None

        # 6. Data Pattern Generator
        data_cfg = self.cfg.get("data_patterns", {})
        if data_cfg.get("enabled", False) and VendorPatternGenerator is not None:
            self.data_pattern_generator = VendorPatternGenerator(
                DataPatternConfig(
                    vendor_consistency=data_cfg.get("vendor_fingerprints", {}).get("consistency_across_docs", True),
                    seed=self.seed,
                )
            )
        else:
            self.data_pattern_generator = None

        # 7. Bilingual Renderer
        bilingual_cfg = self.cfg.get("bilingual_renderer", {})
        if bilingual_cfg.get("enabled", False) and BilingualDocumentRenderer is not None:
            self.bilingual_renderer = BilingualDocumentRenderer(
                BilingualConfig(
                    regional_numeral_probability=bilingual_cfg.get("regional_numerals", {}).get("probability", 0.15),
                    regional_amounts_in_words=bilingual_cfg.get("amounts_in_words", {}).get("regional_language", True),
                    transliteration_probability=bilingual_cfg.get("transliteration", {}).get("probability", 0.3),
                    seed=self.seed,
                )
            )
        else:
            self.bilingual_renderer = None

        # 8. Security Features
        security_cfg = self.cfg.get("security_features", {})
        if security_cfg.get("enabled", False) and SecurityFeatureApplicator is not None:
            self.security_generator = SecurityFeatureApplicator(
                SecurityConfig(
                    microprinting_probability=security_cfg.get("microprinting", {}).get("probability", 0.08),
                    guilloche_probability=security_cfg.get("guilloche", {}).get("probability", 0.06),
                    void_pantograph_probability=security_cfg.get("void_pantograph", {}).get("probability", 0.05),
                    watermark_probability=security_cfg.get("watermarks", {}).get("probability", 0.15),
                    perforation_probability=security_cfg.get("perforations", {}).get("probability", 0.04),
                    seed=self.seed,
                )
            )
        else:
            self.security_generator = None

        # 9. Photography Context
        photo_cfg = self.cfg.get("photography_context", {})
        if photo_cfg.get("enabled", False) and PhotographyContextSimulator is not None:
            self.photography_simulator = PhotographyContextSimulator(
                PhotographyConfig(
                    desk_probability=photo_cfg.get("desk_capture", {}).get("probability", 0.35),
                    handheld_probability=photo_cfg.get("handheld_capture", {}).get("probability", 0.25),
                    finger_shadow_probability=photo_cfg.get("shadow_effects", {}).get("finger_probability", 0.15),
                    hand_shadow_probability=photo_cfg.get("shadow_effects", {}).get("hand_probability", 0.10),
                    seed=self.seed,
                )
            )
        else:
            self.photography_simulator = None

        # 10. Wear Storytelling
        wear_cfg = self.cfg.get("wear_storytelling", {})
        if wear_cfg.get("enabled", False) and WearStoryGenerator is not None:
            self.wear_generator = WearStoryGenerator(
                WearConfig(
                    envelope_fold_probability=wear_cfg.get("fold_patterns", {}).get("probability", 0.10),
                    wallet_fold_probability=wear_cfg.get("wallet_fold_patterns", {}).get("probability", 0.05),
                    coffee_ring_probability=wear_cfg.get("stain_patterns", {}).get("probability", 0.06),
                    clip_mark_probability=wear_cfg.get("clip_marks", {}).get("probability", 0.08),
                    staple_tear_probability=wear_cfg.get("tear_patterns", {}).get("probability", 0.05),
                    sun_fade_probability=wear_cfg.get("fade_patterns", {}).get("probability", 0.08),
                    handling_wear_probability=wear_cfg.get("wear_narratives", {}).get("probability", 0.12),
                    seed=self.seed,
                )
            )
        else:
            self.wear_generator = None

        # 11. Time Period Authenticity
        time_cfg = self.cfg.get("time_period_authenticity", {})
        if time_cfg.get("enabled", False) and TimePeriodAuthenticityGenerator is not None:
            self.time_period_generator = TimePeriodAuthenticityGenerator(
                TimePeriodConfig(
                    strict_authenticity=time_cfg.get("strict_authenticity", True),
                )
            )
        else:
            self.time_period_generator = None

        # 12. Field-Level Variations
        field_cfg = self.cfg.get("field_level_variations", {})
        if field_cfg.get("enabled", False) and FieldLevelVariationGenerator is not None:
            self.field_variation_generator = FieldLevelVariationGenerator(
                VariationConfig(
                    sequence_gap_probability=field_cfg.get("invoice_number_gaps", {}).get("gap_probability", 0.15),
                    date_drift_probability=field_cfg.get("date_format_drift", {}).get("drift_probability", 0.20),
                    amount_correction_probability=field_cfg.get("amount_corrections", {}).get("probability", 0.08),
                    typo_probability=field_cfg.get("typo_corrections", {}).get("probability", 0.12),
                    alignment_shift_probability=field_cfg.get("alignment_shifts", {}).get("probability", 0.25),
                    print_quality_variation=field_cfg.get("print_quality_variation", {}).get("probability", 0.15),
                )
            )
        else:
            self.field_variation_generator = None

    def _get_renderer(self, seed_offset: int):
        """Get or create renderer based on config."""
        if self._use_factory:
            if self._renderer is None:
                from pipeline.renderer_factory import RendererFactory

                self._renderer = RendererFactory(self.cfg, seed=self.seed)
            return self._renderer
        return TemplateRenderer(self.cfg, seed=self.seed + seed_offset)

    def _build_extended_context(
        self,
        industry: str,
        locale: str,
        diversity_profile: dict[str, Any],
        tracer: Tracer,
    ) -> dict[str, Any]:
        """Build extended context from all extended modules."""
        context: dict[str, Any] = {}

        if self.temporal_generator:
            temporal_obj = self.temporal_generator.generate_temporal_context()
            temporal_ctx = {
                "document_date": temporal_obj.document_date.isoformat() if hasattr(temporal_obj, "document_date") else None,
                "era": getattr(temporal_obj, "era", None),
                "fiscal_year": getattr(temporal_obj, "fiscal_year", None),
                "quarter": getattr(temporal_obj, "quarter", None),
                "is_year_end": getattr(temporal_obj, "is_year_end", None),
                "is_quarter_end": getattr(temporal_obj, "is_quarter_end", None),
                "season": getattr(temporal_obj, "season", None),
                "seasonal_effects": getattr(temporal_obj, "seasonal_effects", []),
                "damage_probability": getattr(temporal_obj, "damage_probability", 0.0),
            }
            context["temporal"] = temporal_ctx
            tracer.log(
                "temporal_context",
                {"era": temporal_ctx.get("era", "unknown"), "fiscal_year": temporal_ctx.get("fiscal_year")},
                module="temporal_regional",
                result="generated",
            )

        if self.entity_graph:
            transaction_ctx = self.entity_graph.build_transaction_context()
            context["entities"] = transaction_ctx
            tracer.log(
                "entity_context",
                {
                    "vendor_id": transaction_ctx.get("vendor", {}).get("id"),
                    "customer_id": transaction_ctx.get("customer", {}).get("id"),
                    "num_items": len(transaction_ctx.get("line_items", [])),
                },
                module="entity_graph",
                result="generated",
            )

        if self.industry_schema and industry in ["construction", "pharma", "agriculture", "healthcare", "logistics"]:
            base_doc_type = diversity_profile.get("base_doc_type", "tax_invoice") if diversity_profile else "tax_invoice"
            industry_fields, industry_ctx = self.industry_schema.generate_industry_fields(industry, base_doc_type, {})
            context["industry_fields"] = industry_fields
            tracer.log(
                "industry_fields",
                {"industry": industry, "num_fields": len(industry_fields)},
                module="industry_schema",
                result="generated",
            )

        if self.environment_simulator:
            env_ctx = self.environment_simulator.generate_environment_context()
            context["environment"] = env_ctx
            tracer.log(
                "environment_context",
                {
                    "time_of_day": env_ctx.get("time_of_day"),
                    "weather": env_ctx.get("weather"),
                    "location": env_ctx.get("location"),
                },
                module="environment_simulator",
                result="generated",
            )

        if self.anomaly_injector:
            anomaly_ctx = self.anomaly_injector.generate_anomaly_context()
            context["anomalies"] = anomaly_ctx
            if anomaly_ctx.get("fraud_pattern"):
                tracer.log(
                    "anomaly_injection",
                    {"fraud_pattern": anomaly_ctx.get("fraud_pattern", {}).get("type")},
                    module="anomaly_injector",
                    result="fraud_injected",
                )

        if self.template_library:
            context["template_elements"] = {
                "logo_available": True,
                "stamp_available": True,
                "watermark_available": True,
                "letterhead_available": True,
            }

        if self.font_manager:
            lang = locale.split("_")[0] if "_" in locale else "english"
            font_ctx = {
                "regional_font": self.font_manager.get_font_for_language(lang) if hasattr(self.font_manager, "get_font_for_language") else None,
                "handwriting_available": self.font_manager is not None,
            }
            context["fonts"] = font_ctx

        if self.artifact_simulator:
            context["artifacts_enabled"] = True

        # Add content enhancement module contexts
        context.update(self._build_content_enhancement_context(locale, tracer))

        return context

    def _build_content_enhancement_context(
        self,
        locale: str,
        tracer: Tracer,
    ) -> dict[str, Any]:
        """Build context from the 12 content enhancement modules."""
        context: dict[str, Any] = {}

        # 1. Print Technology
        if self.print_tech_simulator:
            try:
                if hasattr(self.print_tech_simulator, "select_print_technology"):
                    print_ctx = self.print_tech_simulator.select_print_technology()
                else:
                    print_ctx = {"technology": "laser", "quality": "normal"}
                context["print_technology"] = print_ctx
                tracer.log(
                    "print_tech_selection",
                    {"tech": print_ctx.get("technology", "laser")},
                    module="print_tech_simulator",
                    result="selected",
                )
            except Exception as e:
                LOGGER.debug(f"Print tech context failed: {e}")

        # 2. Handwriting Overlay
        if self.handwriting_renderer:
            try:
                context["handwriting_enabled"] = True
                if hasattr(self.handwriting_renderer, "get_planned_elements"):
                    context["handwriting_elements"] = self.handwriting_renderer.get_planned_elements()
                elif hasattr(self.handwriting_renderer, "plan_annotations"):
                    context["handwriting_elements"] = self.handwriting_renderer.plan_annotations()
                else:
                    context["handwriting_elements"] = {}
            except Exception as e:
                LOGGER.debug(f"Handwriting context failed: {e}")

        # 3. Indian Stamps
        if self.indian_stamp_generator:
            try:
                context["stamps_enabled"] = True
                if hasattr(self.indian_stamp_generator, "plan_stamps"):
                    stamp_plan = self.indian_stamp_generator.plan_stamps()
                elif hasattr(self.indian_stamp_generator, "generate_stamp_plan"):
                    stamp_plan = self.indian_stamp_generator.generate_stamp_plan()
                else:
                    stamp_plan = {}
                context["planned_stamps"] = stamp_plan
            except Exception as e:
                LOGGER.debug(f"Stamp context failed: {e}")

        # 4. Multi-Document Compositor
        if self.multi_doc_compositor:
            try:
                context["multi_doc_enabled"] = True
                if isinstance(self.multi_doc_compositor, dict):
                    context["composition_plan"] = {
                        "staple_enabled": self.multi_doc_compositor.get("staple") is not None,
                        "sticky_note_enabled": self.multi_doc_compositor.get("sticky_note") is not None,
                        "clip_enabled": self.multi_doc_compositor.get("clip") is not None,
                    }
                elif hasattr(self.multi_doc_compositor, "plan_composition"):
                    context["composition_plan"] = self.multi_doc_compositor.plan_composition()
                else:
                    context["composition_plan"] = {}
            except Exception as e:
                LOGGER.debug(f"Multi-doc context failed: {e}")

        # 5. Barcode/QR
        if self.barcode_generator:
            context["barcode_qr_enabled"] = True

        # 6. Data Patterns
        if self.data_pattern_generator:
            try:
                if hasattr(self.data_pattern_generator, "generate_patterns"):
                    pattern_ctx = self.data_pattern_generator.generate_patterns()
                elif hasattr(self.data_pattern_generator, "generate_vendor_fingerprint"):
                    pattern_ctx = {"vendor": self.data_pattern_generator.generate_vendor_fingerprint()}
                else:
                    pattern_ctx = {}
                context["data_patterns"] = pattern_ctx
                tracer.log(
                    "data_patterns",
                    {"patterns_count": len(pattern_ctx) if isinstance(pattern_ctx, dict) else 0},
                    module="data_patterns",
                    result="generated",
                )
            except Exception as e:
                LOGGER.debug(f"Data patterns context failed: {e}")

        # 7. Bilingual Rendering
        if self.bilingual_renderer:
            try:
                lang = locale.split("_")[0] if "_" in locale else locale.replace("_mixed", "")
                if hasattr(self.bilingual_renderer, "get_rendering_context"):
                    bilingual_ctx = self.bilingual_renderer.get_rendering_context(lang)
                elif hasattr(self.bilingual_renderer, "get_config_for_language"):
                    bilingual_ctx = self.bilingual_renderer.get_config_for_language(lang)
                else:
                    bilingual_ctx = {"language": lang}
                context["bilingual"] = bilingual_ctx
            except Exception as e:
                LOGGER.debug(f"Bilingual context failed: {e}")

        # 8. Security Features
        if self.security_generator:
            try:
                context["security_enabled"] = True
                if hasattr(self.security_generator, "plan_features"):
                    security_plan = self.security_generator.plan_features()
                elif hasattr(self.security_generator, "generate_plan"):
                    security_plan = self.security_generator.generate_plan()
                else:
                    security_plan = {}
                context["security_features"] = security_plan
            except Exception as e:
                LOGGER.debug(f"Security features context failed: {e}")

        # 9. Photography Context
        if self.photography_simulator:
            try:
                if hasattr(self.photography_simulator, "generate_context"):
                    photo_ctx = self.photography_simulator.generate_context()
                elif hasattr(self.photography_simulator, "generate_capture_context"):
                    photo_ctx = self.photography_simulator.generate_capture_context()
                else:
                    photo_ctx = {"capture_type": "desk"}
                context["photography"] = photo_ctx
                tracer.log(
                    "photography_context",
                    {
                        "capture_type": photo_ctx.get("capture_type"),
                        "props": photo_ctx.get("props", []),
                    },
                    module="photography_context",
                    result="generated",
                )
            except Exception as e:
                LOGGER.debug(f"Photography context failed: {e}")

        # 10. Wear Storytelling
        if self.wear_generator:
            try:
                if hasattr(self.wear_generator, "generate_wear_story"):
                    wear_ctx = self.wear_generator.generate_wear_story()
                elif hasattr(self.wear_generator, "generate_story"):
                    wear_ctx = self.wear_generator.generate_story()
                else:
                    wear_ctx = {}
                context["wear_story"] = wear_ctx
                tracer.log(
                    "wear_story",
                    {"narrative": wear_ctx.get("narrative_type", wear_ctx.get("story_type"))},
                    module="wear_storytelling",
                    result="generated",
                )
            except Exception as e:
                LOGGER.debug(f"Wear story context failed: {e}")

        # 11. Time Period Authenticity
        if self.time_period_generator:
            try:
                if hasattr(self.time_period_generator, "generate_authentic_document_config"):
                    era_ctx = self.time_period_generator.generate_authentic_document_config()
                elif hasattr(self.time_period_generator, "generate_config"):
                    era_ctx = self.time_period_generator.generate_config()
                else:
                    era_ctx = {}
                context["time_period"] = era_ctx
                tracer.log(
                    "time_period",
                    {"era": era_ctx.get("era")},
                    module="time_period_authenticity",
                    result="generated",
                )
            except Exception as e:
                LOGGER.debug(f"Time period context failed: {e}")

        # 12. Field-Level Variations
        if self.field_variation_generator:
            try:
                context["field_variations_enabled"] = True
                if hasattr(self.field_variation_generator, "generate_document_variations"):
                    variation_plan = self.field_variation_generator.generate_document_variations()
                else:
                    variation_plan = {}
                context["field_variations"] = variation_plan
            except Exception as e:
                LOGGER.debug(f"Field variations context failed: {e}")

        return context

    def _apply_content_enhancements(
        self,
        image,
        extended_context: dict[str, Any],
        tracer: Tracer,
    ):
        """Apply content enhancement effects to the image."""
        from PIL import Image

        applied_effects = []

        # 1. Apply Print Technology effects
        if self.print_tech_simulator and extended_context.get("print_technology"):
            print_ctx = extended_context["print_technology"]
            tech = print_ctx.get("technology")
            if tech and hasattr(self.print_tech_simulator, f"apply_{tech}"):
                try:
                    image = getattr(self.print_tech_simulator, f"apply_{tech}")(image, print_ctx)
                    applied_effects.append(f"print_tech:{tech}")
                except Exception as e:
                    LOGGER.debug(f"Print tech effect failed: {e}")

        # 2. Apply Handwriting Overlay
        if self.handwriting_renderer and extended_context.get("handwriting_enabled"):
            try:
                elements = extended_context.get("handwriting_elements", {})
                if elements:
                    image = self.handwriting_renderer.apply_to_image(image, elements)
                    applied_effects.append("handwriting")
            except Exception as e:
                LOGGER.debug(f"Handwriting overlay failed: {e}")

        # 3. Apply Indian Stamps
        if self.indian_stamp_generator and extended_context.get("stamps_enabled"):
            try:
                stamp_plan = extended_context.get("planned_stamps", {})
                if stamp_plan:
                    image = self.indian_stamp_generator.apply_stamps(image, stamp_plan)
                    applied_effects.append("stamps")
            except Exception as e:
                LOGGER.debug(f"Stamp application failed: {e}")

        # 4. Apply Security Features
        if self.security_generator and extended_context.get("security_enabled"):
            try:
                security_plan = extended_context.get("security_features", {})
                if security_plan:
                    image = self.security_generator.apply_features(image, security_plan)
                    applied_effects.append("security")
            except Exception as e:
                LOGGER.debug(f"Security features failed: {e}")

        # 5. Apply Photography Context
        if self.photography_simulator and extended_context.get("photography"):
            try:
                photo_ctx = extended_context["photography"]
                image = self.photography_simulator.apply_context(image, photo_ctx)
                applied_effects.append(f"photo:{photo_ctx.get('capture_type', 'unknown')}")
            except Exception as e:
                LOGGER.debug(f"Photography context failed: {e}")

        # 6. Apply Wear Storytelling
        if self.wear_generator and extended_context.get("wear_story"):
            try:
                wear_ctx = extended_context["wear_story"]
                image = self.wear_generator.apply_wear(image, wear_ctx)
                applied_effects.append(f"wear:{wear_ctx.get('narrative_type', 'random')}")
            except Exception as e:
                LOGGER.debug(f"Wear storytelling failed: {e}")

        if applied_effects:
            tracer.log(
                "content_enhancements",
                {"effects": applied_effects},
                module="orchestrator",
                result="applied",
            )

        return image

    def generate(self, index: int) -> dict[str, Any]:
        sample_id = f"{index:08d}"
        image_path = self.dirs.images / f"{sample_id}.jpg"
        ann_path = self.dirs.annotations / f"{sample_id}.json"
        trace_path = self.dirs.traces / f"{sample_id}_trace.json"

        if self.resume and image_path.exists() and ann_path.exists():
            return {
                "sample_id": sample_id,
                "status": "skipped",
                "image": str(image_path),
                "annotation": str(ann_path),
            }

        sample_seed = self.seed + index * 1009
        tracer = Tracer(
            sample_id=sample_id,
            seed=sample_seed,
            enabled=self.tracing_enabled,
        )

        with tracer:
            rng = random.Random(sample_seed)

            with tracer.stage("diversity_sampling"):
                doc_type = weighted_choice(self.cfg.get("document_types", {"tax_invoice": 1.0}), rng)
                industry = weighted_choice(self.cfg.get("industries", {"retail": 1.0}), rng)
                locale = weighted_choice(self.cfg.get("locales", {"english_only": 1.0}), rng)
                template_variant = rng.randrange(max(1, int(self.render_cfg.get("num_templates", 20))))
                diversity = DiversitySampler(self.cfg, seed=self.seed + index * 13).sample(doc_type, industry, locale)

                profile_dict = diversity.to_dict()
                profile_dict["all_tags"] = diversity.all_tags

                tracer.set_metadata(
                    doc_type=doc_type,
                    industry=industry,
                    locale=locale,
                    template_variant=template_variant,
                    diversity_tags=diversity.all_tags,
                    compound_scenario=diversity.compound_scenario,
                )
                tracer.log(
                    "diversity_sampling",
                    {
                        "doc_type": doc_type,
                        "industry": industry,
                        "locale": locale,
                        "template_variant": template_variant,
                        "compound_scenario": diversity.compound_scenario,
                        "tags": diversity.all_tags,
                    },
                    module="orchestrator",
                    result="sampled",
                )

            with tracer.stage("extended_context"):
                extended_context = self._build_extended_context(industry, locale, profile_dict, tracer)

            with tracer.stage("content_generation"):
                content = ContentGenerator(self.db, self.cfg, seed=self.seed + index * 17)
                pkg = content.generate(
                    sample_id,
                    diversity.base_doc_type,
                    industry,
                    locale,
                    template_variant,
                    diversity_profile=profile_dict,
                )
                pkg.doc_type = diversity.requested_doc_type
                pkg.diversity_profile = profile_dict
                pkg.extended_context = extended_context
                tracer.log(
                    "content_generation",
                    {"base_doc_type": diversity.base_doc_type, "requested_doc_type": diversity.requested_doc_type},
                    module="orchestrator",
                    result="generated",
                )

            with tracer.stage("rendering"):
                renderer = self._get_renderer(index * 19)
                render_metadata = {}

                if self._use_factory:
                    result = renderer.render(pkg, profile=profile_dict)
                    clean = result.image
                    render_metadata = {
                        "backend": result.backend_used.value,
                        "render_time_ms": result.render_time_ms,
                    }
                else:
                    clean = renderer.render(pkg)

                clean_size = clean.size
                tracer.log(
                    "rendering",
                    {"clean_size": clean_size, "use_factory": self._use_factory, **render_metadata},
                    module="orchestrator",
                    result="rendered",
                )

            with tracer.stage("augmentation"):
                env_params = None
                if self.environment_simulator and "environment" in extended_context:
                    env_params = self.environment_simulator.generate_augmentation_params(extended_context["environment"])

                augmenter = AugmentationEngine(
                    self.cfg,
                    seed=self.seed + index * 23,
                )

                max_attempts = 3
                final_attempt = 0
                for attempt in range(max_attempts):
                    final_attempt = attempt
                    augmented, H = augmenter.augment(clean, profile=profile_dict)

                    if self.readability.quick_check(augmented):
                        break

                    if attempt < max_attempts - 1:
                        LOGGER.warning(
                            "Sample %s: readability check failed (attempt %d), regenerating",
                            sample_id,
                            attempt + 1,
                        )
                        tracer.log(
                            "readability_retry",
                            {"attempt": attempt + 1},
                            module="orchestrator",
                            result="failed_quick_check",
                        )
                        augmenter = AugmentationEngine(self.cfg, seed=self.seed + index * 23 + attempt + 1)

                if self.artifact_simulator and extended_context.get("artifacts_enabled"):
                    art_cfg = self.cfg.get("artifact_simulator", {})
                    artifact_probs = {
                        "staple": art_cfg.get("staples", {}).get("probability", 0.08),
                        "paper_clip": art_cfg.get("paper_clips", {}).get("probability", 0.06),
                        "hole_punch": art_cfg.get("hole_punches", {}).get("probability", 0.05),
                        "stain": art_cfg.get("liquid_stain", {}).get("probability", 0.08),
                        "fold": art_cfg.get("folds", {}).get("probability", 0.10),
                        "tape": art_cfg.get("tape_marks", {}).get("probability", 0.04),
                        "ink_bleed": art_cfg.get("ink_bleeding", {}).get("probability", 0.04),
                    }
                    artifact_result = self.artifact_simulator.apply_random_artifacts(augmented, artifact_probs)
                    if artifact_result:
                        augmented, artifact_list = artifact_result
                        tracer.log(
                            "artifact_application",
                            {"artifacts_applied": artifact_list},
                            module="artifact_simulator",
                            result="applied",
                        )

                # Apply content enhancement effects
                augmented = self._apply_content_enhancements(augmented, extended_context, tracer)

                augmented_size = augmented.size
                local_corners = transform_corners(clean_size, H)
                tracer.log(
                    "augmentation_complete",
                    {
                        "augmented_size": augmented_size,
                        "attempts_used": final_attempt + 1,
                        "homography": np.asarray(H).tolist(),
                        "environment_applied": env_params is not None,
                    },
                    module="orchestrator",
                    result="augmented",
                )

            with tracer.stage("compositing"):
                compositor = BackgroundCompositor(self.cfg, seed=self.seed + index * 29)
                scene, composition = compositor.composite(augmented, local_corners=local_corners, profile=profile_dict)
                tracer.log(
                    "compositing",
                    {
                        "final_size": scene.size,
                        "background_type": composition.background_type,
                        "document_scale": composition.document_scale,
                        "is_partial": composition.is_partial_document,
                    },
                    module="orchestrator",
                    result="composited",
                )

            with tracer.stage("validation"):
                readability_report = self.readability.validate(scene)
                validation = self.validator.validate(pkg)
                tracer.log(
                    "validation",
                    {
                        "readability_grade": readability_report.grade.value,
                        "validation_status": validation.status,
                    },
                    module="orchestrator",
                    result=validation.status,
                )

            with tracer.stage("ground_truth"):
                rel_image = str(image_path.relative_to(self.output_dir))
                ctx = GroundTruthContext(
                    image_path=rel_image,
                    clean_size=clean_size,
                    augmented_size=augmented_size,
                    perspective_homography=np.asarray(H).tolist(),
                    composition=composition,
                    validation=validation,
                )
                annotation = self.gt.generate(pkg, ctx)
                annotation["render_metadata"] = render_metadata
                annotation["readability"] = readability_report.to_dict()

                if extended_context:
                    annotation["extended_context"] = {
                        "temporal": extended_context.get("temporal", {}),
                        "environment": {
                            "time_of_day": extended_context.get("environment", {}).get("time_of_day"),
                            "weather": extended_context.get("environment", {}).get("weather"),
                            "location": extended_context.get("environment", {}).get("location"),
                        }
                        if extended_context.get("environment")
                        else None,
                        "anomalies": extended_context.get("anomalies", {}),
                        "industry_fields": extended_context.get("industry_fields"),
                    }
                    # Add content enhancement contexts
                    annotation["content_enhancements"] = {
                        "print_technology": extended_context.get("print_technology"),
                        "handwriting": extended_context.get("handwriting_elements") if extended_context.get("handwriting_enabled") else None,
                        "stamps": extended_context.get("planned_stamps") if extended_context.get("stamps_enabled") else None,
                        "security_features": extended_context.get("security_features") if extended_context.get("security_enabled") else None,
                        "photography": extended_context.get("photography"),
                        "wear_story": extended_context.get("wear_story"),
                        "time_period": extended_context.get("time_period"),
                        "data_patterns": extended_context.get("data_patterns"),
                        "bilingual": extended_context.get("bilingual"),
                        "field_variations": extended_context.get("field_variations"),
                    }

            with tracer.stage("save"):
                image_path.parent.mkdir(parents=True, exist_ok=True)
                scene.save(
                    image_path,
                    format="JPEG",
                    quality=int(self.pipeline_cfg.get("jpeg_quality", 92)),
                    optimize=True,
                )
                self.gt.write_json(annotation, ann_path)

                if self.tracing_enabled:
                    tracer.save(trace_path)

                tracer.log(
                    "save",
                    {"image_path": str(image_path), "annotation_path": str(ann_path)},
                    module="orchestrator",
                    result="saved",
                )

        return {
            "sample_id": sample_id,
            "status": "generated",
            "validation_status": validation.status,
            "readability_grade": readability_report.grade.value,
            "image": str(image_path),
            "annotation": str(ann_path),
            "trace": str(trace_path) if self.tracing_enabled else None,
        }


class DatasetOrchestrator:
    """Top-level pipeline runner with resume, batching, and parallelism."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.pipeline_cfg = cfg.get("pipeline", {})
        self.parallel_cfg = cfg.get("parallelism", {})
        self.output_dir = Path(self.pipeline_cfg.get("output_dir", "outputs"))
        self.dirs = PipelineDirs.create(self.output_dir)
        self.seed = int(self.pipeline_cfg.get("seed", 42))
        self.num_samples = int(self.pipeline_cfg.get("num_samples", 100))
        self._setup_logging()

    def run(self, start_index: int = 0, num_samples: int | None = None) -> list[dict[str, Any]]:
        total = self.num_samples if num_samples is None else int(num_samples)
        indices = list(range(start_index, start_index + total))
        LOGGER.info("Starting generation: %s samples -> %s", len(indices), self.output_dir)
        self._write_metadata()
        self._save_database_snapshot()

        framework = self.parallel_cfg.get("framework", "sequential")
        workers = int(self.parallel_cfg.get("num_workers", 1))
        if framework == "multiprocessing" and workers > 1:
            results = self._run_multiprocessing(indices, workers)
        elif framework == "ray":
            results = self._run_ray_or_fallback(indices)
        else:
            gen = SampleGenerator(self.cfg)
            results = [gen.generate(i) for i in indices]
            for n, result in enumerate(results, 1):
                self._log_progress(n, len(indices), result)

        self._write_manifest()
        LOGGER.info(
            "Finished generation. Generated=%s skipped=%s",
            count_status(results, "generated"),
            count_status(results, "skipped"),
        )
        return results

    def _run_multiprocessing(self, indices: Sequence[int], workers: int) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        with mp.Pool(processes=workers, initializer=_init_worker, initargs=(self.cfg,)) as pool:
            for n, result in enumerate(pool.imap_unordered(_generate_worker, indices), 1):
                results.append(result)
                self._log_progress(n, len(indices), result)
        return sorted(results, key=lambda r: r["sample_id"])

    def _run_ray_or_fallback(self, indices: Sequence[int]) -> list[dict[str, Any]]:
        try:
            import ray
        except ImportError:
            LOGGER.warning("Ray requested but not installed; falling back to multiprocessing/sequential.")
            workers = int(self.parallel_cfg.get("num_workers", 1))
            if workers > 1:
                return self._run_multiprocessing(indices, workers)
            gen = SampleGenerator(self.cfg)
            return [gen.generate(i) for i in indices]

        ray.init(ignore_reinit_error=True)
        cfg = self.cfg

        @ray.remote
        def _ray_generate(i: int) -> dict[str, Any]:
            return SampleGenerator(cfg).generate(i)

        refs = [_ray_generate.remote(i) for i in indices]
        results = ray.get(refs)
        ray.shutdown()
        return sorted(results, key=lambda r: r["sample_id"])

    def _write_metadata(self) -> None:
        try:
            import yaml

            (self.dirs.metadata / "pipeline_config.yaml").write_text(
                yaml.safe_dump(self.cfg, sort_keys=False),
                encoding="utf-8",
            )
        except Exception:
            (self.dirs.metadata / "pipeline_config.json").write_text(
                json.dumps(self.cfg, indent=2),
                encoding="utf-8",
            )

    def _save_database_snapshot(self) -> None:
        marker = self.dirs.database / "_SUCCESS"
        if self.pipeline_cfg.get("resume", True) and marker.exists():
            return
        db = DatabaseSimulator(self.cfg.get("database", {}), seed=self.seed)
        db.save_snapshot(str(self.dirs.database))
        marker.write_text("ok\n", encoding="utf-8")

    def _write_manifest(self) -> None:
        manifest_path = self.dirs.metadata / "manifest.jsonl"
        rows = []
        for ann in sorted(self.dirs.annotations.glob("*.json")):
            sample_id = ann.stem
            img = self.dirs.images / f"{sample_id}.jpg"
            if img.exists():
                rows.append(
                    {
                        "sample_id": sample_id,
                        "image": str(img.relative_to(self.output_dir)),
                        "annotation": str(ann.relative_to(self.output_dir)),
                    }
                )
        manifest_path.write_text(
            "\n".join(json.dumps(r) for r in rows) + ("\n" if rows else ""),
            encoding="utf-8",
        )

    def _setup_logging(self) -> None:
        level = getattr(
            logging,
            str(self.pipeline_cfg.get("log_level", "INFO")).upper(),
            logging.INFO,
        )
        logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    def _log_progress(self, n: int, total: int, result: dict[str, Any]) -> None:
        if n == 1 or n == total or n % max(1, total // 20) == 0:
            LOGGER.info("[%s/%s] %s %s", n, total, result.get("status"), result.get("sample_id"))


def weighted_choice(weights: dict[str, float], rng: random.Random) -> str:
    items = [(k, float(v)) for k, v in weights.items() if float(v) > 0]
    if not items:
        raise ValueError("Weighted choice received no positive weights")
    total = sum(v for _, v in items)
    r = rng.random() * total
    upto = 0.0
    for key, weight in items:
        upto += weight
        if upto >= r:
            return key
    return items[-1][0]


def transform_corners(size: tuple[int, int], H: np.ndarray) -> list[list[float]]:
    w, h = size
    corners = np.array([[0, 0, 1], [w, 0, 1], [w, h, 1], [0, h, 1]], dtype=np.float64).T
    H = np.asarray(H, dtype=np.float64)
    if H.shape != (3, 3):
        H = np.eye(3, dtype=np.float64)
    mapped = H @ corners
    mapped /= np.where(np.abs(mapped[2:3]) < 1e-9, 1.0, mapped[2:3])
    return [[round(float(x), 3), round(float(y), 3)] for x, y in mapped[:2].T]


def count_status(results: Iterable[dict[str, Any]], status: str) -> int:
    return sum(1 for r in results if r.get("status") == status)
