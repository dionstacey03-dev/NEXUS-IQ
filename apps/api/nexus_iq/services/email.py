import html
from typing import Any

import httpx


class EmailDeliveryError(RuntimeError):
    """Raised when a transactional email cannot be delivered by the provider."""


def send_workspace_invitation(
    *,
    api_key: str,
    from_email: str,
    to_email: str,
    organization_name: str,
    role: str,
    invitation_url: str,
    expires_at: str,
    idempotency_key: str,
    reply_to: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> str:
    safe_workspace = html.escape(organization_name)
    safe_recipient = html.escape(to_email)
    safe_role = html.escape(role.title())
    safe_url = html.escape(invitation_url, quote=True)
    safe_expiry = html.escape(expires_at)
    payload: dict[str, Any] = {
        "from": from_email,
        "to": [to_email],
        "subject": f"You're invited to join {organization_name} on NEXUS IQ",
        "html": (
            '<div style="font-family:Arial,sans-serif;max-width:560px;margin:auto;color:#172033">'
            '<h1 style="font-size:24px">You have a workspace invitation</h1>'
            f"<p>You have been invited to join <strong>{safe_workspace}</strong> "
            f"as a <strong>{safe_role}</strong>.</p>"
            f"<p>This invitation was sent to {safe_recipient}.</p>"
            f'<p><a href="{safe_url}" style="display:inline-block;padding:12px 20px;'
            'background:#202b46;color:#fff;text-decoration:none;border-radius:8px">'
            "Accept invitation</a></p>"
            f"<p>This invitation expires on {safe_expiry}.</p>"
            "<p>If you weren't expecting this invitation, you can ignore this email.</p>"
            "<p>NEXUS IQ</p></div>"
        ),
        "text": (
            f"You have been invited to join {organization_name} on NEXUS IQ as {role.title()}.\n"
            f"This invitation was sent to {to_email}.\n\n"
            f"Accept your invitation: {invitation_url}\n\n"
            f"This invitation expires on {expires_at}. If you weren't expecting this, ignore this email."
        ),
        "tags": [{"name": "category", "value": "workspace_invitation"}],
    }
    if reply_to:
        payload["reply_to"] = [reply_to]

    try:
        with httpx.Client(timeout=10.0, transport=transport) as client:
            response = client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": idempotency_key,
                    "User-Agent": "NEXUS-IQ/1.0",
                },
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
            email_id = body.get("id") if isinstance(body, dict) else None
            if not isinstance(email_id, str) or not email_id:
                raise EmailDeliveryError("The email provider returned an invalid response.")
            return email_id
    except EmailDeliveryError:
        raise
    except (httpx.HTTPError, ValueError, TypeError):
        raise EmailDeliveryError("The invitation email could not be sent.") from None
