"""
diversity_sampler.py
--------------------
Central taxonomy sampler for document, semantic, layout, capture, tool-use, and
compound diversity.  The rest of the pipeline consumes the sampled profile so
coverage is explicit in ground truth instead of being accidental side effects.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

EXTENDED_DOCUMENT_TYPES = {
    "self_billing_invoice": "tax_invoice",
    "debit_note": "credit_note",
    "payment_ack_receipt": "receipt_pos",
    "petty_cash_voucher": "expense_claim",
    "blanket_po": "purchase_order",
    "delivery_challan": "grn",
    "e_way_bill": "grn",
    "airway_bill": "grn",
    "bill_of_lading": "grn",
    "insurance_policy": "contract",
}


@dataclass
class DiversityProfile:
    requested_doc_type: str
    base_doc_type: str
    layout_tags: List[str] = field(default_factory=list)
    semantic_tags: List[str] = field(default_factory=list)
    capture_tags: List[str] = field(default_factory=list)
    background_tags: List[str] = field(default_factory=list)
    print_tags: List[str] = field(default_factory=list)
    tool_tags: List[str] = field(default_factory=list)
    industry_tags: List[str] = field(default_factory=list)
    compound_scenario: Optional[str] = None
    difficulty: str = "normal"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @property
    def all_tags(self) -> List[str]:
        tags: List[str] = []
        for values in (
            self.layout_tags,
            self.semantic_tags,
            self.capture_tags,
            self.background_tags,
            self.print_tags,
            self.tool_tags,
            self.industry_tags,
        ):
            tags.extend(values)
        if self.compound_scenario:
            tags.append(self.compound_scenario)
        return tags

    def has(self, tag: str) -> bool:
        return tag in self.all_tags


class DiversitySampler:
    """Samples taxonomy profiles using config weights and hard document constraints."""

    def __init__(self, cfg: Dict[str, Any], seed: int = 0):
        self.cfg = cfg.get("diversity", {})
        self.rng = random.Random(seed)

    def sample(self, requested_doc_type: str, industry: str, locale: str) -> DiversityProfile:
        base_doc_type = EXTENDED_DOCUMENT_TYPES.get(requested_doc_type, requested_doc_type)
        profile = DiversityProfile(
            requested_doc_type=requested_doc_type,
            base_doc_type=base_doc_type,
            difficulty=self._choice({"normal": 0.55, "hard": 0.30, "critical": 0.15}),
        )
        profile.layout_tags = self._sample_layout_tags(requested_doc_type)
        profile.semantic_tags = self._sample_semantic_tags(locale, requested_doc_type)
        profile.capture_tags = self._sample_capture_tags(requested_doc_type)
        profile.background_tags = self._sample_background_tags(industry)
        profile.print_tags = self._sample_print_tags(requested_doc_type)
        profile.tool_tags = self._sample_tool_tags()
        profile.industry_tags = self._industry_tags(industry)
        self._apply_compound(profile, requested_doc_type, locale, industry)
        return profile

    def _sample_layout_tags(self, doc_type: str) -> List[str]:
        tags = self._multi(
            {
                "two_column_body": 0.26,
                "sidebar_marginalia": 0.16,
                "box_form_grid": 0.22,
                "checkboxes_radio": 0.18,
                "signature_stamp_blocks": 0.32,
                "continued_table": 0.14,
                "page_number_field_confusion": 0.14,
                "annexure_attachment": 0.16,
                "web_portal_screenshot": 0.12,
                "email_forward_wrapper": 0.10,
                "qr_code_or_hyperlink": 0.18,
                "non_tabular_itemization": 0.16,
                "missing_unlabelled_columns": 0.14,
                "header_footer_misplaced": 0.16,
                "dense_multiline_cells": 0.12,
                "merged_header_cells": 0.14,
                "rotated_column_headers": 0.08,
                # Additional table structure tags from Extended Taxonomy
                "merged_cells": 0.16,  # Non-header merged cells (spanning multiple columns/rows)
                "irregular_cells": 0.12,  # Cells with non-uniform borders or alignment
                "multi_row_headers": 0.10,  # Multi-level header rows (e.g., category > subcategory)
                "hidden_text_pdf": 0.04,  # Invisible/white text in PDF layer
            }
        )
        if doc_type in {"receipt_pos", "payment_ack_receipt"}:
            tags.append("narrow_thermal_layout")
        if doc_type in {"petty_cash_voucher", "expense_claim"}:
            tags.append("minimal_form_layout")
        return sorted(set(tags))

    def _sample_semantic_tags(self, locale: str, doc_type: str) -> List[str]:
        tags = self._multi(
            {
                "date_format_ambiguous": 0.28,
                "regional_calendar_hint": 0.08,
                "indian_numbering": 0.85,
                "currency_symbol_variation": 0.28,
                "mixed_currency": 0.08,
                "vendor_alias_ambiguity": 0.22,
                "gstin_variant": 0.26,
                "hsn_sac_representation": 0.36,
                "pan_tan_masking": 0.22,
                "irn_ocr_confusion": 0.16,
                "tax_inclusive_ambiguity": 0.18,
                "cascading_discount": 0.18,
                "split_invoice_partial_billing": 0.14,
                "cross_system_id_mapping": 0.18,
                "abbreviated_identifier": 0.18,
                "description_based_linking": 0.14,
                "temporal_linking_constraints": 0.14,
                "round_off_variation": 0.20,
                "unit_measure_ambiguity": 0.16,
                # Additional semantic dimensions from Extended Taxonomy
                "transliteration_variant": 0.18,  # Sharma vs Sarma vs Sharmaa
                "advance_tds_deduction": 0.14,  # Advance adjustment & TDS deduction
                "amount_only_linking": 0.12,  # Link via vendor + amount, no PO ref
                "version_amendment_suffix": 0.12,  # PO-001-A, PO-001-B patterns
                "multi_hop_chain": 0.08,  # Invoice→CN→Replacement chain
                "backdated_document": 0.06,  # Date before PO date (anomaly)
                "draft_lifecycle": 0.06,  # Draft/Proforma lifecycle state
                "missing_mandatory_field": 0.10,  # Required field absent
                "missing_currency_symbol": 0.08,  # Amount without ₹ symbol
                "stale_db_record": 0.08,  # DB record outdated vs document
                # Additional semantic dimensions from Invoice VLM Taxonomy
                "date_field_proliferation": 0.14,  # Multiple dates (invoice, supply, due, receipt)
                "typographic_errors": 0.12,  # OCR-like typos in vendor name, address
                "conflicting_field_values": 0.08,  # Header total vs footer total mismatch
            }
        )
        if locale != "english_only":
            tags.extend(["mixed_script_field", "code_mixed_descriptions"])
        if locale in {"hindi_mixed", "marathi_mixed"}:
            tags.append("devanagari_script")
        if locale in {"kannada_mixed", "tamil_mixed", "telugu_mixed"}:
            tags.append("dravidian_script")
        if locale == "urdu_mixed":
            tags.append("rtl_urdu_script")
        if locale in {"gujarati_mixed", "punjabi_mixed"}:
            tags.append("regional_business_script")
        if doc_type in {"credit_note", "debit_note"}:
            tags.append("parent_document_link")
        return sorted(set(tags))

    def _sample_capture_tags(self, doc_type: str) -> List[str]:
        tags = self._multi(
            {
                "budget_smartphone": 0.22,
                "midrange_smartphone_hdr": 0.15,
                "flagship_oversharpen_bokeh": 0.10,
                "ultrawide_lens_distortion": 0.10,
                "non_perpendicular_angle": 0.30,
                "small_document_fraction": 0.08,  # reduced - makes doc too small
                "partial_document": 0.08,
                "motion_blur_handheld": 0.14,  # reduced - destroys text
                "finger_occlusion": 0.10,
                "missed_focus": 0.12,  # reduced - destroys text
                "shallow_dof_curled": 0.12,
                "fluorescent_banding": 0.12,
                "sodium_warehouse_cast": 0.10,
                "direct_sunlight_glare": 0.14,
                "glossy_specular": 0.10,
                "candlelight_low_light": 0.10,
                "mixed_light_gradient": 0.10,
                "phone_ring_reflection": 0.08,
                "venetian_shadow": 0.10,
                "crumpled": 0.16,
                "fold_lines": 0.22,
                "curled_document": 0.14,
                "torn_or_punched": 0.10,
                "stained": 0.14,
                "dust_smudge_soot": 0.14,
                "yellowed_old_paper": 0.16,
                "thermal_fade": 0.14,
                "carbon_copy": 0.06,
                "water_mould_damage": 0.06,
                "handwritten_correction": 0.18,
                "margin_annotation": 0.14,
                "signature_overflow": 0.16,
                "laminated_bubbles": 0.08,
                "plastic_sleeve": 0.06,
                "binder_clip_shadow": 0.10,
                "scanner_lines": 0.10,
                "bleed_through": 0.10,
                "moire_pattern": 0.05,
                "open_lid_scan": 0.05,
                "photocopy_generation_loss": 0.06,  # reduced - destroys text
                "fax_transmission": 0.04,  # reduced - destroys text
                "screenshot_artifact": 0.08,
                "whatsapp_compression_cascade": 0.14,
                "overexposed": 0.08,
                "underexposed": 0.10,
                "channel_clipping": 0.06,
                "awb_failure": 0.10,
                # Physical Capture Taxonomy additions
                "hdr_ghosting": 0.04,
                "portrait_mode_bokeh": 0.04,
                "scanner_lid_open": 0.03,
                "typewriter_ribbon": 0.02,
                "poly_bag_storage": 0.04,
                "condensation": 0.03,
                "humid_storage": 0.03,
                "paper_clip": 0.06,
                "fluorescent_flicker": 0.05,
                "tube_light_banding": 0.04,
                "newtons_rings": 0.03,
                "lamination_interference": 0.03,
                "moire_halftone": 0.04,
                "halftone_scan": 0.03,
                # Additional capture dimensions from Extended Taxonomy
                "overhead_camera": 0.06,  # Office kiosk overhead camera
                "sheet_fed_scanner": 0.05,  # Sheet-fed scanner artifacts
                "halftone_dithering": 0.03,  # Fax/print halftone pattern
                "wind_flutter_blur": 0.03,  # Outdoor wind-caused blur
                "floor_surface_capture": 0.04,  # Document on floor/ground
                "vehicle_bonnet_capture": 0.03,  # Logistics field capture
                "inkjet_wet_smear": 0.04,  # Wet inkjet print handling
                "re_flattened_crumple": 0.05,  # Retrieved discarded document
                # Additional capture dimensions from Physical Capture Taxonomy
                "sensor_budget_tier": 0.18,  # Sensor quality: budget phone (grainy, slow AF)
                "sensor_midrange_tier": 0.12,  # Sensor quality: midrange (decent, some HDR)
                "sensor_flagship_tier": 0.08,  # Sensor quality: flagship (oversharpen, bokeh)
                "inkjet_head_failure": 0.06,  # Missing print head lines (banding)
                "lamination_surface_glare": 0.08,  # Specular glare on laminated surface
                "condensation_fogging": 0.04,  # Humidity/condensation fog on lens or surface
                "rural_environment_dust": 0.06,  # Rural/agricultural dust and grain
                "warehouse_dim_lighting": 0.06,  # Warehouse sodium/dim lighting cast
            }
        )
        if doc_type in {"receipt_pos", "payment_ack_receipt"}:
            tags.extend(["thermal_fade", "curled_document"])
        return sorted(set(tags))

    def _sample_background_tags(self, industry: str) -> List[str]:
        tags = self._multi(
            {
                "patterned_surface": 0.18,
                "plain_dark_surface": 0.12,
                "plain_light_surface": 0.14,
                "transparent_surface": 0.06,
                "fabric_surface": 0.08,
                "cluttered_environment": 0.20,
                "other_documents_in_frame": 0.16,
                "side_by_side_documents": 0.08,
                "overlapping_documents": 0.08,
                "envelope_or_folder": 0.05,
                "rural_business_environment": 0.08,
                "small_shop_environment": 0.12,
                "corporate_office_environment": 0.08,
                "outdoor_field_environment": 0.08,
                "warehouse_environment": 0.08,
                "monsoon_effect": 0.05,
                "extreme_heat_effect": 0.02,
            }
        )
        if industry in {"agriculture", "hospitality"}:
            tags.append("rural_business_environment")
        if industry in {"logistics", "construction"}:
            tags.append("outdoor_field_environment")
        if industry == "manufacturing":
            tags.append("warehouse_environment")
        if industry in {"retail", "education", "government"}:
            tags.append("small_shop_environment")
        if industry in {"it_services", "healthcare", "government"}:
            tags.append("corporate_office_environment")
        return sorted(set(tags))

    def _sample_print_tags(self, doc_type: str) -> List[str]:
        tags = self._multi(
            {
                "low_ink_banding": 0.10,
                "inkjet_smear": 0.08,
                "toner_density_variation": 0.08,
                "dot_matrix_print": 0.06,
                "typewriter_print": 0.03,
            }
        )
        if doc_type in {"delivery_challan", "e_way_bill", "petty_cash_voucher"}:
            tags.append("dot_matrix_print")
        return sorted(set(tags))

    def _sample_tool_tags(self) -> List[str]:
        return sorted(
            set(
                self._multi(
                    {
                        "crop_multi_document": 0.22,
                        "crop_table_region": 0.28,
                        "rotate_90_180_270": 0.10,
                        "deskew_angle_estimation": 0.45,
                        "db_query_ambiguous_fields": 0.26,
                        "db_query_chain": 0.28,
                        "db_query_null_result": 0.14,
                        "validation_arithmetic_complex": 0.32,
                        "validation_three_way_match": 0.28,
                        "validation_policy_rule": 0.24,
                        "document_retrieval_required": 0.20,
                        "ocr_confidence_low": 0.18,
                    }
                )
            )
        )

    def _industry_tags(self, industry: str) -> List[str]:
        mapping = {
            "construction": ["running_account_bill", "work_order_labour_contract"],
            "healthcare": ["hospital_bill", "pharma_batch_invoice"],
            "agriculture": ["mandi_apmc_bill", "agri_input_invoice"],
            "government": [
                "gem_government_po",
                "pwd_works_contract",
                "subsidy_voucher",
            ],
            "education": ["fee_receipt_tuition_invoice"],
            "logistics": ["freight_terms_tracking"],
            "hospitality": ["room_night_service_charge"],
            "manufacturing": ["bill_of_materials_batch_numbers"],
            "retail": ["sku_barcode_coupon"],
            "it_services": ["license_subscription_milestones"],
        }
        candidates = mapping.get(industry, [])
        return [tag for tag in candidates if self.rng.random() < 0.45]

    def _apply_compound(
        self,
        profile: DiversityProfile,
        doc_type: str,
        locale: str,
        industry: str,
    ) -> None:
        boost = float(self.cfg.get("compound_scenario_boost", 1.0))
        scenarios = {
            "budget_phone_low_light_patterned_background": 0.04 * boost,
            "direct_sunlight_angle_finger_occlusion": 0.035 * boost,
            "old_thermal_receipt_fade_curl_crease": 0.035 * boost if "receipt" in doc_type else 0.0,
            "photocopy_fax_bleedthrough": 0.015 * boost,  # reduced - destructive
            "whatsapp_screenshot_budget_phone": 0.05 * boost,
            "thermal_fade_narrow_layout": 0.035 * boost if "receipt" in doc_type else 0.0,
            "low_light_handwritten_correction": 0.035 * boost,
            "multi_script_complex_table": 0.04 * boost if locale != "english_only" else 0.0,
            "perspective_stamp_occlusion": 0.035 * boost,
            "irn_gstin_db_stale": 0.03 * boost,
            "backdated_draft_missing_field": 0.03 * boost,
            "multi_currency_indian_number_missing_symbol": 0.025 * boost,
            "multi_doc_rotated_overlapping": 0.03 * boost,
            "mandi_vernacular_regional_date": 0.025 * boost if industry == "agriculture" else 0.0,
            "crumpled_stained_warehouse_environment": 0.03 * boost if industry in {"logistics", "manufacturing"} else 0.0,
            "yellowed_old_document_scan_artifacts": 0.025 * boost,
            "motion_blur_budget_phone_cluttered": 0.03 * boost,  # reduced - destructive
            "laminated_glare_perspective": 0.025 * boost,
            # Additional CRITICAL compound scenarios from Extended Taxonomy PART 10
            "credit_note_amended_po_null_db": 0.02 * boost if doc_type in {"credit_note", "debit_note"} else 0.0,
            "blanket_po_split_delivery_amount_only": 0.02 * boost if doc_type in {"purchase_order", "blanket_po", "grn"} else 0.0,
            "subsidy_tds_advance_roundoff": 0.015 * boost if industry == "government" else 0.0,
            "outdoor_field_glare_wind_blur": 0.025 * boost if industry in {"logistics", "agriculture", "construction"} else 0.0,
            "multi_page_carry_forward_table": 0.03 * boost,
            "inkjet_wet_handling_amount_field": 0.02 * boost,
        }
        scenario = self._choice(scenarios, default=None)
        if not scenario:
            return
        profile.compound_scenario = scenario
        profile.difficulty = "critical"
        tags_by_scenario = {
            "budget_phone_low_light_patterned_background": (
                ["budget_smartphone", "candlelight_low_light"],
                ["patterned_surface"],
                [],
            ),
            "direct_sunlight_angle_finger_occlusion": (
                [
                    "direct_sunlight_glare",
                    "non_perpendicular_angle",
                    "finger_occlusion",
                ],
                [],
                [],
            ),
            "old_thermal_receipt_fade_curl_crease": (
                ["thermal_fade", "curled_document", "fold_lines", "yellowed_old_paper"],
                [],
                ["narrow_thermal_layout"],
            ),
            "photocopy_fax_bleedthrough": (
                ["photocopy_generation_loss", "fax_transmission", "bleed_through"],
                [],
                [],
            ),
            "whatsapp_screenshot_budget_phone": (
                [
                    "whatsapp_compression_cascade",
                    "screenshot_artifact",
                    "budget_smartphone",
                ],
                [],
                [],
            ),
            "thermal_fade_narrow_layout": (
                ["thermal_fade"],
                [],
                ["narrow_thermal_layout"],
            ),
            "low_light_handwritten_correction": (
                ["candlelight_low_light", "handwritten_correction"],
                [],
                [],
            ),
            "multi_script_complex_table": (
                [],
                [],
                ["missing_unlabelled_columns", "two_column_body"],
            ),
            "perspective_stamp_occlusion": (
                ["non_perpendicular_angle"],
                [],
                ["signature_stamp_blocks"],
            ),
            "irn_gstin_db_stale": ([], [], []),
            "backdated_draft_missing_field": ([], [], []),
            "multi_currency_indian_number_missing_symbol": ([], [], []),
            "multi_doc_rotated_overlapping": (
                [],
                ["overlapping_documents", "other_documents_in_frame"],
                [],
            ),
            "mandi_vernacular_regional_date": ([], ["rural_business_environment"], []),
            "crumpled_stained_warehouse_environment": (
                ["crumpled", "stained", "dust_smudge_soot"],
                ["warehouse_environment"],
                [],
            ),
            "yellowed_old_document_scan_artifacts": (
                ["yellowed_old_paper", "scanner_lines", "bleed_through"],
                [],
                [],
            ),
            "motion_blur_budget_phone_cluttered": (
                ["motion_blur_handheld", "budget_smartphone"],
                ["cluttered_environment"],
                [],
            ),
            "laminated_glare_perspective": (
                ["laminated_bubbles", "glossy_specular", "non_perpendicular_angle"],
                [],
                [],
            ),
            # New compound scenarios from Extended Taxonomy PART 10
            "credit_note_amended_po_null_db": (
                [],
                [],
                [],
            ),
            "blanket_po_split_delivery_amount_only": (
                [],
                [],
                [],
            ),
            "subsidy_tds_advance_roundoff": (
                [],
                [],
                [],
            ),
            "outdoor_field_glare_wind_blur": (
                ["direct_sunlight_glare", "wind_flutter_blur", "floor_surface_capture"],
                ["outdoor_field_environment"],
                [],
            ),
            "multi_page_carry_forward_table": (
                [],
                [],
                ["continued_table", "page_number_field_confusion"],
            ),
            "inkjet_wet_handling_amount_field": (
                ["inkjet_wet_smear"],
                [],
                [],
            ),
        }
        capture, background, layout = tags_by_scenario.get(scenario, ([], [], []))
        profile.capture_tags = sorted(set(profile.capture_tags + capture))
        profile.background_tags = sorted(set(profile.background_tags + background))
        profile.layout_tags = sorted(set(profile.layout_tags + layout))
        if scenario == "multi_doc_rotated_overlapping":
            profile.tool_tags = sorted(set(profile.tool_tags + ["crop_multi_document", "rotate_90_180_270"]))
        if scenario == "irn_gstin_db_stale":
            profile.semantic_tags = sorted(set(profile.semantic_tags + ["irn_ocr_confusion", "gstin_variant", "stale_db_record"]))
        if scenario == "backdated_draft_missing_field":
            profile.semantic_tags = sorted(
                set(
                    profile.semantic_tags
                    + [
                        "backdated_document",
                        "draft_lifecycle",
                        "missing_mandatory_field",
                    ]
                )
            )
        if scenario == "multi_currency_indian_number_missing_symbol":
            profile.semantic_tags = sorted(set(profile.semantic_tags + ["mixed_currency", "indian_numbering", "missing_currency_symbol"]))
        if scenario == "mandi_vernacular_regional_date":
            profile.semantic_tags = sorted(set(profile.semantic_tags + ["regional_calendar_hint", "code_mixed_descriptions"]))
        # New CRITICAL compound scenario semantic tag injections
        if scenario == "credit_note_amended_po_null_db":
            profile.semantic_tags = sorted(
                set(
                    profile.semantic_tags
                    + [
                        "parent_document_link",
                        "version_amendment_suffix",
                        "multi_hop_chain",
                    ]
                )
            )
            profile.tool_tags = sorted(set(profile.tool_tags + ["db_query_null_result", "db_query_chain"]))
        if scenario == "blanket_po_split_delivery_amount_only":
            profile.semantic_tags = sorted(
                set(
                    profile.semantic_tags
                    + [
                        "split_invoice_partial_billing",
                        "amount_only_linking",
                        "temporal_linking_constraints",
                    ]
                )
            )
            profile.tool_tags = sorted(set(profile.tool_tags + ["validation_three_way_match"]))
        if scenario == "subsidy_tds_advance_roundoff":
            profile.semantic_tags = sorted(
                set(
                    profile.semantic_tags
                    + [
                        "advance_tds_deduction",
                        "round_off_variation",
                        "cascading_discount",
                    ]
                )
            )
            profile.tool_tags = sorted(set(profile.tool_tags + ["validation_arithmetic_complex"]))
        if scenario == "multi_page_carry_forward_table":
            profile.tool_tags = sorted(set(profile.tool_tags + ["crop_table_region"]))

    def _multi(self, weights: Dict[str, float]) -> List[str]:
        multiplier = float(self.cfg.get("probability_multiplier", 1.0))
        return [key for key, prob in weights.items() if self.rng.random() < min(1.0, prob * multiplier)]

    def _choice(self, weights: Dict[Optional[str], float], default: Optional[str] = "normal") -> Optional[str]:
        items = [(k, float(v)) for k, v in weights.items() if float(v) > 0]
        total = sum(v for _, v in items)
        r = self.rng.random()
        if default is None and r > total:
            return None
        r *= total if default is not None else 1.0
        upto = 0.0
        for key, weight in items:
            upto += weight
            if r <= upto:
                return key
        return items[-1][0] if items else default
