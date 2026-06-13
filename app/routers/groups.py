from fastapi import APIRouter, HTTPException, Header
from typing import Optional

from app.core.database import db
from app.core.utils import now_utc, to_iso_format, make_audit_log
from app.services.stats_service import compute_group_stats
from app.models.group import GroupCreate, GroupUpdate

router = APIRouter()


@router.post("/")
def create_group(
    body: GroupCreate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
):
    now = now_utc()
    group_id = db.generate_id("group")
    group = {
        "id": group_id,
        "name": body.name,
        "description": body.description,
        "created_at": to_iso_format(now),
    }
    db.groups[group_id] = group

    log = make_audit_log(
        user_id=x_user_id,
        action="create",
        resource_type="group",
        resource_id=group_id,
        after=group,
    )
    db.add_audit_log(log)

    return group


@router.get("/")
def list_groups():
    return list(db.groups.values())


@router.get("/{group_id}")
def get_group(group_id: str):
    group = db.groups.get(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="组不存在")
    return group


@router.patch("/{group_id}")
def update_group(
    group_id: str,
    body: GroupUpdate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
):
    group = db.groups.get(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="组不存在")

    before = dict(group)
    update_data = body.model_dump(exclude_none=True)
    for key, value in update_data.items():
        group[key] = value

    log = make_audit_log(
        user_id=x_user_id,
        action="update",
        resource_type="group",
        resource_id=group_id,
        before=before,
        after=group,
    )
    db.add_audit_log(log)

    return group


@router.delete("/{group_id}", status_code=204)
def delete_group(
    group_id: str,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
):
    group = db.groups.get(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="组不存在")

    before = dict(group)
    del db.groups[group_id]

    log = make_audit_log(
        user_id=x_user_id,
        action="delete",
        resource_type="group",
        resource_id=group_id,
        before=before,
    )
    db.add_audit_log(log)


@router.get("/{group_id}/agents")
def list_group_agents(group_id: str):
    group = db.groups.get(group_id)
    if not group:
        raise HTTPException(status_code=404, detail="组不存在")

    agents = [a for a in db.agents.values() if group_id in a.get("group_ids", [])]
    return agents


@router.get("/{group_id}/stats")
def get_group_stats(group_id: str):
    try:
        stats = compute_group_stats(group_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="组不存在")
    return stats
