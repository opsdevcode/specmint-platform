from __future__ import annotations

import importlib.util
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _scanner() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "scan_distribution_artifacts", REPO_ROOT / "scripts" / "scan_distribution_artifacts.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built_wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    outdir = tmp_path_factory.mktemp("wheel")
    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(outdir), str(REPO_ROOT)],
        check=True,
        capture_output=True,
    )
    wheels = list(outdir.glob("*.whl"))
    assert len(wheels) == 1
    return wheels[0]


@pytest.fixture(scope="module")
def built_sdist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    outdir = tmp_path_factory.mktemp("sdist")
    subprocess.run(
        [sys.executable, "-m", "build", "--sdist", "--outdir", str(outdir), str(REPO_ROOT)],
        check=True,
        capture_output=True,
    )
    sdists = list(outdir.glob("*.tar.gz"))
    assert len(sdists) == 1
    return sdists[0]


def test_built_wheel_contains_no_test_identity_material(built_wheel: Path) -> None:
    assert _scanner().scan_path(built_wheel) == []


def test_built_sdist_contains_no_test_identity_material(built_sdist: Path) -> None:
    assert _scanner().scan_path(built_sdist) == []


def test_built_sdist_ships_no_test_tree(built_sdist: Path) -> None:
    with tarfile.open(built_sdist) as archive:
        names = archive.getnames()
    assert not [name for name in names if "/tests/" in name]


def test_scanner_flags_planted_test_symbol(tmp_path: Path) -> None:
    planted = tmp_path / "planted.whl"
    with zipfile.ZipFile(planted, "w") as archive:
        archive.writestr(
            "opsdevcode_specmint/platform/authn.py",
            "class X:\n    allow_legacy_test_token: bool = True\n",
        )
    assert _scanner().scan_path(planted) == [
        "planted.whl:opsdevcode_specmint/platform/authn.py: test-only symbol "
        "allow_legacy_test_token"
    ]


def test_scanner_flags_fixture_credential_as_whole_token(tmp_path: Path) -> None:
    planted = tmp_path / "planted.whl"
    with zipfile.ZipFile(planted, "w") as archive:
        archive.writestr("pkg/mod.py", "bearer = 'test-token'\nunrelated = 'test-tokens-x'\n")
    findings = _scanner().scan_path(planted)
    assert findings == ["planted.whl:pkg/mod.py: fixture credential (sha256 4c5dc9b77089)"]
