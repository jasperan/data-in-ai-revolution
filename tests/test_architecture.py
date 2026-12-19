"""Architecture checks: the core install stays light; lab dependencies stay opt-in."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "data_in_ai_revolution"

# The terminal lab must install without the notebook/animation stack. Everything heavier lives
# in the opt-in `labs` extra and is imported only by notebooks and scripts, never by the package.
# Adding a dependency to the core install is a deliberate decision: extend this set with it.
CORE_DEPENDENCIES = {"textual", "rich"}


def _requirement_name(requirement: str) -> str:
    name = re.split(r"[\s;<>=!~\[(]", requirement.strip(), maxsplit=1)[0]
    return name.lower().replace("_", "-")


def _imported_top_level_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


def test_core_install_declares_only_core_dependencies():
    tomllib = pytest.importorskip("tomllib")  # stdlib from Python 3.11
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    core = {_requirement_name(requirement) for requirement in project["dependencies"]}
    labs = {_requirement_name(requirement) for requirement in project["optional-dependencies"]["labs"]}

    assert core <= CORE_DEPENDENCIES, (
        f"{sorted(core - CORE_DEPENDENCIES)} would be installed by a plain install; "
        "put notebook/lab packages in the `labs` extra"
    )
    assert labs, "the opt-in `labs` extra must exist and list the notebook packages"
    assert not core & labs, f"{sorted(core & labs)} are listed in both the core install and the labs extra"


def test_package_imports_only_core_dependencies():
    allowed = set(sys.stdlib_module_names) | CORE_DEPENDENCIES | {"data_in_ai_revolution"}
    # Top-level modules only: the bundled lab scripts under assets/ import torch and friends by design.
    offenders = {
        path.name: sorted(_imported_top_level_modules(path) - allowed)
        for path in sorted(PACKAGE.glob("*.py"))
        if _imported_top_level_modules(path) - allowed
    }

    assert not offenders, f"modules outside the core install are imported by the package: {offenders}"
