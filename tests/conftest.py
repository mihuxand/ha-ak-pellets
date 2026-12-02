"""Shared pytest fixtures.

The integration package imports Home Assistant, which is not installed in the
lightweight test environment. Load the pure modules directly instead.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = PROJECT_ROOT / "custom_components" / "ak_pellets"

# Make the custom integration importable when pytest does not add the project
# root to sys.path (for example when running with pytest-homeassistant-custom-
# component).
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(scope="session")
def ak_modules() -> SimpleNamespace:
    """Load the integration's pure Python modules without Home Assistant."""
    package_name = "ak_pellets_under_test"
    package = types.ModuleType(package_name)
    package.__path__ = [str(PACKAGE_DIR)]
    sys.modules[package_name] = package

    modules: dict[str, types.ModuleType] = {}
    for name in ("const", "models", "api"):
        spec = importlib.util.spec_from_file_location(
            f"{package_name}.{name}", PACKAGE_DIR / f"{name}.py"
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        modules[name] = module

    return SimpleNamespace(**modules)
