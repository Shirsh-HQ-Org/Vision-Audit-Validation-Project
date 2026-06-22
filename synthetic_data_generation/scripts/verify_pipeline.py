#!/usr/bin/env python3
"""
verify_pipeline.py
------------------
Quick verification that all pipeline modules are importable and properly linked.
Run this before generating samples to catch import errors early.

Usage:
    python scripts/verify_pipeline.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def check_imports():
    """Verify all pipeline modules can be imported."""
    errors = []
    warnings = []

    modules = [
        ("pipeline.content_generator", "ContentGenerator, ContentPackage"),
        ("pipeline.template_renderer", "TemplateRenderer"),
        ("pipeline.augmentation_engine", "AugmentationEngine"),
        ("pipeline.background_compositor", "BackgroundCompositor"),
        ("pipeline.orchestrator", "DatasetOrchestrator, SampleGenerator"),
        ("pipeline.diversity_sampler", "DiversitySampler"),
        ("pipeline.database_simulator", "DatabaseSimulator"),
        ("pipeline.validation_engine", "ValidationEngine"),
        ("pipeline.ground_truth_generator", "GroundTruthGenerator"),
        ("pipeline.readability_validator", "ReadabilityValidator"),
        ("pipeline.renderer_factory", "RendererFactory"),
    ]

    optional_modules = [
        ("pipeline.weasyprint_renderer", "WeasyPrintRenderer", "weasyprint"),
        ("pipeline.playwright_renderer", "PlaywrightRenderer", "playwright"),
        ("pipeline.blender_renderer", "BlenderRenderer", "blender (subprocess)"),
        ("pipeline.opencv_augmentations", "apply_realistic_pipeline", "cv2 (OpenCV)"),
    ]

    print("=" * 60)
    print("Pipeline Module Verification")
    print("=" * 60)
    print()

    print("Core Modules:")
    print("-" * 40)

    for module_name, classes in modules:
        try:
            module = __import__(module_name, fromlist=classes.split(", "))
            for cls_name in classes.split(", "):
                if not hasattr(module, cls_name.strip()):
                    errors.append(f"  {module_name}: Missing class {cls_name}")
                    print(f"  [FAIL] {module_name}.{cls_name}")
                else:
                    print(f"  [OK]   {module_name}.{cls_name}")
        except ImportError as e:
            errors.append(f"  {module_name}: {e}")
            print(f"  [FAIL] {module_name}: {e}")

    print()
    print("Optional Renderers:")
    print("-" * 40)

    for module_name, class_name, dep_name in optional_modules:
        try:
            module = __import__(module_name, fromlist=[class_name])
            if hasattr(module, class_name):
                print(f"  [OK]   {module_name}.{class_name}")
            else:
                warnings.append(f"  {module_name}: Missing class {class_name}")
                print(f"  [WARN] {module_name}: Missing {class_name}")
        except ImportError as e:
            warnings.append(f"  {module_name}: {e} (requires {dep_name})")
            print(f"  [SKIP] {module_name}: Requires {dep_name}")

    print()
    print("Dependencies:")
    print("-" * 40)

    deps = [
        ("PIL", "Pillow"),
        ("numpy", "numpy"),
        ("yaml", "PyYAML"),
    ]

    optional_deps = [
        ("weasyprint", "WeasyPrint"),
        ("playwright.sync_api", "Playwright"),
        ("cv2", "OpenCV (cv2)"),
    ]

    for import_name, pkg_name in deps:
        try:
            __import__(import_name)
            print(f"  [OK]   {pkg_name}")
        except ImportError:
            errors.append(f"  Missing required dependency: {pkg_name}")
            print(f"  [FAIL] {pkg_name} - REQUIRED")

    for import_name, pkg_name in optional_deps:
        try:
            __import__(import_name)
            print(f"  [OK]   {pkg_name}")
        except ImportError:
            print(f"  [SKIP] {pkg_name} (optional)")

    print()
    print("=" * 60)

    if errors:
        print("ERRORS FOUND:")
        for e in errors:
            print(f"  {e}")
        print()
        return False

    if warnings:
        print("WARNINGS (optional features unavailable):")
        for w in warnings:
            print(f"  {w}")
        print()

    print("Pipeline verification: PASSED")
    return True


def check_config():
    """Verify config file exists and is valid."""
    print()
    print("Configuration:")
    print("-" * 40)

    config_path = PROJECT_ROOT / "config" / "default.yaml"
    if not config_path.exists():
        print(f"  [FAIL] Config not found: {config_path}")
        return False

    try:
        import yaml

        with open(config_path) as f:
            cfg = yaml.safe_load(f)

        required_sections = ["pipeline", "rendering", "augmentation", "backgrounds"]
        for section in required_sections:
            if section in cfg:
                print(f"  [OK]   Config section: {section}")
            else:
                print(f"  [WARN] Missing config section: {section}")

        render_cfg = cfg.get("rendering", {})
        renderer = render_cfg.get("renderer", "pil")
        print(f"  [INFO] Active renderer: {renderer}")

        if render_cfg.get("backend_weights"):
            print(f"  [INFO] Backend weights configured for factory mode: {render_cfg.get('backend_weights')}")

        return True

    except Exception as e:
        print(f"  [FAIL] Config parse error: {e}")
        return False


def check_augmentation_safety():
    """Verify augmentation engine uses safe transforms."""
    print()
    print("Augmentation Safety Check:")
    print("-" * 40)

    try:
        aug_path = PROJECT_ROOT / "pipeline" / "augmentation_engine.py"
        content = aug_path.read_text()

        if "_safe_displacement_warp" in content:
            print("  [OK]   Safe displacement warp implemented")
        else:
            print("  [WARN] Safe displacement warp not found")

        if "MAX_COMPOUND_STAGES" in content:
            print("  [OK]   Compound stage limiting in place")
        else:
            print("  [WARN] Compound stage limiting not found")

        dangerous_patterns = ["Image.MESH", ".transform(img.size", "MESH"]
        for pattern in dangerous_patterns:
            if pattern in content and "# REMOVED" not in content:
                if pattern == "MESH":
                    continue
                print(f"  [WARN] Potentially dangerous pattern found: {pattern}")

        return True
    except Exception as e:
        print(f"  [FAIL] Could not check augmentation: {e}")
        return False


def main():
    print()
    print("Synthetic Document Pipeline Verification")
    print("=" * 60)
    print()

    imports_ok = check_imports()
    config_ok = check_config()
    aug_ok = check_augmentation_safety()

    print()
    print("=" * 60)
    if imports_ok and config_ok and aug_ok:
        print("All checks passed. Pipeline is ready.")
        return 0
    else:
        print("Some checks failed. Review errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
