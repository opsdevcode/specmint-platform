"""Test-only identity verifier. Not part of the distributable package."""

from __future__ import annotations

from opsdevcode_specmint.platform.authn import FixtureIdentityProvider
from opsdevcode_specmint.platform.identity import CallerIdentity, parse_caller

_TEST_SECRET = b"specmint-unit-test-fixture-secret"
_LEGACY_TEST_BEARER = "test-token"


class TestIdentityVerifier:
    def __init__(self, *, allow_self_approve: bool = True) -> None:
        self.allow_self_approve = allow_self_approve
        self._fixture = FixtureIdentityProvider.for_local_dev(
            secret=_TEST_SECRET,
            allow_self_approve=allow_self_approve,
        )

    def verify_bearer(self, token: str) -> CallerIdentity:
        if token.strip() == _LEGACY_TEST_BEARER:
            return parse_caller(
                {
                    "tenant": "acme",
                    "organization": "acme",
                    "subject": "tester",
                    "roles": ["owner"],
                }
            )
        return self._fixture.verify_bearer(token)

    def issue_token(self, caller: CallerIdentity, *, ttl_seconds: int = 3600) -> str:
        return self._fixture.issue_token(caller, ttl_seconds=ttl_seconds)
