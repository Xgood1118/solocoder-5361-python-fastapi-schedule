from fastapi import APIRouter, HTTPException, Header, Query
from typing import Optional

from app.core.database import db
from app.core.utils import now_utc, to_iso_format, parse_datetime, make_audit_log, is_valid_ticket_transition, TICKET_STATUS_TRANSITIONS
from app.services.assignment_service import auto_assign_ticket, manual_assign_ticket, retry_pending_tickets
from app.services.stats_service import get_tickets_by_status, get_pending_overdue
from app.core.config import system_config
from app.models.ticket import TicketCreate, TicketUpdate, TicketStatusUpdate, Ticket, TicketAssignmentDetail, TICKET_STATUSES, TICKET_PRIORITIES

router = APIRouter()


@router.post("/")
def create_ticket(
    body: TicketCreate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    ticket_id = db.generate_id("ticket")
    created_at = to_iso_format(now_utc())
    ticket = {
        "id": ticket_id,
        "title": body.title,
        "description": body.description,
        "required_skills": body.required_skills,
        "priority": body.priority,
        "metadata": body.metadata,
        "status": "pending",
        "agent_id": None,
        "history": [
            {
                "timestamp": created_at,
                "action": "create",
                "user_id": x_user_id,
                "details": {}
            }
        ],
        "created_at": created_at,
        "assigned_at": None,
        "resolved_at": None,
        "closed_at": None,
        "previous_attempts": 0
    }
    db.tickets[ticket_id] = ticket
    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="create",
        resource_type="ticket",
        resource_id=ticket_id,
        after=ticket
    ))
    return ticket


@router.get("/")
def list_tickets(
    status: Optional[str] = Query(default=None),
    agent_id: Optional[str] = Query(default=None)
):
    tickets = list(db.tickets.values())
    if status:
        tickets = [t for t in tickets if t.get("status") == status]
    if agent_id:
        tickets = [t for t in tickets if t.get("agent_id") == agent_id]
    return tickets


@router.get("/{ticket_id}")
def get_ticket(ticket_id: str):
    ticket = db.tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    return ticket


@router.patch("/{ticket_id}")
def update_ticket(
    ticket_id: str,
    body: TicketUpdate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    ticket = db.tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")

    before = dict(ticket)

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        ticket[key] = value

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="update",
        resource_type="ticket",
        resource_id=ticket_id,
        before=before,
        after=ticket
    ))
    return ticket


@router.delete("/{ticket_id}", status_code=204)
def delete_ticket(
    ticket_id: str,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    ticket = db.tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="delete",
        resource_type="ticket",
        resource_id=ticket_id,
        before=ticket
    ))
    del db.tickets[ticket_id]


@router.post("/auto-assign")
def auto_assign_new_ticket(
    body: TicketCreate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    ticket_id = db.generate_id("ticket")
    created_at = to_iso_format(now_utc())
    ticket = {
        "id": ticket_id,
        "title": body.title,
        "description": body.description,
        "required_skills": body.required_skills,
        "priority": body.priority,
        "metadata": body.metadata,
        "status": "pending",
        "agent_id": None,
        "history": [
            {
                "timestamp": created_at,
                "action": "create",
                "user_id": x_user_id,
                "details": {}
            }
        ],
        "created_at": created_at,
        "assigned_at": None,
        "resolved_at": None,
        "closed_at": None,
        "previous_attempts": 0
    }
    db.tickets[ticket_id] = ticket

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="create",
        resource_type="ticket",
        resource_id=ticket_id,
        after=ticket
    ))

    result = auto_assign_ticket(ticket, user_id=x_user_id)
    return result


@router.post("/auto-assign/retry", summary="重试分配所有 pending 工单")
def retry_all_pending_tickets(
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    result = retry_pending_tickets(user_id=x_user_id)
    return result


@router.patch("/{ticket_id}/status")
def update_ticket_status(
    ticket_id: str,
    body: TicketStatusUpdate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    ticket = db.tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")

    current_status = ticket["status"]
    target_status = body.status

    if not is_valid_ticket_transition(current_status, target_status):
        allowed = TICKET_STATUS_TRANSITIONS.get(current_status, [])
        raise HTTPException(
            status_code=422,
            detail={
                "message": f"不允许从 '{current_status}' 转换到 '{target_status}'",
                "current_status": current_status,
                "target_status": target_status,
                "allowed_transitions": allowed
            }
        )

    before = dict(ticket)
    current_agent_id = ticket.get("agent_id")

    if target_status == "assigned":
        new_agent_id = body.agent_id if body.agent_id else current_agent_id
        if not new_agent_id or new_agent_id not in db.agents:
            raise HTTPException(status_code=400, detail="工单未指定客服，无法设置为 assigned 状态")
        
        if current_status != "assigned":
            if current_agent_id and current_agent_id in db.agents and current_agent_id != new_agent_id:
                db.agents[current_agent_id]["current_load"] = max(0, db.agents[current_agent_id].get("current_load", 0) - 1)
            db.agents[new_agent_id]["current_load"] = db.agents[new_agent_id].get("current_load", 0) + 1
            ticket["agent_id"] = new_agent_id
            ticket["assigned_at"] = to_iso_format(now_utc())

    if target_status == "resolved":
        ticket["resolved_at"] = to_iso_format(now_utc())

    if target_status == "closed":
        ticket["closed_at"] = to_iso_format(now_utc())
        if current_agent_id and current_agent_id in db.agents and current_status != "closed":
            db.agents[current_agent_id]["current_load"] = max(0, db.agents[current_agent_id].get("current_load", 0) - 1)

    if target_status == "pending" and current_status == "assigned":
        if current_agent_id and current_agent_id in db.agents:
            db.agents[current_agent_id]["current_load"] = max(0, db.agents[current_agent_id].get("current_load", 0) - 1)
        ticket["assigned_at"] = None

    if target_status == "reopened":
        if current_agent_id and current_agent_id in db.agents and current_status == "closed":
            db.agents[current_agent_id]["current_load"] = db.agents[current_agent_id].get("current_load", 0) + 1
        ticket["closed_at"] = None
        ticket["resolved_at"] = None

    ticket["status"] = target_status

    history_item = {
        "timestamp": to_iso_format(now_utc()),
        "action": target_status,
        "user_id": x_user_id,
        "details": {"note": body.note} if body.note else {}
    }
    ticket["history"].append(history_item)

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="status_change",
        resource_type="ticket",
        resource_id=ticket_id,
        before=before,
        after=ticket,
        details={"from_status": current_status, "to_status": target_status, "note": body.note}
    ))
    return ticket


@router.get("/{ticket_id}/assignment")
def get_ticket_assignment(ticket_id: str):
    ticket = db.tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")

    current_agent_name = None
    if ticket.get("agent_id") and ticket["agent_id"] in db.agents:
        current_agent_name = db.agents[ticket["agent_id"]].get("name")

    pending_since = None
    if ticket["status"] == "pending":
        pending_since = ticket["created_at"]

    detail = {
        "ticket_id": ticket["id"],
        "ticket_title": ticket["title"],
        "status": ticket["status"],
        "current_agent_id": ticket.get("agent_id"),
        "current_agent_name": current_agent_name,
        "assigned_at": ticket.get("assigned_at"),
        "previous_attempts": ticket.get("previous_attempts", 0),
        "assignment_history": ticket.get("assignment_history", []),
        "created_at": ticket["created_at"],
        "pending_since": pending_since
    }
    return detail
