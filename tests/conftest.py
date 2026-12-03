from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from tests.identity_support import TestIdentityVerifier

from opsdevcode_specmint.main import app
from opsdevcode_specmint.platform import http
from opsdevcode_specmint.platform.service import PlatformService


@pytest.fixture(autouse=True)
def platform_test_service(monkeypatch: pytest.MonkeyPatch) -> Iterator[PlatformService]:
    service = PlatformService.in_memory(identity_verifier=TestIdentityVerifier())
    monkeypatch.setattr(http, "_SERVICE", service)
    yield service


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
