from typing import Optional, List
from fastapi import APIRouter, Query, HTTPException, Header

from app.core.database import db
from app.core.utils import now_utc, to_iso_format, parse_datetime, make_audit_log
from app.core.config import system_config, SystemConfig
from app.models.audit import AuditLog, AuditLogQuery
from app.models.common import ConfigUpdate

router = APIRouter()


@router.get("/audit-logs")
def get_audit_logs(
    user_id: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    start_time: Optional[str] = Query(default=None),
    end_time: Optional[str] = Query(default=None),
    limit: int = Query(default=100),
    offset: int = Query(default=0),
):
    logs = db.audit_logs

    if user_id is not None:
        logs = [log for log in logs if log.get("user_id") == user_id]
    if resource_type is not None:
        logs = [log for log in logs if log.get("resource_type") == resource_type]
    if action is not None:
        logs = [log for log in logs if log.get("action") == action]
    if start_time is not None:
        st = parse_datetime(start_time)
        logs = [log for log in logs if parse_datetime(log["timestamp"]) >= st]
    if end_time is not None:
        et = parse_datetime(end_time)
        logs = [log for log in logs if parse_datetime(log["timestamp"]) <= et]

    return logs[offset:offset + limit]


@router.get("/config")
def get_config():
    return system_config.model_dump()


@router.post("/config")
def update_config(
    body: ConfigUpdate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
):
    before = system_config.model_dump()

    if body.auto_assign_strategy is not None and body.auto_assign_strategy not in ["load_first", "seniority_first"]:
        raise HTTPException(status_code=400, detail="auto_assign_strategy must be load_first or seniority_first")
    if body.shift_time_precision is not None and body.shift_time_precision not in [0, 30]:
        raise HTTPException(status_code=400, detail="shift_time_precision must be 0 or 30")

    update_data = body.model_dump(exclude_none=True)
    for field, value in update_data.items():
        setattr(system_config, field, value)

    after = system_config.model_dump()

    log = make_audit_log(
        user_id=x_user_id,
        action="update",
        resource_type="config",
        resource_id=None,
        before=before,
        after=after,
    )
    db.add_audit_log(log)

    return after
