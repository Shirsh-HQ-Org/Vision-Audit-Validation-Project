"""
State management for the Dataset Review App.
Enhanced with better filtering, search, and statistics.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import reflex as rx


class ReviewStatus(rx.Base):
    """Review status for a single sample."""

    sample_id: str = ""
    checked: bool = False
    flagged: bool = False
    rating: int = 0
    notes: str = ""
    reviewed_at: str = ""
    reviewer: str = ""
    issues: List[str] = []


class SampleInfo(rx.Base):
    """Information about a single sample."""

    sample_id: str = ""
    image_path: str = ""
    annotation_path: str = ""
    trace_path: str = ""
    has_annotation: bool = False
    has_trace: bool = False
    doc_type: str = ""
    industry: str = ""
    validation_status: str = ""


class AppState(rx.State):
    """Main application state."""

    # Dataset configuration
    dataset_path: str = ""
    dataset_loaded: bool = False

    # Sample list
    samples: List[SampleInfo] = []
    total_samples: int = 0

    # Current sample
    current_index: int = 0
    current_sample: SampleInfo = SampleInfo()

    # Current sample data
    annotation_data: Dict[str, Any] = {}
    trace_data: Dict[str, Any] = {}

    # Review data
    review_statuses: Dict[str, ReviewStatus] = {}
    review_file_path: str = ""

    # UI state
    show_bounding_boxes: bool = True
    selected_tab: str = "annotation"
    zoom_level: float = 1.0
    sidebar_collapsed: bool = False
    dark_mode: bool = False
    show_shortcuts: bool = False
    show_stats: bool = False

    # Filter state
    filter_checked: str = "all"
    filter_flagged: str = "all"
    filter_rating: int = 0
    filter_doc_type: str = "all"
    filter_validation: str = "all"
    search_query: str = ""

    # Stats
    checked_count: int = 0
    flagged_count: int = 0

    # Error handling
    error_message: str = ""
    success_message: str = ""

    # History for undo
    action_history: List[Dict[str, Any]] = []

    # ═══════════════════════════════════════════════════════════════════
    # Computed Variables
    # ═══════════════════════════════════════════════════════════════════

    @rx.var
    def current_image_url(self) -> str:
        """Get the URL for the current image."""
        if not self.current_sample.image_path:
            return ""
        import urllib.parse

        encoded_path = urllib.parse.quote(self.current_sample.image_path, safe="")
        return f"/api/serve_image?path={encoded_path}"

    @rx.var
    def has_current_image(self) -> bool:
        return bool(self.current_sample.image_path)

    @rx.var
    def current_sample_id(self) -> str:
        return self.current_sample.sample_id if self.current_sample else ""

    @rx.var
    def is_current_checked(self) -> bool:
        if self.current_sample and self.current_sample.sample_id in self.review_statuses:
            return self.review_statuses[self.current_sample.sample_id].checked
        return False

    @rx.var
    def is_current_flagged(self) -> bool:
        if self.current_sample and self.current_sample.sample_id in self.review_statuses:
            return self.review_statuses[self.current_sample.sample_id].flagged
        return False

    @rx.var
    def current_rating(self) -> int:
        if self.current_sample and self.current_sample.sample_id in self.review_statuses:
            return self.review_statuses[self.current_sample.sample_id].rating
        return 0

    @rx.var
    def current_notes(self) -> str:
        if self.current_sample and self.current_sample.sample_id in self.review_statuses:
            return self.review_statuses[self.current_sample.sample_id].notes
        return ""

    @rx.var
    def current_issues(self) -> List[str]:
        if self.current_sample and self.current_sample.sample_id in self.review_statuses:
            return self.review_statuses[self.current_sample.sample_id].issues
        return []

    @rx.var
    def has_issues(self) -> bool:
        return len(self.current_issues) > 0

    @rx.var
    def zoom_percent(self) -> int:
        return int(self.zoom_level * 100)

    @rx.var
    def progress_percent(self) -> float:
        if self.total_samples == 0:
            return 0.0
        return (self.checked_count / self.total_samples) * 100

    @rx.var
    def progress_text(self) -> str:
        return f"{self.checked_count}/{self.total_samples} ({self.progress_percent:.1f}%)"

    @rx.var
    def sample_list_dicts(self) -> List[Dict[str, Any]]:
        """Get filtered samples as dicts for UI rendering."""
        result = []
        search_lower = self.search_query.lower() if self.search_query else ""

        for i, sample in enumerate(self.samples):
            review = self.review_statuses.get(sample.sample_id, ReviewStatus())

            # Search filter
            if search_lower and search_lower not in sample.sample_id.lower():
                continue

            # Checked filter
            if self.filter_checked == "checked" and not review.checked:
                continue
            if self.filter_checked == "unchecked" and review.checked:
                continue

            # Flagged filter
            if self.filter_flagged == "flagged" and not review.flagged:
                continue
            if self.filter_flagged == "unflagged" and review.flagged:
                continue

            # Rating filter
            if self.filter_rating > 0 and review.rating != self.filter_rating:
                continue

            # Doc type filter
            if self.filter_doc_type != "all" and sample.doc_type != self.filter_doc_type:
                continue

            # Validation filter
            if self.filter_validation != "all" and sample.validation_status != self.filter_validation:
                continue

            result.append(
                {
                    "sample_id": sample.sample_id,
                    "has_annotation": sample.has_annotation,
                    "has_trace": sample.has_trace,
                    "is_checked": review.checked,
                    "is_flagged": review.flagged,
                    "rating": review.rating,
                    "index": i,
                }
            )
        return result

    @rx.var
    def filtered_count(self) -> int:
        return len(self.sample_list_dicts)

    @rx.var
    def has_annotation(self) -> bool:
        return bool(self.annotation_data)

    @rx.var
    def has_trace(self) -> bool:
        return bool(self.trace_data)

    @rx.var
    def ann_doc_type(self) -> str:
        return self.annotation_data.get("doc_type", "N/A")

    @rx.var
    def ann_industry(self) -> str:
        return self.annotation_data.get("industry", "N/A")

    @rx.var
    def ann_locale(self) -> str:
        return self.annotation_data.get("locale", "N/A")

    @rx.var
    def ann_validation(self) -> str:
        validation = self.annotation_data.get("validation", {})
        if isinstance(validation, dict):
            return validation.get("status", "N/A")
        return "N/A"

    @rx.var
    def ann_fields_count(self) -> int:
        return len(self.annotation_data.get("fields", {}))

    @rx.var
    def ann_line_items_count(self) -> int:
        return len(self.annotation_data.get("line_items", []))

    @rx.var
    def annotation_json(self) -> str:
        if not self.annotation_data:
            return "{}"
        return json.dumps(self.annotation_data, indent=2)

    @rx.var
    def annotation_fields(self) -> List[Dict[str, str]]:
        """Get annotation fields as list of dicts."""
        fields = self.annotation_data.get("fields", {})
        return [{"key": k, "value": str(v)[:100]} for k, v in list(fields.items())[:20]]

    @rx.var
    def trace_total_events(self) -> str:
        summary = self.trace_data.get("summary", {})
        return str(summary.get("total_events", 0))

    @rx.var
    def trace_augmentations(self) -> str:
        summary = self.trace_data.get("summary", {})
        return str(summary.get("augmentations_applied", 0))

    @rx.var
    def trace_opencv(self) -> str:
        summary = self.trace_data.get("summary", {})
        return str(summary.get("opencv_effects_applied", 0))

    @rx.var
    def trace_duration(self) -> str:
        duration = self.trace_data.get("total_duration_ms", 0)
        if duration:
            return f"{duration:.1f}"
        return "N/A"

    @rx.var
    def trace_stages(self) -> List[str]:
        summary = self.trace_data.get("summary", {})
        return summary.get("stages_completed", [])

    @rx.var
    def trace_events(self) -> List[Dict[str, Any]]:
        """Get trace events for display."""
        events = self.trace_data.get("events", [])
        return [
            {
                "stage": e.get("stage", ""),
                "function": e.get("function", ""),
                "module": e.get("module", ""),
                "result": e.get("result", ""),
                "duration": f"{e.get('duration_ms', 0):.1f}ms" if e.get("duration_ms") else "",
            }
            for e in events[:50]  # Limit to 50 events
        ]

    @rx.var
    def trace_json(self) -> str:
        if not self.trace_data:
            return "{}"
        return json.dumps(self.trace_data, indent=2)

    @rx.var
    def diversity_tags(self) -> List[str]:
        return self.trace_data.get("diversity_tags", [])

    @rx.var
    def compound_scenario(self) -> str:
        return self.trace_data.get("compound_scenario", "") or ""

    @rx.var
    def has_compound_scenario(self) -> bool:
        return bool(self.trace_data.get("compound_scenario"))

    @rx.var
    def unique_doc_types(self) -> List[str]:
        """Get unique document types from samples."""
        types = set()
        for s in self.samples:
            if s.doc_type:
                types.add(s.doc_type)
        return ["all"] + sorted(types)

    @rx.var
    def stats_by_doc_type(self) -> List[Dict[str, Any]]:
        """Get statistics grouped by document type."""
        stats = {}
        for sample in self.samples:
            dt = sample.doc_type or "unknown"
            if dt not in stats:
                stats[dt] = {"doc_type": dt, "total": 0, "checked": 0, "flagged": 0}
            stats[dt]["total"] += 1
            review = self.review_statuses.get(sample.sample_id)
            if review:
                if review.checked:
                    stats[dt]["checked"] += 1
                if review.flagged:
                    stats[dt]["flagged"] += 1
        return list(stats.values())

    @rx.var
    def stats_by_rating(self) -> List[Dict[str, Any]]:
        """Get statistics grouped by rating."""
        counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for review in self.review_statuses.values():
            counts[review.rating] = counts.get(review.rating, 0) + 1
        return [{"rating": r, "count": c} for r, c in sorted(counts.items())]

    @rx.var
    def issues_summary(self) -> List[Dict[str, Any]]:
        """Get summary of all issues."""
        summary = {}
        for review in self.review_statuses.values():
            for issue in review.issues:
                summary[issue] = summary.get(issue, 0) + 1
        return [{"issue": k, "count": v} for k, v in sorted(summary.items(), key=lambda x: -x[1])]

    # ═══════════════════════════════════════════════════════════════════
    # Event Handlers
    # ═══════════════════════════════════════════════════════════════════

    def set_dataset_path(self, path: str):
        """Set the dataset path."""
        self.dataset_path = path

    def load_dataset_from_input(self):
        """Load dataset from the current dataset_path."""
        self.load_dataset(self.dataset_path)

    def load_dataset(self, path: str):
        """Load dataset from the specified path."""
        self.error_message = ""
        self.success_message = ""

        dataset_dir = Path(path)
        if not dataset_dir.exists():
            self.error_message = f"Dataset path does not exist: {path}"
            return

        images_dir = dataset_dir / "images"
        annotations_dir = dataset_dir / "annotations"
        traces_dir = dataset_dir / "traces"

        if not images_dir.exists():
            self.error_message = f"Images directory not found: {images_dir}"
            return

        # Discover samples
        samples = []
        image_files = sorted(images_dir.glob("*.jpg")) + sorted(images_dir.glob("*.png"))

        for img_path in image_files:
            sample_id = img_path.stem
            ann_path = annotations_dir / f"{sample_id}.json"
            trace_path = traces_dir / f"{sample_id}_trace.json"

            # Pre-load basic info from annotation if available
            doc_type = ""
            industry = ""
            validation_status = ""
            if ann_path.exists():
                try:
                    with open(ann_path, "r") as f:
                        ann = json.load(f)
                    doc_type = ann.get("doc_type", "")
                    industry = ann.get("industry", "")
                    val = ann.get("validation", {})
                    validation_status = val.get("status", "") if isinstance(val, dict) else ""
                except Exception:
                    pass

            samples.append(
                SampleInfo(
                    sample_id=sample_id,
                    image_path=str(img_path),
                    annotation_path=str(ann_path) if ann_path.exists() else "",
                    trace_path=str(trace_path) if trace_path.exists() else "",
                    has_annotation=ann_path.exists(),
                    has_trace=trace_path.exists(),
                    doc_type=doc_type,
                    industry=industry,
                    validation_status=validation_status,
                )
            )

        if not samples:
            self.error_message = "No images found in the dataset"
            return

        self.dataset_path = path
        self.samples = samples
        self.total_samples = len(samples)
        self.dataset_loaded = True

        # Load or create review file
        self.review_file_path = str(dataset_dir / "review_status.json")
        self._load_review_statuses()

        # Load first sample
        if samples:
            self.current_index = 0
            self.current_sample = samples[0]
            self._load_current_sample_data()

        self._update_stats()
        self.success_message = f"Loaded {len(samples)} samples from {path}"

    def _load_review_statuses(self):
        """Load review statuses from file."""
        if os.path.exists(self.review_file_path):
            try:
                with open(self.review_file_path, "r") as f:
                    data = json.load(f)
                self.review_statuses = {k: ReviewStatus(**v) for k, v in data.items()}
            except Exception as e:
                self.error_message = f"Error loading review file: {e}"
                self.review_statuses = {}
        else:
            self.review_statuses = {}

    def _save_review_statuses(self):
        """Save review statuses to file."""
        if not self.review_file_path:
            return
        try:
            data = {k: v.dict() for k, v in self.review_statuses.items()}
            with open(self.review_file_path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            self.error_message = f"Error saving review file: {e}"

    def _load_current_sample_data(self):
        """Load annotation and trace data for current sample."""
        self.annotation_data = {}
        self.trace_data = {}

        if self.current_sample.annotation_path and os.path.exists(self.current_sample.annotation_path):
            try:
                with open(self.current_sample.annotation_path, "r") as f:
                    self.annotation_data = json.load(f)
            except Exception as e:
                self.error_message = f"Error loading annotation: {e}"

        if self.current_sample.trace_path and os.path.exists(self.current_sample.trace_path):
            try:
                with open(self.current_sample.trace_path, "r") as f:
                    self.trace_data = json.load(f)
            except Exception as e:
                self.error_message = f"Error loading trace: {e}"

    def _update_stats(self):
        """Update review statistics."""
        self.checked_count = sum(1 for r in self.review_statuses.values() if r.checked)
        self.flagged_count = sum(1 for r in self.review_statuses.values() if r.flagged)

    def go_to_sample(self, index: int):
        """Navigate to a specific sample by index."""
        if 0 <= index < len(self.samples):
            self.current_index = index
            self.current_sample = self.samples[index]
            self._load_current_sample_data()
            self.error_message = ""

    def go_to_sample_by_id(self, sample_id: str):
        """Navigate to a sample by its ID."""
        for i, sample in enumerate(self.samples):
            if sample.sample_id == sample_id:
                self.go_to_sample(i)
                return
        self.error_message = f"Sample not found: {sample_id}"

    def jump_to_sample(self, sample_id: str):
        """Jump to a specific sample ID from search."""
        self.go_to_sample_by_id(sample_id)

    def next_sample(self):
        """Go to next sample."""
        if self.current_index < len(self.samples) - 1:
            self.go_to_sample(self.current_index + 1)

    def prev_sample(self):
        """Go to previous sample."""
        if self.current_index > 0:
            self.go_to_sample(self.current_index - 1)

    def first_sample(self):
        """Go to first sample."""
        self.go_to_sample(0)

    def last_sample(self):
        """Go to last sample."""
        self.go_to_sample(len(self.samples) - 1)

    def next_unchecked(self):
        """Go to next unchecked sample."""
        for i in range(self.current_index + 1, len(self.samples)):
            sample = self.samples[i]
            review = self.review_statuses.get(sample.sample_id)
            if not review or not review.checked:
                self.go_to_sample(i)
                return
        # Wrap around
        for i in range(0, self.current_index):
            sample = self.samples[i]
            review = self.review_statuses.get(sample.sample_id)
            if not review or not review.checked:
                self.go_to_sample(i)
                return
        self.success_message = "All samples have been checked!"

    def next_flagged(self):
        """Go to next flagged sample."""
        for i in range(self.current_index + 1, len(self.samples)):
            sample = self.samples[i]
            review = self.review_statuses.get(sample.sample_id)
            if review and review.flagged:
                self.go_to_sample(i)
                return
        self.error_message = "No more flagged samples"

    def toggle_checked(self):
        """Toggle checked status for current sample."""
        if not self.current_sample.sample_id:
            return

        sample_id = self.current_sample.sample_id
        if sample_id not in self.review_statuses:
            self.review_statuses[sample_id] = ReviewStatus(sample_id=sample_id)

        review = self.review_statuses[sample_id]
        review.checked = not review.checked
        review.reviewed_at = datetime.now().isoformat()
        self.review_statuses[sample_id] = review

        self._save_review_statuses()
        self._update_stats()

    def toggle_flagged(self):
        """Toggle flagged status for current sample."""
        if not self.current_sample.sample_id:
            return

        sample_id = self.current_sample.sample_id
        if sample_id not in self.review_statuses:
            self.review_statuses[sample_id] = ReviewStatus(sample_id=sample_id)

        review = self.review_statuses[sample_id]
        review.flagged = not review.flagged
        self.review_statuses[sample_id] = review

        self._save_review_statuses()
        self._update_stats()

    def set_rating(self, rating: int):
        """Set rating for current sample."""
        if not self.current_sample.sample_id:
            return

        sample_id = self.current_sample.sample_id
        if sample_id not in self.review_statuses:
            self.review_statuses[sample_id] = ReviewStatus(sample_id=sample_id)

        review = self.review_statuses[sample_id]
        review.rating = rating
        self.review_statuses[sample_id] = review

        self._save_review_statuses()

    def update_notes(self, notes: str):
        """Update notes for current sample."""
        if not self.current_sample.sample_id:
            return

        sample_id = self.current_sample.sample_id
        if sample_id not in self.review_statuses:
            self.review_statuses[sample_id] = ReviewStatus(sample_id=sample_id)

        review = self.review_statuses[sample_id]
        review.notes = notes
        self.review_statuses[sample_id] = review

        self._save_review_statuses()

    def add_issue(self, issue: str):
        """Add an issue tag to current sample."""
        if not self.current_sample.sample_id or not issue:
            return

        sample_id = self.current_sample.sample_id
        if sample_id not in self.review_statuses:
            self.review_statuses[sample_id] = ReviewStatus(sample_id=sample_id)

        review = self.review_statuses[sample_id]
        if issue not in review.issues:
            review.issues = review.issues + [issue]
            self.review_statuses[sample_id] = review
            self._save_review_statuses()

    def remove_issue(self, issue: str):
        """Remove an issue tag from current sample."""
        if not self.current_sample.sample_id:
            return

        sample_id = self.current_sample.sample_id
        if sample_id in self.review_statuses:
            review = self.review_statuses[sample_id]
            if issue in review.issues:
                review.issues = [i for i in review.issues if i != issue]
                self.review_statuses[sample_id] = review
                self._save_review_statuses()

    def mark_checked_and_next(self):
        """Mark current as checked and go to next unchecked."""
        if not self.is_current_checked:
            self.toggle_checked()
        self.next_unchecked()

    # Filter handlers
    def set_filter_checked(self, value: str):
        self.filter_checked = value

    def set_filter_flagged(self, value: str):
        self.filter_flagged = value

    def set_filter_rating(self, value: str):
        self.filter_rating = int(value) if value.isdigit() else 0

    def set_filter_doc_type(self, value: str):
        self.filter_doc_type = value

    def set_filter_validation(self, value: str):
        self.filter_validation = value

    def set_search_query(self, query: str):
        self.search_query = query

    def clear_filters(self):
        """Reset all filters."""
        self.filter_checked = "all"
        self.filter_flagged = "all"
        self.filter_rating = 0
        self.filter_doc_type = "all"
        self.filter_validation = "all"
        self.search_query = ""

    # UI handlers
    def set_tab(self, tab: str):
        self.selected_tab = tab

    def toggle_sidebar(self):
        self.sidebar_collapsed = not self.sidebar_collapsed

    def toggle_dark_mode(self):
        self.dark_mode = not self.dark_mode

    def toggle_shortcuts(self):
        self.show_shortcuts = not self.show_shortcuts

    def toggle_stats(self):
        self.show_stats = not self.show_stats

    def toggle_bounding_boxes(self):
        self.show_bounding_boxes = not self.show_bounding_boxes

    def set_zoom(self, level: float):
        self.zoom_level = max(0.25, min(4.0, level))

    def zoom_in(self):
        self.set_zoom(self.zoom_level * 1.25)

    def zoom_out(self):
        self.set_zoom(self.zoom_level / 1.25)

    def reset_zoom(self):
        self.zoom_level = 1.0

    def clear_messages(self):
        """Clear error and success messages."""
        self.error_message = ""
        self.success_message = ""

    def export_review_report(self):
        """Export a summary report of all reviews."""
        if not self.dataset_path:
            self.error_message = "No dataset loaded"
            return

        report = {
            "generated_at": datetime.now().isoformat(),
            "dataset_path": self.dataset_path,
            "total_samples": self.total_samples,
            "checked_count": self.checked_count,
            "flagged_count": self.flagged_count,
            "progress_percent": round(self.progress_percent, 2),
            "reviews": {k: v.dict() for k, v in self.review_statuses.items()},
            "issues_summary": {item["issue"]: item["count"] for item in self.issues_summary},
            "stats_by_doc_type": self.stats_by_doc_type,
            "stats_by_rating": self.stats_by_rating,
        }

        report_path = Path(self.dataset_path) / "review_report.json"
        try:
            with open(report_path, "w") as f:
                json.dump(report, f, indent=2)
            self.success_message = f"Report exported to {report_path}"
        except Exception as e:
            self.error_message = f"Error exporting report: {e}"

    def export_flagged_list(self):
        """Export list of flagged samples."""
        if not self.dataset_path:
            self.error_message = "No dataset loaded"
            return

        flagged = [
            {
                "sample_id": sid,
                "issues": review.issues,
                "notes": review.notes,
                "rating": review.rating,
            }
            for sid, review in self.review_statuses.items()
            if review.flagged
        ]

        export_path = Path(self.dataset_path) / "flagged_samples.json"
        try:
            with open(export_path, "w") as f:
                json.dump(flagged, f, indent=2)
            self.success_message = f"Exported {len(flagged)} flagged samples to {export_path}"
        except Exception as e:
            self.error_message = f"Error exporting: {e}"
