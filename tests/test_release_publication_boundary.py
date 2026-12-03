"""Release-path guard: no workflow may push a hosted image while GHCR publication is suspended."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = REPO_ROOT / ".github" / "workflows"

RELEASE_TRIGGERED_WORKFLOWS = frozenset({"release.yml"})
TAG_TRIGGERED_WORKFLOWS: frozenset[str] = frozenset()

ALLOWED_RELEASE_PATH_ACTIONS = frozenset(
    {
        "actions/checkout",
        "actions/setup-python",
        "anchore/sbom-action",
        "actions/attest-build-provenance",
    }
)

HOSTED_PUSH_PATTERNS: dict[str, re.Pattern[str]] = {
    "docker login to ghcr.io": re.compile(r"docker\s+login[^\n]*ghcr\.io", re.IGNORECASE),
    "docker push": re.compile(r"\bdocker\s+push\b", re.IGNORECASE),
    "ghcr.io image reference": re.compile(r"ghcr\.io/", re.IGNORECASE),
    "build-push-action": re.compile(r"build-push-action", re.IGNORECASE),
    "oci push tool": re.compile(r"\b(?:oras\s+push|crane\s+push|skopeo\s+copy)\b", re.IGNORECASE),
}
PACKAGES_WRITE = re.compile(r"packages\s*:\s*write", re.IGNORECASE)


def _strip_comments(text: str) -> str:
    kept = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#"):
            continue
        kept.append(re.sub(r"(?<!\S)#.*$", "", line))
    return "\n".join(kept)


def _packages_write_keys(node: Any) -> bool:
    if isinstance(node, dict):
        if node.get("packages") == "write":
            return True
        return any(_packages_write_keys(value) for value in node.values())
    if isinstance(node, list):
        return any(_packages_write_keys(value) for value in node)
    return False


def hosted_push_violations(name: str, text: str) -> list[str]:
    code = _strip_comments(text)
    found = [
        f"{name}: {label}"
        for label, pattern in HOSTED_PUSH_PATTERNS.items()
        if pattern.search(code)
    ]
    if PACKAGES_WRITE.search(code):
        found.append(f"{name}: packages: write permission")
    return found


def _triggers(doc: dict[str, Any]) -> dict[str, Any]:
    on = doc.get("on", doc.get(True))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {event: None for event in on}
    if isinstance(on, dict):
        return on
    return {}


def _is_release_or_tag_triggered(doc: dict[str, Any]) -> tuple[bool, bool]:
    triggers = _triggers(doc)
    push = triggers.get("push")
    tag_push = isinstance(push, dict) and "tags" in push
    return "release" in triggers, tag_push


def _load(path: Path) -> dict[str, Any]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(doc, dict), f"{path.name} must parse to a mapping"
    return doc


def _workflow_paths() -> list[Path]:
    return sorted(WORKFLOW_DIR.glob("*.yml"))


def _action_paths() -> list[Path]:
    return sorted((REPO_ROOT / ".github").glob("actions/**/action.y*ml"))


def _release_path_names() -> set[str]:
    names: set[str] = set()
    for path in _workflow_paths():
        release, tag = _is_release_or_tag_triggered(_load(path))
        if release or tag:
            names.add(path.name)
    return names


def _tag_path_names() -> set[str]:
    names: set[str] = set()
    for path in _workflow_paths():
        _, tag = _is_release_or_tag_triggered(_load(path))
        if tag:
            names.add(path.name)
    return names


def _reachable_from_release_path() -> set[str]:
    reached = set(_release_path_names())
    frontier = list(reached)
    while frontier:
        current = frontier.pop()
        doc = _load(WORKFLOW_DIR / current)
        for job in (doc.get("jobs") or {}).values():
            uses = job.get("uses", "") if isinstance(job, dict) else ""
            if uses.startswith("./.github/workflows/"):
                callee = uses.removeprefix("./.github/workflows/")
                if callee not in reached:
                    reached.add(callee)
                    frontier.append(callee)
    return reached


def _uses_strings(doc: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for job in (doc.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        if isinstance(job.get("uses"), str):
            found.append(job["uses"])
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("uses"), str):
                found.append(step["uses"])
    return found


@pytest.mark.parametrize("path", _workflow_paths() + _action_paths(), ids=lambda p: p.name)
def test_no_workflow_or_action_pushes_hosted_image(path: Path) -> None:
    assert hosted_push_violations(path.name, path.read_text(encoding="utf-8")) == []


def test_every_workflow_parses_as_yaml() -> None:
    for path in _workflow_paths():
        _load(path)


def test_release_triggered_workflows_are_reviewed_inventory() -> None:
    assert _release_path_names() == set(RELEASE_TRIGGERED_WORKFLOWS)
    assert _tag_path_names() == set(TAG_TRIGGERED_WORKFLOWS)


def test_release_reachable_workflows_have_no_hosted_push() -> None:
    for name in sorted(_reachable_from_release_path()):
        text = (WORKFLOW_DIR / name).read_text(encoding="utf-8")
        assert hosted_push_violations(name, text) == [], name


def test_release_path_uses_only_reviewed_external_actions() -> None:
    for name in sorted(_reachable_from_release_path()):
        for uses in _uses_strings(_load(WORKFLOW_DIR / name)):
            if uses.startswith("./"):
                continue
            action = uses.split("@", 1)[0]
            assert action in ALLOWED_RELEASE_PATH_ACTIONS, f"{name}: unreviewed action {uses}"


def test_release_path_grants_no_packages_write() -> None:
    for name in sorted(_reachable_from_release_path()):
        assert not _packages_write_keys(_load(WORKFLOW_DIR / name)), name


def test_detector_flags_a_hosted_release_publish() -> None:
    planted = """
name: Planted
on:
  release:
    types: [published]
permissions:
  packages: write
jobs:
  ghcr:
    steps:
      - run: echo "$TOKEN" | docker login ghcr.io -u x --password-stdin
      - run: docker push ghcr.io/opsdevcode/specmint:1.2.3-alpha.1
"""
    doc = yaml.safe_load(planted)
    release, _ = _is_release_or_tag_triggered(doc)
    assert release is True
    assert _packages_write_keys(doc) is True
    violations = hosted_push_violations("planted.yml", planted)
    assert any("docker login to ghcr.io" in v for v in violations)
    assert any("docker push" in v for v in violations)
    assert any("packages: write permission" in v for v in violations)


def test_detector_ignores_comments_and_python_artifact_publish() -> None:
    clean = """
name: Clean
on:
  release:
    types: [published]
permissions:
  contents: write
  id-token: write
jobs:
  artifacts:
    steps:
      # Never run docker push to ghcr.io from this workflow.
      - run: gh release upload "$TAG" dist/*
      - uses: anchore/sbom-action@66cbf4bc1f1c0d2edc94016e65bc221b6bb0ad6c
"""
    assert hosted_push_violations("clean.yml", clean) == []
