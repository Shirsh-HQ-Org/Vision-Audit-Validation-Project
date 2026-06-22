#!/usr/bin/env python3
"""Command-line entry point for the synthetic audit VLM data pipeline."""

from __future__ import annotations

import argparse
from typing import Any

from pipeline.orchestrator import DatasetOrchestrator, load_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic financial audit VLM samples.")
    parser.add_argument("--config", default="synthetic_data_generation/config/default.yaml", help="Path to YAML config.")
    parser.add_argument("--num-samples", type=int, default=None, help="Override pipeline.num_samples.")
    parser.add_argument("--start-index", type=int, default=0, help="First integer sample index.")
    parser.add_argument("--output-dir", default=None, help="Override pipeline.output_dir.")
    parser.add_argument(
        "--framework",
        choices=["sequential", "multiprocessing", "ray"],
        default=None,
        help="Parallel framework override.",
    )
    parser.add_argument("--workers", type=int, default=None, help="Override parallelism.num_workers.")
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Regenerate samples even if outputs already exist.",
    )
    return parser.parse_args()


def apply_overrides(cfg: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    cfg.setdefault("pipeline", {})
    cfg.setdefault("parallelism", {})
    if args.num_samples is not None:
        cfg["pipeline"]["num_samples"] = args.num_samples
    if args.output_dir is not None:
        cfg["pipeline"]["output_dir"] = args.output_dir
    if args.framework is not None:
        cfg["parallelism"]["framework"] = args.framework
    if args.workers is not None:
        cfg["parallelism"]["num_workers"] = args.workers
    if args.no_resume:
        cfg["pipeline"]["resume"] = False
    return cfg


def main() -> None:
    args = parse_args()
    cfg = apply_overrides(load_config(args.config), args)
    orchestrator = DatasetOrchestrator(cfg)
    orchestrator.run(start_index=args.start_index, num_samples=cfg["pipeline"].get("num_samples"))


if __name__ == "__main__":
    main()
