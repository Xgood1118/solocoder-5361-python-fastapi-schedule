from fastapi import APIRouter, HTTPException, Header, Query
from typing import Optional

from app.core.database import db
from app.core.utils import now_utc, to_iso_format, make_audit_log
from app.services.stats_service import compute_agent_workload
from app.services.conflict_service import get_agent_schedule
from app.models.agent import AgentCreate, AgentUpdate, Agent, AgentWorkload

router = APIRouter()


@router.post("/")
def create_agent(body: AgentCreate, x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    valid_group_ids = [gid for gid in body.group_ids if gid in db.groups]
    agent_id = db.generate_id("agent")
    agent = {
        "id": agent_id,
        "name": body.name,
        "email": body.email,
        "skills": body.skills,
        "hire_date": str(body.hire_date),
        "active": body.active,
        "group_ids": valid_group_ids,
        "current_load": 0,
    }
    db.agents[agent_id] = agent
    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="create",
        resource_type="agent",
        resource_id=agent_id,
        after=agent,
    ))
    return agent


@router.get("/")
def list_agents(
    active: Optional[bool] = Query(None),
    group_id: Optional[str] = Query(None),
    skill: Optional[str] = Query(None),
):
    agents = list(db.agents.values())
    if active is not None:
        agents = [a for a in agents if a.get("active") == active]
    if group_id is not None:
        agents = [a for a in agents if group_id in a.get("group_ids", [])]
    if skill is not None:
        agents = [a for a in agents if skill in a.get("skills", [])]
    return agents


@router.get("/{agent_id}")
def get_agent(agent_id: str):
    agent = db.agents.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="客服不存在")
    return agent


@router.patch("/{agent_id}")
def update_agent(agent_id: str, body: AgentUpdate, x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    agent = db.agents.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="客服不存在")
    before = dict(agent)
    update_data = body.model_dump(exclude_unset=True)
    if "hire_date" in update_data and update_data["hire_date"] is not None:
        update_data["hire_date"] = str(update_data["hire_date"])
    if "group_ids" in update_data and update_data["group_ids"] is not None:
        update_data["group_ids"] = [gid for gid in update_data["group_ids"] if gid in db.groups]
    agent.update(update_data)
    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="update",
        resource_type="agent",
        resource_id=agent_id,
        before=before,
        after=agent,
    ))
    return agent


@router.delete("/{agent_id}", status_code=204)
def delete_agent(agent_id: str, x_user_id: Optional[str] = Header(None, alias="X-User-Id")):
    agent = db.agents.get(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="客服不存在")
    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="delete",
        resource_type="agent",
        resource_id=agent_id,
        before=agent,
    ))
    del db.agents[agent_id]


@router.get("/{agent_id}/workload")
def get_agent_workload(agent_id: str):
    if agent_id not in db.agents:
        raise HTTPException(status_code=404, detail="客服不存在")
    try:
        return compute_agent_workload(agent_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="客服不存在")


@router.get("/{agent_id}/schedule")
def agent_schedule(
    agent_id: str,
    start: str = Query(...),
    end: str = Query(...),
):
    if agent_id not in db.agents:
        raise HTTPException(status_code=404, detail="客服不存在")
    try:
        return get_agent_schedule(agent_id, start, end)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
