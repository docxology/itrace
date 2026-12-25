"""Package-level / import-safety tests (ISC-2..6)."""

from __future__ import annotations

import importlib
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import itrace

ROOT = Path(__file__).resolve().parents[1]
OPTIONAL_IMPORT_MODULES = (
    "cv2",
    "mediapipe",
    "streamlit",
    "plotly",
    "matplotlib",
    "fastapi",
    "uvicorn",
)
OPTIONAL_DEPENDENCY_IMPORTS = {
    "opencv-python": "cv2",
    "mediapipe": "mediapipe",
    "streamlit": "streamlit",
    "plotly": "plotly",
    "matplotlib": "matplotlib",
    "fastapi": "fastapi",
    "uvicorn": "uvicorn",
}


def _dependency_name(requirement: str) -> str:
    for marker in ("[", "<", ">", "=", ";", "!", "~"):
        requirement = requirement.split(marker, 1)[0]
    return requirement.strip().lower()


def test_version_exported() -> None:
    assert isinstance(itrace.__version__, str)
    assert itrace.__version__.count(".") >= 2  # ISC-2


def test_public_api_present() -> None:
    for name in (
        "GazeStream",
        "Saccade",
        "PSO",
        "PhaseDetector",
        "config",
        "pipeline",
        "pupilseg",
        "benchmark",
        "experiments",
        "geometry",
        "validation",
        "BinocularGazeSample",
        "EyeGazeDiagnostic",
    ):
        assert hasattr(itrace, name), name  # ISC-2


def test_no_optional_deps_imported_at_module_load() -> None:
    # ISC-5/ISC-6: importing itrace must not pull in any hardware/dashboard dep.
    before = {name for name in OPTIONAL_IMPORT_MODULES if name in sys.modules}
    importlib.reload(itrace)
    after = {name for name in OPTIONAL_IMPORT_MODULES if name in sys.modules}
    assert after == before


def test_clean_process_import_does_not_load_optional_visual_or_hardware_deps() -> None:
    code = (
        "import sys, itrace\n"
        "for name in ('cv2','mediapipe','streamlit','plotly','matplotlib','fastapi','uvicorn'):\n"
        "    assert name not in sys.modules, name\n"
    )
    result = subprocess.run([sys.executable, "-c", code], check=False, text=True)
    assert result.returncode == 0


def test_live_module_import_does_not_load_web_or_capture_deps() -> None:
    code = (
        "import sys, itrace.live\n"
        "for name in ('cv2','mediapipe','streamlit','plotly','matplotlib','fastapi','uvicorn'):\n"
        "    assert name not in sys.modules, name\n"
    )
    result = subprocess.run([sys.executable, "-c", code], check=False, text=True)
    assert result.returncode == 0


def test_live_app_missing_web_extra_has_clear_message() -> None:
    from itrace import live

    if importlib.util.find_spec("fastapi") is not None:
        pytest.skip("Real missing-extra control runs in the core-only test environment")
    with pytest.raises(RuntimeError, match="uv sync --extra web"):
        live.create_app()


def test_py_typed_marker_present() -> None:
    # ISC-3
    marker = Path(itrace.__file__).parent / "py.typed"
    assert marker.exists()


def test_python_floor_is_consistent_across_metadata_docs_and_lock() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject["project"]
    assert project["requires-python"] == ">=3.12"
    assert "Programming Language :: Python :: 3.12" in project["classifiers"]
    assert "Programming Language :: Python :: 3.11" not in project["classifiers"]
    assert pyproject["tool"]["ruff"]["target-version"] == "py312"
    assert pyproject["tool"]["mypy"]["python_version"] == "3.12"

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "python-3.12" in readme
    development = (ROOT / "docs" / "DEVELOPMENT.md").read_text(encoding="utf-8")
    assert "Use Python 3.12 or later" in development
    isa = (ROOT / "docs" / "ISA.md").read_text(encoding="utf-8")
    assert "Python ≥3.12" in isa
    assert "Python 3.10-3.13" not in isa
    assert "Python 3.12-3.15" in isa
    releasing = (ROOT / "docs" / "RELEASING.md").read_text(encoding="utf-8")
    assert "Python 3.12-3.15" in releasing
    assert "Python 3.10-3.13" not in releasing
    todo = (ROOT / "docs" / "TODO.md").read_text(encoding="utf-8")
    assert 'requires-python = ">=3.11"' not in todo
    assert 'requires-python = ">=3.12"' in todo
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert '"3.12"' in workflow
    assert '"3.11"' not in workflow
    assert '"3.10"' not in workflow

    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    assert lock["requires-python"] == project["requires-python"]
    locked = next(package for package in lock["package"] if package["name"] == "itrace")
    locked_specs = {
        entry["name"]: entry.get("specifier") for entry in locked["metadata"]["requires-dist"]
    }
    checked = {"numpy", "scipy", "pandas", "typer", "mypy", "ruff"}
    declared: dict[str, str] = {}
    requirements = list(project["dependencies"])
    for group in project["optional-dependencies"].values():
        requirements.extend(group)
    for requirement in requirements:
        name = _dependency_name(requirement)
        if name in checked:
            declared[name] = requirement[len(name) :]
    assert set(declared) == checked
    for name, specifier in declared.items():
        assert locked_specs[name] == specifier


def test_httpx2_is_dev_only_test_client_dependency() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extras = pyproject["project"]["optional-dependencies"]
    assert all("httpx2" not in dependency for dependency in extras["web"])
    assert all("httpx2" not in dependency for dependency in extras["all"])
    assert any("httpx2" in dependency for dependency in extras["dev"])


def test_optional_dependency_import_safety_denylist_tracks_runtime_extras() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    extras = pyproject["project"]["optional-dependencies"]
    runtime_extra_names = set(extras) - {"all", "dev"}
    unknown: list[str] = []
    modules: set[str] = set()
    for extra_name in sorted(runtime_extra_names):
        for requirement in extras[extra_name]:
            dependency = _dependency_name(requirement)
            module = OPTIONAL_DEPENDENCY_IMPORTS.get(dependency)
            if module is None:
                unknown.append(f"{extra_name}:{dependency}")
            else:
                modules.add(module)

    assert unknown == []
    assert modules <= set(OPTIONAL_IMPORT_MODULES)
