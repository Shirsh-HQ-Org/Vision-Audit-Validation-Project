"""
tracer.py
─────────
End-to-end tracing system for the synthetic document generation pipeline.

Captures all function calls, parameters, and random values to enable:
- Full debugging of bad images
- Reproducibility of any sample
- Understanding what effects were applied

Usage:
    from pipeline.tracer import Tracer, trace_call

    # In orchestrator - create tracer for each sample
    tracer = Tracer(sample_id="00000001", seed=42)

    # In any pipeline function - log the call
    @trace_call
    def apply_some_effect(img, param1, param2):
        ...

    # Or manually log
    tracer.log("apply_blur", {"sigma": 2.5, "kernel": 5}, result_info="applied")

    # Save trace alongside image
    tracer.save("outputs/traces/00000001_trace.json")
"""

from __future__ import annotations

import functools
import json
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


@dataclass
class TraceEvent:
    """A single traced event in the pipeline."""

    timestamp: float
    module: str
    function: str
    stage: str
    parameters: Dict[str, Any]
    result: Optional[str] = None
    duration_ms: Optional[float] = None
    random_values: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Remove None values for cleaner output
        return {k: v for k, v in d.items() if v is not None}


@dataclass
class TraceContext:
    """Full trace context for a single sample."""

    sample_id: str
    seed: int
    start_time: str
    doc_type: str = ""
    industry: str = ""
    locale: str = ""
    template_variant: int = 0
    diversity_tags: List[str] = field(default_factory=list)
    compound_scenario: Optional[str] = None
    events: List[TraceEvent] = field(default_factory=list)
    final_status: str = "in_progress"
    error_message: Optional[str] = None
    end_time: Optional[str] = None
    total_duration_ms: Optional[float] = None

    # Summary statistics
    augmentations_applied: int = 0
    opencv_effects_applied: int = 0
    stages_completed: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "sample_id": self.sample_id,
            "seed": self.seed,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "total_duration_ms": self.total_duration_ms,
            "doc_type": self.doc_type,
            "industry": self.industry,
            "locale": self.locale,
            "template_variant": self.template_variant,
            "diversity_tags": self.diversity_tags,
            "compound_scenario": self.compound_scenario,
            "final_status": self.final_status,
            "error_message": self.error_message,
            "summary": {
                "augmentations_applied": self.augmentations_applied,
                "opencv_effects_applied": self.opencv_effects_applied,
                "stages_completed": self.stages_completed,
                "total_events": len(self.events),
            },
            "events": [e.to_dict() for e in self.events],
        }
        return {k: v for k, v in d.items() if v is not None}


# Thread-local storage for the current tracer
_tracer_local = threading.local()


def get_current_tracer() -> Optional["Tracer"]:
    """Get the tracer for the current thread/sample."""
    return getattr(_tracer_local, "tracer", None)


def set_current_tracer(tracer: Optional["Tracer"]) -> None:
    """Set the tracer for the current thread/sample."""
    _tracer_local.tracer = tracer


class Tracer:
    """
    End-to-end tracer for a single sample generation.

    Captures all function calls, parameters, and random values.
    Thread-safe for parallel processing.
    """

    def __init__(
        self,
        sample_id: str,
        seed: int,
        doc_type: str = "",
        industry: str = "",
        locale: str = "",
        enabled: bool = True,
    ):
        self.enabled = enabled
        self._start_time = time.time()
        self.context = TraceContext(
            sample_id=sample_id,
            seed=seed,
            start_time=datetime.now().isoformat(),
            doc_type=doc_type,
            industry=industry,
            locale=locale,
        )
        self._current_stage = "init"

    def __enter__(self) -> "Tracer":
        """Context manager entry - set as current tracer."""
        set_current_tracer(self)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit - finalize trace."""
        if exc_type is not None:
            self.context.final_status = "error"
            self.context.error_message = str(exc_val)
        else:
            self.context.final_status = "completed"

        self.context.end_time = datetime.now().isoformat()
        self.context.total_duration_ms = (time.time() - self._start_time) * 1000
        set_current_tracer(None)

    def set_metadata(
        self,
        doc_type: str = None,
        industry: str = None,
        locale: str = None,
        template_variant: int = None,
        diversity_tags: List[str] = None,
        compound_scenario: str = None,
    ) -> None:
        """Set sample metadata for the trace."""
        if doc_type is not None:
            self.context.doc_type = doc_type
        if industry is not None:
            self.context.industry = industry
        if locale is not None:
            self.context.locale = locale
        if template_variant is not None:
            self.context.template_variant = template_variant
        if diversity_tags is not None:
            self.context.diversity_tags = diversity_tags
        if compound_scenario is not None:
            self.context.compound_scenario = compound_scenario

    def set_stage(self, stage: str) -> None:
        """Set the current pipeline stage."""
        self._current_stage = stage
        if stage not in self.context.stages_completed:
            self.context.stages_completed.append(stage)

    @contextmanager
    def stage(self, stage_name: str):
        """Context manager for pipeline stages."""
        prev_stage = self._current_stage
        self.set_stage(stage_name)
        start = time.time()
        try:
            yield
        finally:
            duration = (time.time() - start) * 1000
            self.log(
                "stage_complete",
                {"stage": stage_name},
                module="tracer",
                result=f"completed in {duration:.1f}ms",
            )
            self._current_stage = prev_stage

    def log(
        self,
        function: str,
        parameters: Dict[str, Any],
        module: str = "unknown",
        result: str = None,
        duration_ms: float = None,
        random_values: Dict[str, Any] = None,
        notes: str = None,
    ) -> None:
        """Log a trace event."""
        if not self.enabled:
            return

        # Sanitize parameters for JSON serialization
        safe_params = self._sanitize_params(parameters)
        safe_random = self._sanitize_params(random_values) if random_values else None

        event = TraceEvent(
            timestamp=time.time() - self._start_time,
            module=module,
            function=function,
            stage=self._current_stage,
            parameters=safe_params,
            result=result,
            duration_ms=duration_ms,
            random_values=safe_random,
            notes=notes,
        )
        self.context.events.append(event)

        # Update counters
        if "augment" in function.lower() or "apply_" in function:
            self.context.augmentations_applied += 1
        if module == "opencv_augmentations":
            self.context.opencv_effects_applied += 1

    def log_augmentation(
        self,
        effect_name: str,
        parameters: Dict[str, Any],
        applied: bool = True,
        intensity: float = None,
    ) -> None:
        """Convenience method for logging augmentation effects."""
        params = dict(parameters)
        if intensity is not None:
            params["intensity"] = intensity
        params["applied"] = applied

        self.log(
            function=effect_name,
            parameters=params,
            module="augmentation",
            result="applied" if applied else "skipped",
        )

    def log_opencv_effect(
        self,
        effect_name: str,
        parameters: Dict[str, Any],
        triggered_by: str = None,
    ) -> None:
        """Convenience method for logging OpenCV augmentation effects."""
        params = dict(parameters)
        if triggered_by:
            params["triggered_by"] = triggered_by

        self.log(
            function=effect_name,
            parameters=params,
            module="opencv_augmentations",
            result="applied",
        )
        self.context.opencv_effects_applied += 1

    def log_random(
        self,
        function: str,
        random_values: Dict[str, Any],
        description: str = None,
    ) -> None:
        """Log random values used for reproducibility."""
        self.log(
            function=function,
            parameters={},
            module="random",
            random_values=random_values,
            notes=description,
        )

    def _sanitize_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Convert parameters to JSON-serializable format."""
        if params is None:
            return {}

        safe = {}
        for k, v in params.items():
            try:
                # Skip large objects
                if hasattr(v, "shape"):  # numpy array
                    safe[k] = f"<array shape={v.shape}>"
                elif hasattr(v, "size") and hasattr(v, "mode"):  # PIL Image
                    safe[k] = f"<Image size={v.size} mode={v.mode}>"
                elif isinstance(v, bytes):
                    safe[k] = f"<bytes len={len(v)}>"
                elif isinstance(v, (int, float, str, bool, type(None))):
                    safe[k] = v
                elif isinstance(v, (list, tuple)):
                    if len(v) > 20:
                        safe[k] = f"<list len={len(v)}>"
                    else:
                        safe[k] = [self._sanitize_value(x) for x in v]
                elif isinstance(v, dict):
                    if len(v) > 20:
                        safe[k] = f"<dict len={len(v)}>"
                    else:
                        safe[k] = self._sanitize_params(v)
                else:
                    safe[k] = str(v)[:100]
            except Exception:
                safe[k] = f"<{type(v).__name__}>"
        return safe

    def _sanitize_value(self, v: Any) -> Any:
        """Sanitize a single value for JSON."""
        if isinstance(v, (int, float, str, bool, type(None))):
            return v
        elif isinstance(v, (list, tuple)):
            return [self._sanitize_value(x) for x in v[:10]]
        elif isinstance(v, dict):
            return self._sanitize_params(v)
        else:
            return str(v)[:50]

    def save(self, path: str | Path) -> None:
        """Save the trace to a JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w") as f:
            json.dump(self.context.to_dict(), f, indent=2)

    def to_dict(self) -> Dict[str, Any]:
        """Get the trace as a dictionary."""
        return self.context.to_dict()

    def to_json(self) -> str:
        """Get the trace as a JSON string."""
        return json.dumps(self.context.to_dict(), indent=2)

    def get_summary(self) -> Dict[str, Any]:
        """Get a brief summary of the trace."""
        return {
            "sample_id": self.context.sample_id,
            "seed": self.context.seed,
            "doc_type": self.context.doc_type,
            "status": self.context.final_status,
            "augmentations": self.context.augmentations_applied,
            "opencv_effects": self.context.opencv_effects_applied,
            "stages": self.context.stages_completed,
            "total_events": len(self.context.events),
            "duration_ms": self.context.total_duration_ms,
        }


def trace_call(
    module: str = None,
    stage: str = None,
    log_params: List[str] = None,
    skip_params: List[str] = None,
):
    """
    Decorator to automatically trace function calls.

    Args:
        module: Module name for the trace (defaults to function's module)
        stage: Pipeline stage (defaults to current stage)
        log_params: List of parameter names to log (defaults to all)
        skip_params: List of parameter names to skip (e.g., large objects)

    Example:
        @trace_call(module="augmentation", skip_params=["img"])
        def apply_blur(img, sigma, kernel_size):
            ...
    """
    skip_params = skip_params or ["img", "image", "arr", "array", "draw", "self"]

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            tracer = get_current_tracer()

            if tracer is None or not tracer.enabled:
                return func(*args, **kwargs)

            # Extract parameters
            func_module = module or func.__module__.split(".")[-1]
            func_stage = stage or tracer._current_stage

            # Build parameter dict
            import inspect

            sig = inspect.signature(func)
            bound = sig.bind_partial(*args, **kwargs)
            bound.apply_defaults()

            params = {}
            for name, value in bound.arguments.items():
                if name in skip_params:
                    continue
                if log_params is not None and name not in log_params:
                    continue
                params[name] = value

            # Execute and time the function
            start = time.time()
            try:
                result = func(*args, **kwargs)
                duration = (time.time() - start) * 1000

                tracer.log(
                    function=func.__name__,
                    parameters=params,
                    module=func_module,
                    result="success",
                    duration_ms=duration,
                )
                return result
            except Exception as e:
                duration = (time.time() - start) * 1000
                tracer.log(
                    function=func.__name__,
                    parameters=params,
                    module=func_module,
                    result=f"error: {str(e)[:100]}",
                    duration_ms=duration,
                )
                raise

        return wrapper

    return decorator


class TraceBatch:
    """
    Collects traces for a batch of samples.

    Useful for writing batch summaries and identifying patterns in failures.
    """

    def __init__(self, batch_id: str = None):
        self.batch_id = batch_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.traces: List[TraceContext] = []
        self.start_time = datetime.now()

    def add(self, tracer: Tracer) -> None:
        """Add a completed trace to the batch."""
        self.traces.append(tracer.context)

    def get_failures(self) -> List[TraceContext]:
        """Get all failed traces."""
        return [t for t in self.traces if t.final_status == "error"]

    def get_summary(self) -> Dict[str, Any]:
        """Get batch summary statistics."""
        total = len(self.traces)
        if total == 0:
            return {"batch_id": self.batch_id, "total": 0}

        completed = sum(1 for t in self.traces if t.final_status == "completed")
        errors = sum(1 for t in self.traces if t.final_status == "error")

        aug_counts = [t.augmentations_applied for t in self.traces]
        opencv_counts = [t.opencv_effects_applied for t in self.traces]
        durations = [t.total_duration_ms for t in self.traces if t.total_duration_ms]

        return {
            "batch_id": self.batch_id,
            "total_samples": total,
            "completed": completed,
            "errors": errors,
            "success_rate": completed / total if total > 0 else 0,
            "augmentation_stats": {
                "min": min(aug_counts) if aug_counts else 0,
                "max": max(aug_counts) if aug_counts else 0,
                "avg": sum(aug_counts) / len(aug_counts) if aug_counts else 0,
            },
            "opencv_effect_stats": {
                "min": min(opencv_counts) if opencv_counts else 0,
                "max": max(opencv_counts) if opencv_counts else 0,
                "avg": sum(opencv_counts) / len(opencv_counts) if opencv_counts else 0,
            },
            "duration_stats_ms": {
                "min": min(durations) if durations else 0,
                "max": max(durations) if durations else 0,
                "avg": sum(durations) / len(durations) if durations else 0,
            },
        }

    def save(self, path: str | Path) -> None:
        """Save batch summary to JSON."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "summary": self.get_summary(),
            "traces": [t.to_dict() for t in self.traces],
        }

        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    def save_failures(self, path: str | Path) -> None:
        """Save only failed traces for debugging."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        failures = self.get_failures()
        data = {
            "batch_id": self.batch_id,
            "total_failures": len(failures),
            "failures": [t.to_dict() for t in failures],
        }

        with open(path, "w") as f:
            json.dump(data, f, indent=2)
