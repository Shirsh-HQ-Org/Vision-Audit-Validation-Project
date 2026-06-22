"""
Dataset Review App - Enhanced UI with better UX and more features.
"""

import reflex as rx

from .state import AppState

# ═══════════════════════════════════════════════════════════════════════════════
# Theme & Styles
# ═══════════════════════════════════════════════════════════════════════════════

COLORS = {
    "primary": "#3b82f6",
    "success": "#10b981",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    "bg_dark": "#1e293b",
    "bg_sidebar": "#f8fafc",
    "border": "#e2e8f0",
    "text_muted": "#64748b",
}


# ═══════════════════════════════════════════════════════════════════════════════
# Navigation Bar
# ═══════════════════════════════════════════════════════════════════════════════


def navbar() -> rx.Component:
    return rx.box(
        rx.hstack(
            # Logo & Title
            rx.hstack(
                rx.icon("scan-search", size=28, color="white"),
                rx.heading("Dataset Review", size="5", color="white"),
                spacing="3",
                align="center",
            ),
            rx.spacer(),
            # Progress indicator
            rx.cond(
                AppState.dataset_loaded,
                rx.hstack(
                    rx.progress(
                        value=AppState.progress_percent,
                        max=100,
                        width="120px",
                        color_scheme="green",
                    ),
                    rx.text(AppState.progress_text, color="white", font_size="sm"),
                    rx.divider(orientation="vertical", height="20px"),
                    rx.badge(f"{AppState.flagged_count} flagged", color_scheme="red"),
                    spacing="3",
                    align="center",
                ),
                rx.text("No dataset loaded", color="gray.400"),
            ),
            # Action buttons
            rx.hstack(
                rx.tooltip(
                    rx.icon_button(
                        rx.icon("bar-chart-3", size=18),
                        on_click=AppState.toggle_stats,
                        variant="ghost",
                        color="white",
                    ),
                    content="Statistics",
                ),
                rx.tooltip(
                    rx.icon_button(
                        rx.icon("keyboard", size=18),
                        on_click=AppState.toggle_shortcuts,
                        variant="ghost",
                        color="white",
                    ),
                    content="Keyboard Shortcuts",
                ),
                rx.menu.root(
                    rx.menu.trigger(
                        rx.icon_button(
                            rx.icon("download", size=18),
                            variant="ghost",
                            color="white",
                        ),
                    ),
                    rx.menu.content(
                        rx.menu.item("Export Review Report", on_click=AppState.export_review_report),
                        rx.menu.item("Export Flagged List", on_click=AppState.export_flagged_list),
                    ),
                ),
                spacing="1",
            ),
            width="100%",
            padding="0.75rem 1.5rem",
            align="center",
        ),
        background=COLORS["bg_dark"],
        width="100%",
        position="sticky",
        top="0",
        z_index="100",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Dataset Loader
# ═══════════════════════════════════════════════════════════════════════════════


def dataset_loader() -> rx.Component:
    return rx.center(
        rx.card(
            rx.vstack(
                rx.icon("folder-open", size=48, color=COLORS["text_muted"]),
                rx.heading("Load Dataset", size="6"),
                rx.text(
                    "Enter the path to your dataset output directory",
                    color=COLORS["text_muted"],
                ),
                rx.hstack(
                    rx.input(
                        placeholder="/path/to/outputs",
                        value=AppState.dataset_path,
                        on_change=AppState.set_dataset_path,
                        width="400px",
                        size="3",
                    ),
                    rx.button(
                        rx.icon("folder-search", size=16),
                        "Load",
                        on_click=AppState.load_dataset_from_input,
                        color_scheme="blue",
                        size="3",
                    ),
                    spacing="2",
                ),
                rx.text(
                    "Expected structure: images/, annotations/, traces/",
                    font_size="sm",
                    color=COLORS["text_muted"],
                ),
                spacing="4",
                align="center",
                padding="2rem",
            ),
            width="500px",
        ),
        height="70vh",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Sidebar - Sample List
# ═══════════════════════════════════════════════════════════════════════════════


def sample_item(sample: dict) -> rx.Component:
    """Compact sample item with status indicators."""
    return rx.box(
        rx.hstack(
            rx.vstack(
                rx.text(sample["sample_id"], font_size="xs", font_weight="medium"),
                rx.hstack(
                    rx.cond(
                        sample["is_checked"],
                        rx.icon("check-circle", size=10, color="green"),
                        rx.box(width="10px"),
                    ),
                    rx.cond(
                        sample["is_flagged"],
                        rx.icon("flag", size=10, color="red"),
                        rx.box(width="10px"),
                    ),
                    rx.cond(
                        sample["rating"] > 0,
                        rx.text(f"{'★' * sample['rating']}", font_size="8px", color="gold"),
                        rx.box(),
                    ),
                    spacing="1",
                ),
                spacing="0",
                align="start",
            ),
            rx.spacer(),
            rx.vstack(
                rx.cond(
                    sample["has_annotation"],
                    rx.icon("file-text", size=10, color="blue"),
                    rx.icon("file-x", size=10, color="gray"),
                ),
                rx.cond(
                    sample["has_trace"],
                    rx.icon("activity", size=10, color="purple"),
                    rx.icon("activity", size=10, color="gray"),
                ),
                spacing="0",
            ),
            width="100%",
            align="center",
        ),
        padding="0.4rem 0.6rem",
        border_radius="md",
        cursor="pointer",
        on_click=lambda: AppState.go_to_sample(sample["index"]),
        _hover={"background": "blue.50"},
        background=rx.cond(
            AppState.current_index == sample["index"],
            "blue.100",
            "white",
        ),
        border_left=rx.cond(
            AppState.current_index == sample["index"],
            "3px solid #3b82f6",
            "3px solid transparent",
        ),
    )


def sidebar_filters() -> rx.Component:
    """Compact filter controls."""
    return rx.vstack(
        rx.input(
            placeholder="Search ID...",
            value=AppState.search_query,
            on_change=AppState.set_search_query,
            size="1",
            width="100%",
        ),
        rx.hstack(
            rx.select(
                ["all", "checked", "unchecked"],
                value=AppState.filter_checked,
                on_change=AppState.set_filter_checked,
                size="1",
                width="50%",
            ),
            rx.select(
                ["all", "flagged", "unflagged"],
                value=AppState.filter_flagged,
                on_change=AppState.set_filter_flagged,
                size="1",
                width="50%",
            ),
            width="100%",
        ),
        rx.hstack(
            rx.text(f"{AppState.filtered_count} samples", font_size="xs", color="gray"),
            rx.spacer(),
            rx.link(
                "Clear",
                on_click=AppState.clear_filters,
                font_size="xs",
            ),
            width="100%",
        ),
        spacing="2",
        width="100%",
        padding="0.5rem",
    )


def sidebar() -> rx.Component:
    return rx.box(
        rx.vstack(
            rx.hstack(
                rx.heading("Samples", size="3"),
                rx.spacer(),
                rx.icon_button(
                    rx.icon("panel-left-close", size=14),
                    on_click=AppState.toggle_sidebar,
                    variant="ghost",
                    size="1",
                ),
                width="100%",
                padding="0.5rem",
            ),
            sidebar_filters(),
            rx.divider(),
            rx.scroll_area(
                rx.vstack(
                    rx.foreach(
                        AppState.sample_list_dicts,
                        sample_item,
                    ),
                    spacing="1",
                    padding="0.25rem",
                    width="100%",
                ),
                height="calc(100vh - 280px)",
            ),
            spacing="0",
            width="100%",
        ),
        width="220px",
        min_width="220px",
        border_right=f"1px solid {COLORS['border']}",
        background=COLORS["bg_sidebar"],
        display=rx.cond(AppState.sidebar_collapsed, "none", "block"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Main Toolbar
# ═══════════════════════════════════════════════════════════════════════════════


def toolbar() -> rx.Component:
    return rx.hstack(
        # Sidebar toggle (when collapsed)
        rx.cond(
            AppState.sidebar_collapsed,
            rx.icon_button(
                rx.icon("panel-left-open", size=16),
                on_click=AppState.toggle_sidebar,
                variant="ghost",
            ),
            rx.box(),
        ),
        # Navigation
        rx.button_group(
            rx.tooltip(
                rx.icon_button(
                    rx.icon("chevrons-left", size=14),
                    on_click=AppState.first_sample,
                    variant="outline",
                    size="1",
                ),
                content="First (Home)",
            ),
            rx.tooltip(
                rx.icon_button(
                    rx.icon("chevron-left", size=14),
                    on_click=AppState.prev_sample,
                    variant="outline",
                    size="1",
                ),
                content="Previous (←)",
            ),
            rx.tooltip(
                rx.icon_button(
                    rx.icon("chevron-right", size=14),
                    on_click=AppState.next_sample,
                    variant="outline",
                    size="1",
                ),
                content="Next (→)",
            ),
            rx.tooltip(
                rx.icon_button(
                    rx.icon("chevrons-right", size=14),
                    on_click=AppState.last_sample,
                    variant="outline",
                    size="1",
                ),
                content="Last (End)",
            ),
        ),
        rx.text(
            f"{AppState.current_index + 1} / {AppState.total_samples}",
            font_size="sm",
            color="gray",
            min_width="80px",
            text_align="center",
        ),
        rx.divider(orientation="vertical", height="24px"),
        # Quick actions
        rx.tooltip(
            rx.button(
                rx.icon("skip-forward", size=14),
                "Next Unchecked",
                on_click=AppState.next_unchecked,
                variant="soft",
                size="1",
            ),
            content="Skip to next unchecked (N)",
        ),
        rx.tooltip(
            rx.button(
                rx.icon("check-check", size=14),
                "Check & Next",
                on_click=AppState.mark_checked_and_next,
                variant="soft",
                color_scheme="green",
                size="1",
            ),
            content="Mark checked and go to next (Enter)",
        ),
        rx.spacer(),
        # Current sample info
        rx.badge(AppState.current_sample_id, variant="soft", size="2"),
        rx.cond(
            AppState.ann_doc_type != "N/A",
            rx.badge(AppState.ann_doc_type, color_scheme="blue", variant="outline", size="1"),
            rx.box(),
        ),
        rx.divider(orientation="vertical", height="24px"),
        # Zoom controls
        rx.hstack(
            rx.icon_button(
                rx.icon("zoom-out", size=12),
                on_click=AppState.zoom_out,
                variant="ghost",
                size="1",
            ),
            rx.text(f"{AppState.zoom_percent}%", font_size="xs", min_width="40px", text_align="center"),
            rx.icon_button(
                rx.icon("zoom-in", size=12),
                on_click=AppState.zoom_in,
                variant="ghost",
                size="1",
            ),
            rx.icon_button(
                rx.icon("maximize-2", size=12),
                on_click=AppState.reset_zoom,
                variant="ghost",
                size="1",
            ),
            spacing="0",
        ),
        width="100%",
        padding="0.5rem 1rem",
        background="white",
        border_bottom=f"1px solid {COLORS['border']}",
        align="center",
        spacing="3",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Image Viewer
# ═══════════════════════════════════════════════════════════════════════════════


def image_viewer() -> rx.Component:
    return rx.box(
        rx.cond(
            AppState.has_current_image,
            rx.center(
                rx.image(
                    src=AppState.current_image_url,
                    max_width="100%",
                    max_height="100%",
                    object_fit="contain",
                    border_radius="lg",
                    box_shadow="lg",
                    style={
                        "transform": f"scale({AppState.zoom_level})",
                        "transition": "transform 0.15s ease-out",
                    },
                ),
                width="100%",
                height="100%",
                overflow="auto",
                padding="1rem",
            ),
            rx.center(
                rx.vstack(
                    rx.icon("image-off", size=64, color="gray"),
                    rx.text("No image selected", color="gray.500", font_size="lg"),
                    spacing="3",
                ),
                height="100%",
            ),
        ),
        flex="1",
        background="#f1f5f9",
        border_radius="md",
        overflow="hidden",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Review Controls
# ═══════════════════════════════════════════════════════════════════════════════


def review_controls() -> rx.Component:
    return rx.hstack(
        # Check button
        rx.tooltip(
            rx.button(
                rx.cond(
                    AppState.is_current_checked,
                    rx.hstack(rx.icon("check-circle", size=16), rx.text("Checked"), spacing="2"),
                    rx.hstack(rx.icon("circle", size=16), rx.text("Check"), spacing="2"),
                ),
                on_click=AppState.toggle_checked,
                color_scheme=rx.cond(AppState.is_current_checked, "green", "gray"),
                variant=rx.cond(AppState.is_current_checked, "solid", "outline"),
            ),
            content="Toggle checked (Space)",
        ),
        # Flag button
        rx.tooltip(
            rx.button(
                rx.cond(
                    AppState.is_current_flagged,
                    rx.hstack(rx.icon("flag", size=16), rx.text("Flagged"), spacing="2"),
                    rx.hstack(rx.icon("flag", size=16), rx.text("Flag"), spacing="2"),
                ),
                on_click=AppState.toggle_flagged,
                color_scheme=rx.cond(AppState.is_current_flagged, "red", "gray"),
                variant=rx.cond(AppState.is_current_flagged, "solid", "outline"),
            ),
            content="Toggle flag (F)",
        ),
        rx.divider(orientation="vertical", height="32px"),
        # Rating
        rx.hstack(
            rx.text("Rating:", font_size="sm", color="gray"),
            rx.foreach(
                [1, 2, 3, 4, 5],
                lambda i: rx.icon_button(
                    rx.icon(
                        "star",
                        size=18,
                        fill=rx.cond(i <= AppState.current_rating, "gold", "none"),
                        color=rx.cond(i <= AppState.current_rating, "gold", "gray"),
                    ),
                    on_click=lambda: AppState.set_rating(i),
                    variant="ghost",
                    size="1",
                ),
            ),
            spacing="0",
            align="center",
        ),
        spacing="3",
        justify="center",
        padding="0.75rem",
        background="white",
        border_top=f"1px solid {COLORS['border']}",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Info Panel Tabs
# ═══════════════════════════════════════════════════════════════════════════════


def annotation_tab() -> rx.Component:
    return rx.scroll_area(
        rx.vstack(
            rx.cond(
                AppState.has_annotation,
                rx.vstack(
                    # Summary card
                    rx.card(
                        rx.vstack(
                            rx.heading("Document Info", size="3"),
                            rx.table.root(
                                rx.table.body(
                                    rx.table.row(
                                        rx.table.cell("Type", font_weight="medium", width="100px"),
                                        rx.table.cell(AppState.ann_doc_type),
                                    ),
                                    rx.table.row(
                                        rx.table.cell("Industry", font_weight="medium"),
                                        rx.table.cell(AppState.ann_industry),
                                    ),
                                    rx.table.row(
                                        rx.table.cell("Locale", font_weight="medium"),
                                        rx.table.cell(AppState.ann_locale),
                                    ),
                                    rx.table.row(
                                        rx.table.cell("Validation", font_weight="medium"),
                                        rx.table.cell(
                                            rx.badge(
                                                AppState.ann_validation,
                                                color_scheme=rx.cond(
                                                    AppState.ann_validation == "PASS",
                                                    "green",
                                                    "red",
                                                ),
                                            ),
                                        ),
                                    ),
                                    rx.table.row(
                                        rx.table.cell("Fields", font_weight="medium"),
                                        rx.table.cell(AppState.ann_fields_count),
                                    ),
                                    rx.table.row(
                                        rx.table.cell("Line Items", font_weight="medium"),
                                        rx.table.cell(AppState.ann_line_items_count),
                                    ),
                                ),
                                size="1",
                            ),
                            spacing="2",
                        ),
                        width="100%",
                    ),
                    # Fields table
                    rx.cond(
                        AppState.ann_fields_count > 0,
                        rx.card(
                            rx.vstack(
                                rx.heading("Fields", size="3"),
                                rx.table.root(
                                    rx.table.header(
                                        rx.table.row(
                                            rx.table.column_header_cell("Field"),
                                            rx.table.column_header_cell("Value"),
                                        ),
                                    ),
                                    rx.table.body(
                                        rx.foreach(
                                            AppState.annotation_fields,
                                            lambda f: rx.table.row(
                                                rx.table.cell(f["key"], font_size="xs"),
                                                rx.table.cell(f["value"], font_size="xs"),
                                            ),
                                        ),
                                    ),
                                    size="1",
                                ),
                                spacing="2",
                            ),
                            width="100%",
                        ),
                        rx.box(),
                    ),
                    # Raw JSON
                    rx.accordion.root(
                        rx.accordion.item(
                            header="Raw JSON",
                            content=rx.code_block(
                                AppState.annotation_json,
                                language="json",
                                wrap_long_lines=True,
                            ),
                        ),
                        collapsible=True,
                        width="100%",
                    ),
                    spacing="3",
                    width="100%",
                ),
                rx.center(
                    rx.text("No annotation data", color="gray"),
                    padding="3rem",
                ),
            ),
            padding="1rem",
            width="100%",
        ),
        height="calc(100vh - 280px)",
    )


def trace_tab() -> rx.Component:
    return rx.scroll_area(
        rx.vstack(
            rx.cond(
                AppState.has_trace,
                rx.vstack(
                    # Summary
                    rx.card(
                        rx.vstack(
                            rx.heading("Generation Summary", size="3"),
                            rx.hstack(
                                rx.vstack(
                                    rx.text("Events", font_size="xs", color="gray"),
                                    rx.text(AppState.trace_total_events, font_weight="bold"),
                                    align="center",
                                ),
                                rx.vstack(
                                    rx.text("Augmentations", font_size="xs", color="gray"),
                                    rx.text(AppState.trace_augmentations, font_weight="bold"),
                                    align="center",
                                ),
                                rx.vstack(
                                    rx.text("OpenCV", font_size="xs", color="gray"),
                                    rx.text(AppState.trace_opencv, font_weight="bold"),
                                    align="center",
                                ),
                                rx.vstack(
                                    rx.text("Duration", font_size="xs", color="gray"),
                                    rx.text(f"{AppState.trace_duration}ms", font_weight="bold"),
                                    align="center",
                                ),
                                justify="around",
                                width="100%",
                            ),
                            spacing="3",
                        ),
                        width="100%",
                    ),
                    # Stages
                    rx.card(
                        rx.vstack(
                            rx.heading("Pipeline Stages", size="3"),
                            rx.wrap(
                                rx.foreach(
                                    AppState.trace_stages,
                                    lambda s: rx.badge(s, color_scheme="blue", variant="soft"),
                                ),
                                spacing="1",
                            ),
                            spacing="2",
                        ),
                        width="100%",
                    ),
                    # Events timeline
                    rx.card(
                        rx.vstack(
                            rx.heading("Events", size="3"),
                            rx.table.root(
                                rx.table.header(
                                    rx.table.row(
                                        rx.table.column_header_cell("Stage"),
                                        rx.table.column_header_cell("Function"),
                                        rx.table.column_header_cell("Result"),
                                    ),
                                ),
                                rx.table.body(
                                    rx.foreach(
                                        AppState.trace_events,
                                        lambda e: rx.table.row(
                                            rx.table.cell(
                                                rx.badge(e["stage"], size="1", variant="outline"),
                                            ),
                                            rx.table.cell(
                                                rx.text(e["function"], font_size="xs"),
                                            ),
                                            rx.table.cell(
                                                rx.text(e["result"], font_size="xs", color="gray"),
                                            ),
                                        ),
                                    ),
                                ),
                                size="1",
                            ),
                            spacing="2",
                        ),
                        width="100%",
                    ),
                    # Raw JSON
                    rx.accordion.root(
                        rx.accordion.item(
                            header="Raw JSON",
                            content=rx.code_block(
                                AppState.trace_json,
                                language="json",
                                wrap_long_lines=True,
                            ),
                        ),
                        collapsible=True,
                        width="100%",
                    ),
                    spacing="3",
                    width="100%",
                ),
                rx.center(
                    rx.text("No trace data", color="gray"),
                    padding="3rem",
                ),
            ),
            padding="1rem",
            width="100%",
        ),
        height="calc(100vh - 280px)",
    )


def diversity_tab() -> rx.Component:
    return rx.scroll_area(
        rx.vstack(
            rx.cond(
                AppState.has_trace,
                rx.vstack(
                    # Tags cloud
                    rx.card(
                        rx.vstack(
                            rx.hstack(
                                rx.heading("Diversity Tags", size="3"),
                                rx.badge(f"{len(AppState.diversity_tags)} tags", variant="soft"),
                                spacing="2",
                            ),
                            rx.wrap(
                                rx.foreach(
                                    AppState.diversity_tags,
                                    lambda tag: rx.badge(
                                        tag.replace("_", " "),
                                        color_scheme="purple",
                                        variant="surface",
                                    ),
                                ),
                                spacing="2",
                            ),
                            spacing="3",
                        ),
                        width="100%",
                    ),
                    # Compound scenario
                    rx.cond(
                        AppState.has_compound_scenario,
                        rx.card(
                            rx.vstack(
                                rx.heading("Compound Scenario", size="3"),
                                rx.badge(
                                    AppState.compound_scenario,
                                    color_scheme="orange",
                                    size="2",
                                ),
                                spacing="2",
                            ),
                            width="100%",
                        ),
                        rx.box(),
                    ),
                    spacing="3",
                    width="100%",
                ),
                rx.center(
                    rx.text("No diversity data", color="gray"),
                    padding="3rem",
                ),
            ),
            padding="1rem",
            width="100%",
        ),
        height="calc(100vh - 280px)",
    )


def review_tab() -> rx.Component:
    common_issues = [
        ("unreadable_text", "Unreadable Text"),
        ("wrong_layout", "Wrong Layout"),
        ("missing_fields", "Missing Fields"),
        ("bad_augmentation", "Bad Augmentation"),
        ("annotation_error", "Annotation Error"),
        ("rendering_issue", "Rendering Issue"),
        ("wrong_values", "Wrong Values"),
        ("blurry_image", "Blurry Image"),
    ]

    return rx.scroll_area(
        rx.vstack(
            # Quick issue tags
            rx.card(
                rx.vstack(
                    rx.heading("Quick Issues", size="3"),
                    rx.wrap(
                        *[
                            rx.badge(
                                label,
                                cursor="pointer",
                                on_click=lambda i=issue: AppState.add_issue(i),
                                color_scheme="gray",
                                variant="outline",
                                _hover={"background": "gray.100"},
                            )
                            for issue, label in common_issues
                        ],
                        spacing="2",
                    ),
                    spacing="2",
                ),
                width="100%",
            ),
            # Applied issues
            rx.cond(
                AppState.has_issues,
                rx.card(
                    rx.vstack(
                        rx.heading("Applied Issues", size="3"),
                        rx.wrap(
                            rx.foreach(
                                AppState.current_issues,
                                lambda issue: rx.badge(
                                    rx.hstack(
                                        rx.text(issue.replace("_", " ")),
                                        rx.icon("x", size=12),
                                        spacing="1",
                                    ),
                                    cursor="pointer",
                                    on_click=lambda: AppState.remove_issue(issue),
                                    color_scheme="red",
                                ),
                            ),
                            spacing="2",
                        ),
                        spacing="2",
                    ),
                    width="100%",
                ),
                rx.box(),
            ),
            # Notes
            rx.card(
                rx.vstack(
                    rx.heading("Notes", size="3"),
                    rx.text_area(
                        value=AppState.current_notes,
                        on_blur=AppState.update_notes,
                        placeholder="Add detailed notes about this sample...",
                        width="100%",
                        rows="6",
                    ),
                    spacing="2",
                ),
                width="100%",
            ),
            spacing="3",
            padding="1rem",
            width="100%",
        ),
        height="calc(100vh - 280px)",
    )


def info_panel() -> rx.Component:
    return rx.box(
        rx.tabs.root(
            rx.tabs.list(
                rx.tabs.trigger("Annotation", value="annotation"),
                rx.tabs.trigger("Trace", value="trace"),
                rx.tabs.trigger("Diversity", value="diversity"),
                rx.tabs.trigger("Review", value="review"),
            ),
            rx.tabs.content(annotation_tab(), value="annotation"),
            rx.tabs.content(trace_tab(), value="trace"),
            rx.tabs.content(diversity_tab(), value="diversity"),
            rx.tabs.content(review_tab(), value="review"),
            default_value="annotation",
            width="100%",
        ),
        width="400px",
        min_width="400px",
        border_left=f"1px solid {COLORS['border']}",
        background="white",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Modals & Overlays
# ═══════════════════════════════════════════════════════════════════════════════


def shortcuts_modal() -> rx.Component:
    shortcuts = [
        ("←/→", "Previous/Next sample"),
        ("Home/End", "First/Last sample"),
        ("Space", "Toggle checked"),
        ("F", "Toggle flagged"),
        ("1-5", "Set rating"),
        ("N", "Next unchecked"),
        ("Enter", "Check & Next"),
        ("+/-", "Zoom in/out"),
        ("0", "Reset zoom"),
    ]

    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Keyboard Shortcuts"),
            rx.table.root(
                rx.table.body(
                    *[
                        rx.table.row(
                            rx.table.cell(rx.kbd(key)),
                            rx.table.cell(action),
                        )
                        for key, action in shortcuts
                    ],
                ),
            ),
            rx.dialog.close(
                rx.button("Close", variant="soft"),
            ),
        ),
        open=AppState.show_shortcuts,
        on_open_change=lambda _: AppState.toggle_shortcuts(),
    )


def stats_modal() -> rx.Component:
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title("Dataset Statistics"),
            rx.vstack(
                rx.card(
                    rx.vstack(
                        rx.heading("Progress", size="3"),
                        rx.hstack(
                            rx.vstack(
                                rx.text("Total", font_size="sm", color="gray"),
                                rx.text(AppState.total_samples, font_size="xl", font_weight="bold"),
                            ),
                            rx.vstack(
                                rx.text("Checked", font_size="sm", color="gray"),
                                rx.text(AppState.checked_count, font_size="xl", font_weight="bold", color="green"),
                            ),
                            rx.vstack(
                                rx.text("Flagged", font_size="sm", color="gray"),
                                rx.text(AppState.flagged_count, font_size="xl", font_weight="bold", color="red"),
                            ),
                            rx.vstack(
                                rx.text("Progress", font_size="sm", color="gray"),
                                rx.text(f"{AppState.progress_percent:.1f}%", font_size="xl", font_weight="bold"),
                            ),
                            justify="around",
                            width="100%",
                        ),
                        spacing="3",
                    ),
                    width="100%",
                ),
                rx.card(
                    rx.vstack(
                        rx.heading("Issues Summary", size="3"),
                        rx.cond(
                            len(AppState.issues_summary) > 0,
                            rx.table.root(
                                rx.table.body(
                                    rx.foreach(
                                        AppState.issues_summary,
                                        lambda item: rx.table.row(
                                            rx.table.cell(item["issue"].replace("_", " ")),
                                            rx.table.cell(rx.badge(item["count"], color_scheme="red")),
                                        ),
                                    ),
                                ),
                                size="1",
                            ),
                            rx.text("No issues recorded", color="gray"),
                        ),
                        spacing="2",
                    ),
                    width="100%",
                ),
                spacing="3",
                width="100%",
            ),
            rx.dialog.close(
                rx.button("Close", variant="soft"),
            ),
            max_width="500px",
        ),
        open=AppState.show_stats,
        on_open_change=lambda _: AppState.toggle_stats(),
    )


def status_messages() -> rx.Component:
    return rx.fragment(
        rx.cond(
            AppState.error_message != "",
            rx.box(
                rx.callout(
                    AppState.error_message,
                    icon="alert-circle",
                    color="red",
                    size="1",
                ),
                padding="0.5rem 1rem",
                on_click=AppState.clear_messages,
                cursor="pointer",
            ),
            rx.box(),
        ),
        rx.cond(
            AppState.success_message != "",
            rx.box(
                rx.callout(
                    AppState.success_message,
                    icon="check-circle",
                    color="green",
                    size="1",
                ),
                padding="0.5rem 1rem",
                on_click=AppState.clear_messages,
                cursor="pointer",
            ),
            rx.box(),
        ),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Main Layout
# ═══════════════════════════════════════════════════════════════════════════════


def main_content() -> rx.Component:
    return rx.hstack(
        sidebar(),
        rx.vstack(
            toolbar(),
            rx.hstack(
                rx.vstack(
                    image_viewer(),
                    review_controls(),
                    spacing="0",
                    flex="1",
                ),
                info_panel(),
                spacing="0",
                flex="1",
                height="calc(100vh - 130px)",
            ),
            spacing="0",
            flex="1",
        ),
        spacing="0",
        width="100%",
        height="calc(100vh - 56px)",
    )


def index() -> rx.Component:
    return rx.box(
        navbar(),
        status_messages(),
        rx.cond(
            AppState.dataset_loaded,
            main_content(),
            dataset_loader(),
        ),
        shortcuts_modal(),
        stats_modal(),
        min_height="100vh",
        background="#f8fafc",
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Backend API
# ═══════════════════════════════════════════════════════════════════════════════

import os

from fastapi import Query
from fastapi.responses import FileResponse


async def serve_image(path: str = Query(...)):
    """Serve an image from the local filesystem."""
    import urllib.parse

    decoded_path = urllib.parse.unquote(path)
    if os.path.exists(decoded_path):
        return FileResponse(decoded_path)
    return {"error": "Image not found"}


# ═══════════════════════════════════════════════════════════════════════════════
# App Configuration
# ═══════════════════════════════════════════════════════════════════════════════

app = rx.App(
    theme=rx.theme(
        accent_color="blue",
        gray_color="slate",
        radius="medium",
    ),
)
app.add_page(index, route="/", title="Dataset Review")
app.api.add_api_route("/api/serve_image", serve_image, methods=["GET"])
