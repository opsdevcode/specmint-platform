#!/usr/bin/env python3
"""Scan built distributables for test-only authentication code and fixture credentials.

Accepts wheels, tar archives (for example `docker export` output), and directories.
Test-only symbol names are matched as substrings. Fixture credentials are matched as
whole tokens by SHA-256 digest, so the credential values are not stored in this file.
Reports the artifact member and finding kind only; it never prints matched content.
"""

from __future__ import annotations

import hashlib
import re
import sys
import tarfile
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

FORBIDDEN_SYMBOLS: tuple[str, ...] = (
    "allow_legacy_test_token",
    "FixtureIdentityProvider.for_tests",
    "specmint-fixture/test",
)

FORBIDDEN_CREDENTIAL_SHA256: frozenset[str] = frozenset(
    {
        "4c5dc9b7708905f77f5e5d16316b5dfb425e68cb326dcd55a860e90a7707031e",
        "2184ce476f44d4f170766036d3909aa506ad2b99fcf75c1caac59d1cbc3e9afc",
        "cd58afda7dcae7d826bb4601c43faa1841602ed75ead07fc582c8fd93f5cbb89",
        "5ed866bd693dccff2b6a18b8e1960000876a131802c91f0d4d9b87ce5652549e",
        "8d3203a8b7beed020a3ee13b3b31e894ec8962e2d8811d3964f3e72485d264ac",
        "9d0cbef76e5a99ce86d019c472dc3e4dad50d4495290856be760ef9ebd52ddce",
    }
)

_TOKEN = re.compile(rb"[A-Za-z0-9][A-Za-z0-9._/\-]{5,}")


def _iter_zip(path: Path) -> Iterator[tuple[str, bytes]]:
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if not info.is_dir():
                yield info.filename, archive.read(info)


def _iter_tar(path: Path) -> Iterator[tuple[str, bytes]]:
    with tarfile.open(path) as archive:
        for member in archive.getmembers():
            if not member.isfile():
                continue
            handle = archive.extractfile(member)
            if handle is not None:
                yield member.name, handle.read()


def _iter_dir(path: Path) -> Iterator[tuple[str, bytes]]:
    for item in sorted(path.rglob("*")):
        if item.is_file():
            yield item.relative_to(path).as_posix(), item.read_bytes()


def iter_members(path: Path) -> Iterator[tuple[str, bytes]]:
    if path.is_dir():
        yield from _iter_dir(path)
    elif zipfile.is_zipfile(path):
        yield from _iter_zip(path)
    elif tarfile.is_tarfile(path):
        yield from _iter_tar(path)
    else:
        raise ValueError(f"unsupported artifact type: {path}")


def _member_findings(name: str, content: bytes) -> list[str]:
    findings = [
        f"{name}: test-only symbol {symbol}"
        for symbol in FORBIDDEN_SYMBOLS
        if symbol.encode("utf-8") in content
    ]
    seen: set[str] = set()
    for match in _TOKEN.finditer(content):
        digest = hashlib.sha256(match.group(0)).hexdigest()
        if digest in FORBIDDEN_CREDENTIAL_SHA256 and digest not in seen:
            seen.add(digest)
            findings.append(f"{name}: fixture credential (sha256 {digest[:12]})")
    return findings


def scan_path(path: Path) -> list[str]:
    findings: list[str] = []
    for name, content in iter_members(path):
        findings.extend(f"{path.name}:{finding}" for finding in _member_findings(name, content))
    return findings


def scan_all(paths: Iterable[Path]) -> list[str]:
    findings: list[str] = []
    for path in paths:
        findings.extend(scan_path(path))
    return findings


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: scan_distribution_artifacts.py ARTIFACT...", file=sys.stderr)
        return 2
    findings = scan_all(Path(arg) for arg in argv)
    for finding in findings:
        print(finding)
    if findings:
        print(f"{len(findings)} forbidden finding(s)", file=sys.stderr)
        return 1
    print(f"no forbidden findings in {len(argv)} artifact(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
