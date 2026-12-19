from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from nexus_iq.core import security
from nexus_iq.core.config import Settings


class FakeSigningKey:
    def __init__(self, key: object) -> None:
        self.key = key


class FakeJwksClient:
    def __init__(self, key: object) -> None:
        self.key = key

    def get_signing_key_from_jwt(self, token: str) -> FakeSigningKey:
        return FakeSigningKey(self.key)


def test_valid_ed25519_token_returns_current_user(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    user_id = uuid4()
    token = jwt.encode(
        {"sub": str(user_id), "email": "analyst@example.com", "name": "Analyst", "emailVerified": True, "exp": 4102444800},
        private_key,
        algorithm="EdDSA",
    )
    monkeypatch.setattr(security, "get_settings", lambda: Settings(auth_jwks_url="https://auth.example.test/jwks"))
    monkeypatch.setattr(security, "get_jwks_client", lambda: FakeJwksClient(public_key))
    user = security.verify_access_token(token)
    assert user.id == user_id
    assert user.email == "analyst@example.com"
    assert user.email_verified is True


def test_expired_token_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = Ed25519PrivateKey.generate()
    token = jwt.encode({"sub": str(uuid4()), "exp": 1}, private_key, algorithm="EdDSA")
    monkeypatch.setattr(security, "get_settings", lambda: Settings(auth_jwks_url="https://auth.example.test/jwks"))
    monkeypatch.setattr(security, "get_jwks_client", lambda: FakeJwksClient(private_key.public_key()))
    with pytest.raises(Exception) as error:
        security.verify_access_token(token)
    assert getattr(error.value, "status_code", None) == 401


def test_missing_jwks_configuration_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(security, "get_settings", lambda: Settings(_env_file=None))
    with pytest.raises(Exception) as error:
        security.verify_access_token("anything")
    assert getattr(error.value, "status_code", None) == 503


def test_production_requires_issuer_and_audience(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: Settings(app_env="production", auth_jwks_url="https://auth.example.test/jwks"),
    )
    with pytest.raises(Exception) as error:
        security.verify_access_token("not-a-token")
    assert getattr(error.value, "status_code", None) == 503


def test_configured_issuer_and_audience_are_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = Ed25519PrivateKey.generate()
    user_id = uuid4()
    token = jwt.encode(
        {
            "sub": str(user_id),
            "iss": "https://auth.example.test",
            "aud": "nexus-iq-api",
            "exp": 4102444800,
        },
        private_key,
        algorithm="EdDSA",
    )
    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: Settings(
            app_env="production",
            auth_jwks_url="https://auth.example.test/jwks",
            auth_issuer="https://auth.example.test",
            auth_audience="nexus-iq-api",
        ),
    )
    monkeypatch.setattr(security, "get_jwks_client", lambda: FakeJwksClient(private_key.public_key()))
    assert security.verify_access_token(token).id == user_id

    wrong_audience = jwt.encode(
        {
            "sub": str(user_id),
            "iss": "https://auth.example.test",
            "aud": "another-service",
            "exp": 4102444800,
        },
        private_key,
        algorithm="EdDSA",
    )
    with pytest.raises(Exception) as error:
        security.verify_access_token(wrong_audience)
    assert getattr(error.value, "status_code", None) == 401


class UnavailableJwksClient:
    def get_signing_key_from_jwt(self, token: str) -> FakeSigningKey:
        from jwt.exceptions import PyJWKClientConnectionError

        raise PyJWKClientConnectionError("JWKS endpoint is temporarily unavailable")


def test_jwks_outage_returns_service_unavailable_not_invalid_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: Settings(auth_jwks_url="https://auth.example.test/jwks"),
    )
    monkeypatch.setattr(security, "get_jwks_client", lambda: UnavailableJwksClient())

    with pytest.raises(Exception) as error:
        security.verify_access_token("well-formed-but-key-service-is-down")

    assert getattr(error.value, "status_code", None) == 503
    assert getattr(error.value, "detail", None) == "Authentication key service is temporarily unavailable"


def test_jwks_client_uses_bounded_network_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_jwks_client(url: str, **kwargs: object) -> object:
        captured["url"] = url
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: Settings(auth_jwks_url="https://auth.example.test/jwks"),
    )
    monkeypatch.setattr(security, "PyJWKClient", fake_jwks_client)
    security.get_jwks_client.cache_clear()
    try:
        security.get_jwks_client()
        assert captured["url"] == "https://auth.example.test/jwks"
        assert captured["timeout"] == 5
    finally:
        security.get_jwks_client.cache_clear()



def test_missing_email_verified_claim_defaults_to_unverified() -> None:
    from nexus_iq.core.security import CurrentUser

    user = CurrentUser(id=uuid4(), email="invitee@example.com")
    assert user.email_verified is False
