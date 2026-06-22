"""
renderer_factory.py
-------------------
Unified rendering factory that coordinates multiple rendering backends.

This module provides a single entry point for document rendering, automatically
selecting or mixing backends based on configuration and diversity requirements.

Supported backends:
- PIL: Fast, lightweight rendering for basic documents
- WeasyPrint: Production-grade HTML/CSS rendering
- Playwright: Full browser rendering with modern CSS support
- Blender: Photorealistic 3D scene rendering

The factory can also combine backends (e.g., render with Playwright,
then composite into a Blender scene for photorealism).
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

from PIL import Image
from pipeline.content_generator import ContentPackage

LOGGER = logging.getLogger(__name__)


class RenderBackend(Enum):
    """Available rendering backends."""

    PIL = "pil"
    WEASYPRINT = "weasyprint"
    PLAYWRIGHT = "playwright"
    BLENDER = "blender"
    PLAYWRIGHT_BLENDER = "playwright_blender"


@dataclass
class RenderResult:
    """Result from a rendering operation."""

    image: Image.Image
    backend_used: RenderBackend
    render_metadata: Dict[str, Any] = field(default_factory=dict)
    document_corners: Optional[List[Tuple[float, float]]] = None
    render_time_ms: float = 0.0


class RendererFactory:
    """
    Factory for creating and coordinating document renderers.

    Supports automatic backend selection based on document type, diversity
    profile, and configuration. Can mix multiple backends for different
    quality tiers within a dataset.
    """

    def __init__(self, cfg: Dict[str, Any], seed: int = 0):
        self.cfg = cfg
        self.render_cfg = cfg.get("rendering", {})
        self.rng = random.Random(seed)
        self.seed = seed

        self._backend_weights = self._parse_backend_weights()
        self._renderers: dict[RenderBackend, Any] = {}
        self._init_renderers()

    def _parse_backend_weights(self) -> dict[RenderBackend, float]:
        """Parse backend selection weights from config."""
        weights_cfg = self.render_cfg.get("backend_weights", {})
        defaults = {
            RenderBackend.PIL: 0.50,
            RenderBackend.WEASYPRINT: 0.25,
            RenderBackend.PLAYWRIGHT: 0.20,
            RenderBackend.BLENDER: 0.05,
        }

        weights = {}
        for backend in RenderBackend:
            if backend == RenderBackend.PLAYWRIGHT_BLENDER:
                weights[backend] = float(weights_cfg.get("playwright_blender", 0.0))
            else:
                weights[backend] = float(weights_cfg.get(backend.value, defaults.get(backend, 0.0)))

        return weights

    def _init_renderers(self) -> None:
        """Initialize available renderers based on dependencies."""
        from pipeline.template_renderer import TemplateRenderer

        self._renderers[RenderBackend.PIL] = TemplateRenderer(self.cfg, seed=self.seed)

        if self._backend_weights.get(RenderBackend.WEASYPRINT, 0) > 0:
            try:
                from pipeline.weasyprint_renderer import WeasyPrintRenderer

                self._renderers[RenderBackend.WEASYPRINT] = WeasyPrintRenderer(self.cfg, seed=self.seed)
                LOGGER.info("WeasyPrint renderer initialized")
            except ImportError as e:
                LOGGER.warning("WeasyPrint not available: %s", e)
                self._backend_weights[RenderBackend.WEASYPRINT] = 0

        if self._backend_weights.get(RenderBackend.PLAYWRIGHT, 0) > 0:
            try:
                from pipeline.playwright_renderer import PlaywrightRenderer

                self._renderers[RenderBackend.PLAYWRIGHT] = PlaywrightRenderer(self.cfg, seed=self.seed)
                LOGGER.info("Playwright renderer initialized")
            except ImportError as e:
                LOGGER.warning("Playwright not available: %s", e)
                self._backend_weights[RenderBackend.PLAYWRIGHT] = 0

        if self._backend_weights.get(RenderBackend.BLENDER, 0) > 0 or self._backend_weights.get(RenderBackend.PLAYWRIGHT_BLENDER, 0) > 0:
            try:
                from pipeline.blender_renderer import BlenderRenderer

                self._renderers[RenderBackend.BLENDER] = BlenderRenderer(self.cfg, seed=self.seed)
                LOGGER.info("Blender renderer initialized")
            except Exception as e:
                LOGGER.warning("Blender not available: %s", e)
                self._backend_weights[RenderBackend.BLENDER] = 0
                self._backend_weights[RenderBackend.PLAYWRIGHT_BLENDER] = 0

    def render(
        self,
        pkg: ContentPackage,
        backend: Optional[RenderBackend] = None,
        profile: Optional[Dict[str, Any]] = None,
    ) -> RenderResult:
        """
        Render a content package to an image.

        Args:
            pkg: The ContentPackage to render
            backend: Specific backend to use (None for auto-selection)
            profile: Diversity profile affecting rendering decisions

        Returns:
            RenderResult containing the image and metadata
        """
        if backend is None:
            backend = self._select_backend(pkg, profile)

        if backend == RenderBackend.PLAYWRIGHT_BLENDER:
            return self._render_playwright_blender(pkg, profile)

        renderer = self._get_renderer(backend)
        if renderer is None:
            backend = RenderBackend.PIL
            renderer = self._renderers[RenderBackend.PIL]

        import time

        start = time.perf_counter()

        if backend == RenderBackend.BLENDER:
            pil_img = self._renderers[RenderBackend.PIL].render(pkg)
            result = renderer.render(pil_img, profile)
            return RenderResult(
                image=result.image,
                backend_used=backend,
                render_metadata={
                    "scene_config": result.scene_config.to_dict(),
                    "document_corners_2d": result.document_corners_2d,
                    "props_placed": result.props_placed,
                },
                document_corners=[tuple(c) for c in result.document_corners_2d],
                render_time_ms=(time.perf_counter() - start) * 1000,
            )

        try:
            image = renderer.render(pkg)
        except Exception as e:
            LOGGER.warning("Renderer %s failed: %s", backend, e)
            # Fallback to PIL TemplateRenderer
            pil_renderer = self._renderers.get(RenderBackend.PIL)
            if pil_renderer is None:
                raise
            image = pil_renderer.render(pkg)
            render_time = (time.perf_counter() - start) * 1000
            return RenderResult(
                image=image,
                backend_used=RenderBackend.PIL,
                render_metadata={"backend": "fallback_pil", "error": str(e)},
                render_time_ms=render_time,
            )

        render_time = (time.perf_counter() - start) * 1000

        return RenderResult(
            image=image,
            backend_used=backend,
            render_metadata={"backend": backend.value},
            render_time_ms=render_time,
        )

    def _render_playwright_blender(
        self,
        pkg: ContentPackage,
        profile: Optional[Dict[str, Any]],
    ) -> RenderResult:
        """Render with Playwright then composite in Blender scene."""
        import time

        start = time.perf_counter()

        playwright = self._get_renderer(RenderBackend.PLAYWRIGHT)
        blender = self._get_renderer(RenderBackend.BLENDER)

        if playwright is None or blender is None:
            return self.render(pkg, backend=RenderBackend.PIL, profile=profile)

        doc_image = playwright.render(pkg)
        result = blender.render(doc_image, profile)

        return RenderResult(
            image=result.image,
            backend_used=RenderBackend.PLAYWRIGHT_BLENDER,
            render_metadata={
                "playwright_stage": True,
                "blender_stage": True,
                "scene_config": result.scene_config.to_dict(),
                "document_corners_2d": result.document_corners_2d,
            },
            document_corners=[tuple(c) for c in result.document_corners_2d],
            render_time_ms=(time.perf_counter() - start) * 1000,
        )

    def _select_backend(
        self,
        pkg: ContentPackage,
        profile: Optional[Dict[str, Any]],
    ) -> RenderBackend:
        """Select appropriate backend based on package and profile."""
        tags = set((profile or {}).get("all_tags", []))

        if "photorealistic_background" in tags or "3d_scene" in tags:
            if self._backend_weights.get(RenderBackend.BLENDER, 0) > 0:
                return RenderBackend.BLENDER

        if "high_fidelity_render" in tags or "browser_screenshot" in tags:
            if self._backend_weights.get(RenderBackend.PLAYWRIGHT, 0) > 0:
                return RenderBackend.PLAYWRIGHT

        if "web_portal_screenshot" in tags or "modern_css_layout" in tags:
            if self._backend_weights.get(RenderBackend.PLAYWRIGHT, 0) > 0:
                return RenderBackend.PLAYWRIGHT

        complex_types = {
            "bank_statement",
            "salary_slip",
            "tax_return",
            "customs_declaration",
        }
        if pkg.doc_type in complex_types:
            if self._backend_weights.get(RenderBackend.WEASYPRINT, 0) > 0:
                return RenderBackend.WEASYPRINT

        return self._weighted_random_backend()

    def _weighted_random_backend(self) -> RenderBackend:
        """Select backend randomly based on configured weights."""
        available = [(b, w) for b, w in self._backend_weights.items() if w > 0 and b in self._renderers]

        if not available:
            return RenderBackend.PIL

        total = sum(w for _, w in available)
        r = self.rng.random() * total
        cumulative = 0.0

        for backend, weight in available:
            cumulative += weight
            if cumulative >= r:
                return backend

        return available[-1][0]

    def _get_renderer(self, backend: RenderBackend) -> Optional[Any]:
        """Get renderer instance for backend."""
        return self._renderers.get(backend)

    def get_available_backends(self) -> List[RenderBackend]:
        """Return list of successfully initialized backends."""
        return list(self._renderers.keys())

    def set_backend_weight(self, backend: RenderBackend, weight: float) -> None:
        """Update weight for a specific backend."""
        if backend in self._renderers:
            self._backend_weights[backend] = max(0.0, weight)


class MultiBackendRenderer:
    """
    High-level renderer that ensures diversity across backends.

    Tracks backend usage to ensure balanced representation in the dataset.
    Useful for generating diverse training data with mixed render quality.
    """

    def __init__(
        self,
        cfg: Dict[str, Any],
        seed: int = 0,
        target_distribution: Optional[Dict[str, float]] = None,
    ):
        self.factory = RendererFactory(cfg, seed=seed)
        self.rng = random.Random(seed)

        self.target_distribution = target_distribution or {
            "pil": 0.50,
            "weasyprint": 0.25,
            "playwright": 0.20,
            "blender": 0.05,
        }

        self._usage_counts: Dict[RenderBackend, int] = {b: 0 for b in RenderBackend}
        self._total_renders = 0

    def render(
        self,
        pkg: ContentPackage,
        profile: Optional[Dict[str, Any]] = None,
    ) -> RenderResult:
        """
        Render package, balancing backend usage over time.

        Args:
            pkg: ContentPackage to render
            profile: Diversity profile

        Returns:
            RenderResult with image and metadata
        """
        backend = self._select_balanced_backend(pkg, profile)
        result = self.factory.render(pkg, backend=backend, profile=profile)

        self._usage_counts[result.backend_used] += 1
        self._total_renders += 1

        return result

    def _select_balanced_backend(
        self,
        pkg: ContentPackage,
        profile: Optional[Dict[str, Any]],
    ) -> RenderBackend:
        """Select backend to maintain target distribution."""
        if self._total_renders < 10:
            return self.factory._select_backend(pkg, profile)

        available = self.factory.get_available_backends()
        current_dist = {b: self._usage_counts[b] / max(1, self._total_renders) for b in available}

        underrepresented = []
        for backend in available:
            target = self.target_distribution.get(backend.value, 0)
            if target > 0 and current_dist.get(backend, 0) < target * 0.8:
                underrepresented.append(backend)

        if underrepresented:
            return self.rng.choice(underrepresented)

        return self.factory._select_backend(pkg, profile)

    def get_usage_stats(self) -> Dict[str, Any]:
        """Return backend usage statistics."""
        return {
            "total_renders": self._total_renders,
            "by_backend": {
                b.value: {
                    "count": self._usage_counts[b],
                    "percentage": (self._usage_counts[b] / max(1, self._total_renders) * 100),
                }
                for b in self._usage_counts
                if self._usage_counts[b] > 0
            },
        }


def create_renderer(
    cfg: Dict[str, Any],
    seed: int = 0,
    balanced: bool = True,
) -> Union[RendererFactory, MultiBackendRenderer]:
    """
    Create appropriate renderer based on configuration.

    Args:
        cfg: Pipeline configuration
        seed: Random seed
        balanced: If True, returns MultiBackendRenderer for balanced usage

    Returns:
        Renderer instance
    """
    if balanced:
        return MultiBackendRenderer(cfg, seed=seed)
    return RendererFactory(cfg, seed=seed)
