from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from nexus_iq.api.dependencies import get_tenant_session
from nexus_iq.core.database import set_tenant_context
from nexus_iq.core.security import CurrentUser, get_current_user
from nexus_iq.services.entitlements import enforce_workspace_capacity

router = APIRouter(prefix="/organizations", tags=["automations"])

ActionConfig = Annotated[
    dict[str, Annotated[str, StringConstraints(max_length=2048)]],
    Field(max_length=2),
]


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    trigger_type: str = Field(default="manual", pattern="^(manual|lead_created|lead_status_changed)$")
    action_type: str = Field(pattern="^(create_audit_note|update_lead_status)$")
    action_config: ActionConfig = Field(default_factory=dict)


class WorkflowUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    action_config: ActionConfig | None = None


def _workspace(session: Session, user: CurrentUser, organization_id: UUID) -> str:
    member = session.execute(
        text("SELECT role FROM organization_members WHERE organization_id=:org AND auth_user_id=:user"),
        {"org": str(organization_id), "user": str(user.id)},
    ).mappings().first()
    if member is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
    return member["role"]


def _require_admin(role: str) -> None:
    if role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Only workspace owners and admins can manage or run automations")



def _validate_action(action_type: str, config: dict[str, str]) -> None:
    expected_keys = {"status"} if action_type == "update_lead_status" else {"note"}
    if set(config) != expected_keys:
        raise HTTPException(status_code=422, detail="Action configuration contains unsupported fields")
    if action_type == "update_lead_status" and config.get("status") not in {
        "new", "qualified", "contacted", "converted", "lost"
    }:
        raise HTTPException(status_code=422, detail="Action requires a valid lead status")
    if action_type == "create_audit_note" and not str(config.get("note", "")).strip():
        raise HTTPException(status_code=422, detail="Action requires a non-empty note")


def _serialize(row) -> dict:
    return dict(row)


@router.get("/{organization_id}/automations")
def list_workflows(
    organization_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _require_admin(_workspace(session, user, organization_id))
    rows = session.execute(text("""
        SELECT w.id, w.name, w.description, w.trigger_type, w.action_type,
               w.action_config, w.is_active, w.created_at,
               (SELECT COUNT(*) FROM automation_runs r WHERE r.workflow_id=w.id) AS run_count,
               (SELECT r.status FROM automation_runs r WHERE r.workflow_id=w.id
                ORDER BY r.started_at DESC LIMIT 1) AS last_run_status
        FROM automation_workflows w WHERE w.organization_id=:org
        ORDER BY w.created_at DESC
    """), {"org": str(organization_id)}).mappings().all()
    return {"data": [_serialize(row) for row in rows]}


@router.post("/{organization_id}/automations", status_code=status.HTTP_201_CREATED)
def create_workflow(
    organization_id: UUID,
    payload: WorkflowCreate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    role = _workspace(session, user, organization_id)
    _require_admin(role)
    enforce_workspace_capacity(session, str(organization_id), "automations")
    config = payload.action_config
    _validate_action(payload.action_type, config)
    row = session.execute(text("""
        INSERT INTO automation_workflows
          (organization_id,name,description,trigger_type,action_type,action_config,created_by_user_id)
        VALUES (:org,:name,:description,:trigger,:action,CAST(:config AS jsonb),:user)
        RETURNING id,name,description,trigger_type,action_type,action_config,is_active,created_at
    """), {"org": str(organization_id), "name": payload.name.strip(),
           "description": payload.description, "trigger": payload.trigger_type,
           "action": payload.action_type, "config": __import__("json").dumps(config),
           "user": str(user.id)}).mappings().one()
    session.commit()
    return _serialize(row)


@router.patch("/{organization_id}/automations/{workflow_id}")
def update_workflow(
    organization_id: UUID, workflow_id: UUID, payload: WorkflowUpdate,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    role = _workspace(session, user, organization_id)
    _require_admin(role)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    if "action_config" in changes:
        current = session.execute(text("SELECT action_type FROM automation_workflows WHERE id=:id AND organization_id=:org"),
                                  {"id": str(workflow_id), "org": str(organization_id)}).mappings().first()
        if current is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        config = changes["action_config"] or {}
        _validate_action(current["action_type"], config)
        import json
        changes["action_config"] = json.dumps(config)
    if "name" in changes and changes["name"] is not None:
        changes["name"] = changes["name"].strip()
    if "action_config" in changes:
        assignments = ", ".join("action_config=CAST(:action_config AS jsonb)" if key == "action_config" else f"{key}=:{key}" for key in changes)
    else:
        assignments = ", ".join(f"{key}=:{key}" for key in changes)
    row = session.execute(text(f"""
        UPDATE automation_workflows SET {assignments}, updated_at=now()
        WHERE id=:id AND organization_id=:org
        RETURNING id,name,description,trigger_type,action_type,action_config,is_active,created_at
    """), {**changes, "id": str(workflow_id), "org": str(organization_id)}).mappings().first()
    if row is None:
        session.rollback()
        raise HTTPException(status_code=404, detail="Workflow not found")
    session.commit()
    return _serialize(row)


@router.post("/{organization_id}/automations/{workflow_id}/run")
def run_workflow(
    organization_id: UUID, workflow_id: UUID,
    lead_id: UUID | None = Query(default=None),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    role = _workspace(session, user, organization_id)
    _require_admin(role)
    workflow = session.execute(text("""
        SELECT * FROM automation_workflows
        WHERE id=:id AND organization_id=:org
    """), {"id": str(workflow_id), "org": str(organization_id)}).mappings().first()
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")
    run_id = uuid4()
    result = {}
    try:
        if not workflow["is_active"]:
            raise HTTPException(status_code=409, detail="Activate this workflow before running it")
        config = workflow["action_config"]
        if workflow["action_type"] == "create_audit_note":
            note = str(config.get("note", "")).strip()
            session.execute(text("""
                INSERT INTO audit_logs (organization_id,actor_user_id,action,resource_type,metadata)
                VALUES (:org,:user,'automation.note.created','automation',jsonb_build_object('note',CAST(:note AS text),'workflow_id',CAST(:workflow AS text)))
            """), {"org": str(organization_id), "user": str(user.id), "note": note, "workflow": str(workflow_id)})
            result = {"message": "Audit note recorded"}
        elif workflow["action_type"] == "update_lead_status":
            if lead_id is None:
                raise HTTPException(status_code=422, detail="This action requires a lead_id")
            row = session.execute(text("""
                UPDATE leads SET status=:status,updated_at=now()
                WHERE id=:lead AND organization_id=:org
                RETURNING id,status
            """), {"status": config["status"], "lead": str(lead_id), "org": str(organization_id)}).mappings().first()
            if row is None:
                raise HTTPException(status_code=404, detail="Lead not found in this workspace")
            result = {"lead_id": str(row["id"]), "status": row["status"]}
        session.execute(text("""
            INSERT INTO automation_runs (id,organization_id,workflow_id,status,trigger_source,result,finished_at)
            VALUES (:id,:org,:workflow,'success','manual',CAST(:result AS jsonb),now())
        """), {"id": str(run_id), "org": str(organization_id), "workflow": str(workflow_id),
               "result": __import__("json").dumps(result)})
        session.commit()
        return {"id": str(run_id), "status": "success", "result": result}
    except HTTPException:
        session.rollback()
        raise
    except SQLAlchemyError:
        session.rollback()
        set_tenant_context(session, user_id=str(user.id), organization_id=str(organization_id))
        session.execute(text("""
            INSERT INTO automation_runs (id,organization_id,workflow_id,status,trigger_source,error_message,finished_at)
            VALUES (:id,:org,:workflow,'failed','manual','Workflow execution failed',now())
        """), {"id": str(run_id), "org": str(organization_id), "workflow": str(workflow_id)})
        session.commit()
        raise HTTPException(status_code=500, detail="Workflow execution failed") from None


@router.get("/{organization_id}/automation-runs")
def list_automation_runs(
    organization_id: UUID, limit: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> dict:
    _require_admin(_workspace(session, user, organization_id))
    rows = session.execute(text("""
        SELECT id,workflow_id,status,trigger_source,result,error_message,started_at,finished_at
        FROM automation_runs WHERE organization_id=:org
        ORDER BY started_at DESC LIMIT :limit
    """), {"org": str(organization_id), "limit": limit}).mappings().all()
    return {"data": [_serialize(row) for row in rows]}


@router.delete("/{organization_id}/automations/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(
    organization_id: UUID, workflow_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    session: Session = Depends(get_tenant_session),
) -> Response:
    role = _workspace(session, user, organization_id)
    _require_admin(role)
    result = session.execute(text("DELETE FROM automation_workflows WHERE id=:id AND organization_id=:org"),
                             {"id": str(workflow_id), "org": str(organization_id)})
    if result.rowcount == 0:
        session.rollback()
        raise HTTPException(status_code=404, detail="Workflow not found")
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
