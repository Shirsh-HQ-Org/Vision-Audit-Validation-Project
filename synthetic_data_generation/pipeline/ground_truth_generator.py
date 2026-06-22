"""
ground_truth_generator.py
-------------------------
Builds training annotations for each generated sample.

The output is model-training oriented: structured labels, related database
records, validation labels, crop/deskew targets, and oriented document boxes.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from pipeline.background_compositor import CompositionMetadata
from pipeline.content_generator import ContentPackage
from pipeline.validation_engine import ValidationResult


@dataclass
class GroundTruthContext:
    image_path: str
    clean_size: tuple[int, int]
    augmented_size: tuple[int, int]
    perspective_homography: Sequence[Sequence[float]]
    composition: CompositionMetadata
    validation: ValidationResult


class GroundTruthGenerator:
    """Produces JSON-serializable annotations."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg.get("ground_truth", {})

    def generate(self, pkg: ContentPackage, ctx: GroundTruthContext) -> dict[str, Any]:
        H = np.array(ctx.perspective_homography, dtype=np.float64)
        if H.shape != (3, 3):
            H = np.eye(3, dtype=np.float64)

        annotation = {
            "sample_id": pkg.sample_id,
            "image_path": ctx.image_path,
            "document_type": pkg.doc_type,
            "industry": pkg.industry,
            "locale": pkg.locale,
            "template_variant": pkg.template_variant,
            "diversity_profile": self._json_safe(pkg.diversity_profile),
            "fields": self._json_safe(pkg.doc_fields),
            "line_items": self._json_safe(pkg.line_items),
            "linked_entities": {
                "vendor_id": pkg.vendor_id,
                "po_id": pkg.po_id,
                "grn_id": pkg.grn_id,
                "link_confidence": self._link_confidence(pkg),
            },
            "database_records": {
                "vendor": self._json_safe(pkg.vendor_record),
                "purchase_order": self._json_safe(pkg.po_record),
                "goods_receipt_note": self._json_safe(pkg.grn_record),
            },
            "related_documents": self._related_documents(pkg),
            "validation": ctx.validation.to_dict(),
            "confidence_grades": self._confidence_grades(pkg, ctx),
            "image_metadata": {
                "clean_size": list(ctx.clean_size),
                "augmented_size": list(ctx.augmented_size),
                "scene_size": [
                    ctx.composition.scene_width,
                    ctx.composition.scene_height,
                ],
                "background": {
                    "type": ctx.composition.background_type,
                    "path": ctx.composition.background_path,
                },
                "composition": ctx.composition.to_dict(),
            },
            "tool_ground_truth": self._tool_ground_truth(pkg, ctx),
            "error_flags": list(pkg.error_flags),
        }
        if self.cfg.get("include_obb", True):
            annotation["document_obb"] = ctx.composition.document_obb
        if self.cfg.get("include_field_boxes", True):
            annotation["region_boxes"] = self._region_boxes(ctx, H)
        return annotation

    def write_json(self, annotation: dict[str, Any], path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(annotation, ensure_ascii=False, indent=2), encoding="utf-8")

    def _region_boxes(self, ctx: GroundTruthContext, H: np.ndarray) -> dict[str, Any]:
        w, h = ctx.clean_size
        regions = {
            "full_document": [(0, 0), (w, 0), (w, h), (0, h)],
            "header": [(60, 60), (w - 60, 60), (w - 60, 165), (60, 165)],
            "title_and_identifiers": [
                (60, 165),
                (w - 60, 165),
                (w - 60, 240),
                (60, 240),
            ],
            "party_blocks": [(60, 240), (w - 60, 240), (w - 60, 425), (60, 425)],
            "line_items": [
                (60, 425),
                (w - 60, 425),
                (w - 60, min(h - 360, 1180)),
                (60, min(h - 360, 1180)),
            ],
            "totals": [
                (w - 420, 980),
                (w - 60, 980),
                (w - 60, h - 220),
                (w - 420, h - 220),
            ],
            "footer": [
                (60, h - 180),
                (w - 60, h - 180),
                (w - 60, h - 60),
                (60, h - 60),
            ],
        }
        return {name: self._map_quad(points, H, ctx.composition) for name, points in regions.items()}

    def _tool_ground_truth(self, pkg: ContentPackage, ctx: GroundTruthContext) -> dict[str, Any]:
        obb = ctx.composition.document_obb
        angle = 0.0
        if len(obb) >= 2:
            dx = obb[1][0] - obb[0][0]
            dy = obb[1][1] - obb[0][1]
            angle = float(np.degrees(np.arctan2(dy, dx)))

        db_queries = []
        if pkg.doc_fields.get("vendor_gstin"):
            db_queries.append(
                {
                    "tool": "db_query",
                    "table": "vendors",
                    "key": "gstin",
                    "value": pkg.doc_fields["vendor_gstin"],
                }
            )
        if pkg.doc_fields.get("po_reference"):
            db_queries.append(
                {
                    "tool": "db_query",
                    "table": "purchase_orders",
                    "key": "po_number",
                    "value": pkg.doc_fields["po_reference"],
                }
            )
        if pkg.po_id:
            db_queries.append(
                {
                    "tool": "document_retrieval",
                    "document_type": "purchase_order",
                    "id": pkg.po_id,
                }
            )
        if pkg.grn_id:
            db_queries.append(
                {
                    "tool": "document_retrieval",
                    "document_type": "goods_receipt_note",
                    "id": pkg.grn_id,
                }
            )
        tags = set(pkg.diversity_profile.get("all_tags", []))
        if "db_query_null_result" in tags:
            db_queries.append(
                {
                    "tool": "db_query",
                    "table": "vendors",
                    "key": "gstin",
                    "value": "00UNKNOWN0000X0ZZ",
                    "expected_result": "null",
                }
            )
        if "db_query_chain" in tags:
            db_queries.append(
                {
                    "tool": "db_query",
                    "table": "item_master",
                    "key": "hsn_code",
                    "value": "from_extracted_line_items",
                }
            )
        if "db_query_ambiguous_fields" in tags:
            db_queries.append(
                {
                    "tool": "db_query",
                    "table": "vendors",
                    "key": "name_fuzzy",
                    "value": pkg.doc_fields.get("vendor_name", ""),
                    "expected_behavior": "retry_with_gstin_or_alias",
                }
            )

        return {
            "crop": {"target_obb": obb},
            "table_crop": {"target_region": "region_boxes.line_items"} if "crop_table_region" in tags else None,
            "rotate_deskew": {"estimated_top_edge_angle_deg": round(angle, 3)},
            "expected_tool_sequence": self._expected_tool_sequence(tags),
            "db_queries": db_queries,
            "deterministic_validation": {
                "expected_status": ctx.validation.status,
                "expected_reasons": ctx.validation.reasons,
            },
        }

    def _expected_tool_sequence(self, tags: set) -> list[str]:
        sequence: list[str] = []
        if "crop_multi_document" in tags or "other_documents_in_frame" in tags or "overlapping_documents" in tags:
            sequence.append("crop")
        if "rotate_90_180_270" in tags or "deskew_angle_estimation" in tags or "non_perpendicular_angle" in tags:
            sequence.append("rotate_deskew")
        if "crop_table_region" in tags:
            sequence.append("crop")
        if any(
            t.startswith("db_query")
            or t
            in {
                "validation_three_way_match",
                "description_based_linking",
                "document_retrieval_required",
            }
            for t in tags
        ):
            sequence.append("db_query")
        if "validation_three_way_match" in tags or "annexure_attachment" in tags or "document_retrieval_required" in tags:
            sequence.append("document_retrieval")
        if "ocr_confidence_low" in tags or "missed_focus" in tags or "motion_blur_handheld" in tags:
            sequence.append("ocr_retry_enhance")
        sequence.append("deterministic_validation")
        return sequence

    def _confidence_grades(self, pkg: ContentPackage, ctx: GroundTruthContext) -> dict[str, str]:
        grades = {key: "CERTAIN" for key in pkg.doc_fields.keys()}
        grades.update(pkg.confidence_grades)
        if ctx.composition.is_partial_document:
            grades["document_boundary"] = "AMBIGUOUS"
        if any("MISSING_FIELD" in r for r in ctx.validation.reasons):
            for key, val in pkg.doc_fields.items():
                if val == "":
                    grades[key] = "ABSENT"
        return grades

    def _related_documents(self, pkg: ContentPackage) -> list[dict[str, Any]]:
        related = []
        if pkg.po_record:
            related.append(
                {
                    "type": "purchase_order",
                    "id": pkg.po_id,
                    "record": self._json_safe(pkg.po_record),
                }
            )
        if pkg.grn_record:
            related.append(
                {
                    "type": "goods_receipt_note",
                    "id": pkg.grn_id,
                    "record": self._json_safe(pkg.grn_record),
                }
            )
        return related

    def _link_confidence(self, pkg: ContentPackage) -> str:
        if pkg.po_id and pkg.doc_fields.get("po_reference"):
            return "CERTAIN"
        if pkg.po_id or pkg.vendor_id:
            return "PROBABLE"
        return "NO_LINK"

    def _map_quad(
        self,
        points: Sequence[tuple[float, float]],
        H: np.ndarray,
        composition: CompositionMetadata,
    ) -> list[list[float]]:
        mapped = []
        scale = composition.document_scale
        ox, oy = composition.paste_position
        for x, y in points:
            vec = H @ np.array([x, y, 1.0], dtype=np.float64)
            if abs(vec[2]) < 1e-9:
                px, py = x, y
            else:
                px, py = vec[0] / vec[2], vec[1] / vec[2]
            mapped.append([round(ox + px * scale, 2), round(oy + py * scale, 2)])
        return mapped

    def _json_safe(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {str(k): self._json_safe(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._json_safe(v) for v in value]
        if isinstance(value, tuple):
            return [self._json_safe(v) for v in value]
        if isinstance(value, np.ndarray):
            return value.tolist()
        return value
