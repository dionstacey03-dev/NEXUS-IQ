import json

import httpx
import pytest

from nexus_iq.services.email import EmailDeliveryError, send_workspace_invitation


def test_resend_invitation_email_uses_safe_payload_and_idempotency_key() -> None:
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["headers"] = request.headers
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "email_123"})

    result = send_workspace_invitation(
        api_key="re_test_key",
        from_email="NEXUS IQ <team@example.com>",
        to_email="person@example.com",
        organization_name="<Team & Co>",
        role="analyst",
        invitation_url="https://app.example.com/?invite=secret-token",
        expires_at="2026-12-26T10:00:00+00:00",
        idempotency_key="workspace-invite/inv_123",
        transport=httpx.MockTransport(handler),
    )

    assert result == "email_123"
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"]["Authorization"] == "Bearer re_test_key"
    assert captured["headers"]["Idempotency-Key"] == "workspace-invite/inv_123"
    assert captured["payload"]["to"] == ["person@example.com"]
    assert "secret-token" in captured["payload"]["html"]
    assert "&lt;Team &amp; Co&gt;" in captured["payload"]["html"]
    assert "<Team & Co>" not in captured["payload"]["html"]
    assert "person@example.com" in captured["payload"]["text"]


def test_resend_delivery_errors_do_not_return_provider_response_body() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "secret provider detail"})

    with pytest.raises(EmailDeliveryError) as error:
        send_workspace_invitation(
            api_key="re_test_key",
            from_email="team@example.com",
            to_email="person@example.com",
            organization_name="Workspace",
            role="member",
            invitation_url="https://app.example.com/?invite=secret-token",
            expires_at="2026-12-26T10:00:00+00:00",
            idempotency_key="workspace-invite/inv_456",
            transport=httpx.MockTransport(handler),
        )

    assert "secret provider detail" not in str(error.value)


def test_resend_transport_failure_is_reported_as_safe_delivery_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("private network detail", request=request)

    with pytest.raises(EmailDeliveryError) as error:
        send_workspace_invitation(
            api_key="re_test_key",
            from_email="team@example.com",
            to_email="person@example.com",
            organization_name="Workspace",
            role="member",
            invitation_url="https://app.example.com/?invite=secret-token",
            expires_at="2026-12-26T10:00:00+00:00",
            idempotency_key="workspace-invite/inv_789",
            transport=httpx.MockTransport(handler),
        )

    assert "private network detail" not in str(error.value)
