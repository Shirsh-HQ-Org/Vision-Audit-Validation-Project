#!/usr/bin/env python3
"""
generate_samples.py
-------------------
Example usage script for the synthetic document generation pipeline.

Usage:
    # Generate 100 samples with default config
    python scripts/generate_samples.py

    # Generate 1000 samples with custom config
    python scripts/generate_samples.py --config config/default.yaml --num-samples 1000

    # Generate specific range
    python scripts/generate_samples.py --start 0 --num-samples 50

    # Quick test (10 samples, sequential)
    python scripts/generate_samples.py --quick-test
"""

import argparse
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic document images for VLM training")
    parser.add_argument(
        "--config",
        type=str,
        default="config/default.yaml",
        help="Path to config file (default: config/default.yaml)",
    )
    parser.add_argument(
        "--num-samples",
        type=int,
        default=None,
        help="Number of samples to generate (overrides config)",
    )
    parser.add_argument(
        "--start",
        type=int,
        default=0,
        help="Starting sample index (default: 0)",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="Output directory (overrides config)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Number of parallel workers (overrides config)",
    )
    parser.add_argument(
        "--quick-test",
        action="store_true",
        help="Quick test: 10 samples, sequential, no resume",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed (overrides config)",
    )
    args = parser.parse_args()

    from pipeline.orchestrator import DatasetOrchestrator, load_config

    config_path = PROJECT_ROOT / args.config
    if not config_path.exists():
        print(f"Error: Config file not found: {config_path}")
        return 1

    print(f"Loading config from: {config_path}")
    cfg = load_config(str(config_path))

    if args.quick_test:
        cfg["pipeline"]["num_samples"] = 10
        cfg["pipeline"]["resume"] = False
        cfg["parallelism"]["framework"] = "sequential"
        cfg["parallelism"]["num_workers"] = 1
        print("Quick test mode: 10 samples, sequential, no resume")

    if args.num_samples is not None:
        cfg["pipeline"]["num_samples"] = args.num_samples

    if args.output_dir is not None:
        cfg["pipeline"]["output_dir"] = args.output_dir

    if args.workers is not None:
        cfg["parallelism"]["num_workers"] = args.workers

    if args.seed is not None:
        cfg["pipeline"]["seed"] = args.seed

    print(f"\nPipeline Configuration:")
    print(f"  Output directory: {cfg['pipeline']['output_dir']}")
    print(f"  Number of samples: {cfg['pipeline']['num_samples']}")
    print(f"  Starting index: {args.start}")
    print(f"  Parallelism: {cfg['parallelism'].get('framework', 'sequential')}")
    print(f"  Workers: {cfg['parallelism'].get('num_workers', 1)}")
    print(f"  Renderer: {cfg['rendering'].get('renderer', 'pil')}")
    print()

    orchestrator = DatasetOrchestrator(cfg)

    start_time = time.time()
    results = orchestrator.run(
        start_index=args.start,
        num_samples=cfg["pipeline"]["num_samples"],
    )
    elapsed = time.time() - start_time

    generated = sum(1 for r in results if r.get("status") == "generated")
    skipped = sum(1 for r in results if r.get("status") == "skipped")

    print(f"\n{'=' * 60}")
    print("Generation Complete!")
    print(f"{'=' * 60}")
    print(f"  Generated: {generated}")
    print(f"  Skipped (already exists): {skipped}")
    print(f"  Total time: {elapsed:.2f}s")
    print(f"  Throughput: {len(results) / elapsed:.2f} samples/sec")
    print(f"\nOutputs saved to: {cfg['pipeline']['output_dir']}/")
    print(f"  Images: images/")
    print(f"  Annotations: annotations/")
    print(f"  Metadata: metadata/")

    readability_grades = {}
    for r in results:
        grade = r.get("readability_grade", "unknown")
        readability_grades[grade] = readability_grades.get(grade, 0) + 1

    if readability_grades:
        print(f"\nReadability Distribution:")
        for grade, count in sorted(readability_grades.items()):
            print(f"  {grade}: {count}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
