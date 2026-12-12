from __future__ import annotations

import json
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session


def dispatch_lead_event(
    session: Session,
    *,
    organization_id: UUID,
    user_id: UUID,
    event_type: str,
    lead_id: UUID,
    previous_status: str | None = None,
    current_status: str | None = None,
) -> int:
    """Execute active workflows matching a committed lead event inside the caller transaction."""
    workflows = session.execute(text("""
        SELECT id, action_type, action_config, trigger_config
        FROM automation_workflows
        WHERE organization_id=:org AND is_active=true AND trigger_type=:trigger
        ORDER BY created_at ASC
    """), {"org": str(organization_id), "trigger": event_type}).mappings().all()
    executed = 0
    for workflow in workflows:
        trigger_config = workflow["trigger_config"] or {}
        if trigger_config.get("status") and trigger_config["status"] != current_status:
            continue
        config = workflow["action_config"] or {}
        result: dict = {}
        run_id = uuid4()
        try:
            if workflow["action_type"] == "create_audit_note":
                session.execute(text("""
                    INSERT INTO audit_logs (organization_id,actor_user_id,action,resource_type,resource_id,metadata)
                    VALUES (:org,:user,'automation.note.created','lead',:lead,CAST(:metadata AS jsonb))
                """), {"org": str(organization_id), "user": str(user_id), "lead": str(lead_id),
                       "metadata": json.dumps({"note": config.get("note", ""), "workflow_id": str(workflow["id"])})})
                result = {"message": "Audit note recorded", "lead_id": str(lead_id)}
            elif workflow["action_type"] == "update_lead_status":
                row = session.execute(text("""
                    UPDATE leads SET status=:status,updated_at=now()
                    WHERE id=:lead AND organization_id=:org
                    RETURNING id,status
                """), {"status": config["status"], "lead": str(lead_id), "org": str(organization_id)}).mappings().first()
                if row is None:
                    raise ValueError("Lead not found")
                result = {"lead_id": str(row["id"]), "status": row["status"]}
            session.execute(text("""
                INSERT INTO automation_runs (id,organization_id,workflow_id,status,trigger_source,result,finished_at)
                VALUES (:id,:org,:workflow,'success',:source,CAST(:result AS jsonb),now())
            """), {"id": str(run_id), "org": str(organization_id), "workflow": str(workflow["id"]),
                   "source": event_type, "result": json.dumps(result)})
            executed += 1
        except (KeyError, ValueError):
            session.execute(text("""
                INSERT INTO automation_runs (id,organization_id,workflow_id,status,trigger_source,error_message,finished_at)
                VALUES (:id,:org,:workflow,'failed',:source,'Workflow action could not be completed',now())
            """), {"id": str(run_id), "org": str(organization_id), "workflow": str(workflow["id"]), "source": event_type})
    return executed
