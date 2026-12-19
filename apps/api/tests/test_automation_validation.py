import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from nexus_iq.api.routes.automations import WorkflowCreate, _require_admin, _validate_action


def test_automation_management_requires_owner_or_admin() -> None:
    _require_admin("owner")
    _require_admin("admin")
    with pytest.raises(HTTPException) as error:
        _require_admin("member")
    assert error.value.status_code == 403


def test_audit_note_workflow_requires_non_empty_note() -> None:
    _validate_action("create_audit_note", {"note": "Review"})
    with pytest.raises(HTTPException) as error:
        _validate_action("create_audit_note", {"note": " "})
    assert error.value.status_code == 422


def test_lead_status_workflow_requires_valid_status() -> None:
    _validate_action("update_lead_status", {"status": "qualified"})
    with pytest.raises(HTTPException) as error:
        _validate_action("update_lead_status", {"status": "admin"})
    assert error.value.status_code == 422


def test_automation_rejects_unsupported_trigger_and_action() -> None:
    with pytest.raises(ValidationError):
        WorkflowCreate(name="Bad trigger", trigger_type="schedule", action_type="create_audit_note")
    with pytest.raises(ValidationError):
        WorkflowCreate(name="Bad action", action_type="send_email")


def test_workflow_create_rejects_oversized_action_config_values() -> None:
    with pytest.raises(ValidationError):
        WorkflowCreate(
            name="Oversized note",
            action_type="create_audit_note",
            action_config={"note": "x" * 2049},
        )


def test_workflow_update_rejects_oversized_action_config_values() -> None:
    from nexus_iq.api.routes.automations import WorkflowUpdate

    with pytest.raises(ValidationError):
        WorkflowUpdate(action_config={"note": "x" * 2049})


def test_action_config_rejects_unrecognized_keys() -> None:
    with pytest.raises(HTTPException) as error:
        _validate_action("create_audit_note", {"note": "Review", "unexpected": "value"})
    assert error.value.status_code == 422
