from fastapi import APIRouter, HTTPException, Header, Query
from typing import List, Optional

from app.core.database import db
from app.core.utils import (
    now_utc, to_iso_format, parse_datetime,
    determine_shift_type, make_audit_log,
    check_agent_conflict, check_skills_coverage
)
from app.services.conflict_service import find_all_conflicts, validate_shift_create, compute_handover
from app.models.shift import ShiftCreate, ShiftUpdate, SwapInitiate, SwapConfirm, SHIFT_TYPES, SHIFT_STATUSES

router = APIRouter()


@router.post("/")
def create_shift(
    body: ShiftCreate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    start = parse_datetime(body.start_time.isoformat())
    end = parse_datetime(body.end_time.isoformat())

    ok, msg, detail = validate_shift_create(
        body.agent_id, start, end, body.required_skills
    )
    if not ok:
        if detail and "missing_skills" in detail:
            raise HTTPException(
                status_code=422,
                detail={"message": msg, "missing_skills": detail["missing_skills"]}
            )
        if detail and "id" in detail:
            raise HTTPException(status_code=409, detail=msg)
        raise HTTPException(status_code=400, detail=msg)

    shift_type = determine_shift_type(start)
    shift_id = db.generate_id("shift")

    shift = {
        "id": shift_id,
        "agent_id": body.agent_id,
        "start_time": to_iso_format(start),
        "end_time": to_iso_format(end),
        "type": shift_type,
        "status": body.status,
        "notes": body.notes,
        "required_skills": body.required_skills,
        "swap_info": None,
        "swapped_at": None,
        "created_by": x_user_id,
    }

    db.shifts[shift_id] = shift
    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="create",
        resource_type="shift",
        resource_id=shift_id,
        after=shift,
    ))

    return shift


@router.get("/")
def list_shifts(
    agent_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
):
    results = list(db.shifts.values())
    if agent_id:
        results = [s for s in results if s.get("agent_id") == agent_id]
    if status:
        results = [s for s in results if s.get("status") == status]
    return results


@router.get("/conflicts")
def list_conflicts():
    return find_all_conflicts()


@router.get("/handover")
def get_handover(date: str = Query(...)):
    return compute_handover(date)


@router.get("/{shift_id}")
def get_shift(shift_id: str):
    shift = db.shifts.get(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="班次不存在")
    return shift


@router.patch("/{shift_id}")
def update_shift(
    shift_id: str,
    body: ShiftUpdate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    shift = db.shifts.get(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="班次不存在")

    before = dict(shift)

    update_data = body.model_dump(exclude_unset=True)

    if "status" in update_data:
        if update_data["status"] not in SHIFT_STATUSES:
            raise HTTPException(status_code=422, detail=f"无效状态: {update_data['status']}")

    if "type" in update_data:
        if update_data["type"] not in SHIFT_TYPES:
            raise HTTPException(status_code=422, detail=f"无效班次类型: {update_data['type']}")

    new_start_str = update_data.get("start_time", shift["start_time"])
    new_end_str = update_data.get("end_time", shift["end_time"])

    if "start_time" in update_data or "end_time" in update_data:
        new_start = parse_datetime(
            new_start_str.isoformat() if hasattr(new_start_str, "isoformat") else str(new_start_str)
        )
        new_end = parse_datetime(
            new_end_str.isoformat() if hasattr(new_end_str, "isoformat") else str(new_end_str)
        )

        agent_id = update_data.get("agent_id", shift["agent_id"])
        required_skills = update_data.get("required_skills", shift.get("required_skills", []))

        ok, msg, detail = validate_shift_create(
            agent_id, new_start, new_end, required_skills, exclude_shift_id=shift_id
        )
        if not ok:
            if detail and "missing_skills" in detail:
                raise HTTPException(
                    status_code=422,
                    detail={"message": msg, "missing_skills": detail["missing_skills"]}
                )
            if detail and "id" in detail:
                raise HTTPException(status_code=409, detail=msg)
            raise HTTPException(status_code=400, detail=msg)

        update_data["start_time"] = to_iso_format(new_start)
        update_data["end_time"] = to_iso_format(new_end)

        if "start_time" in (body.model_dump(exclude_unset=True)):
            update_data["type"] = determine_shift_type(new_start)

    for key, value in update_data.items():
        shift[key] = value

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="update",
        resource_type="shift",
        resource_id=shift_id,
        before=before,
        after=shift,
    ))

    return shift


@router.delete("/{shift_id}", status_code=204)
def delete_shift(
    shift_id: str,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    shift = db.shifts.get(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="班次不存在")

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="delete",
        resource_type="shift",
        resource_id=shift_id,
        before=shift,
    ))

    del db.shifts[shift_id]


@router.post("/{shift_id}/swap")
def initiate_swap(
    shift_id: str,
    body: SwapInitiate,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id")
):
    shift = db.shifts.get(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="班次不存在")

    if shift["status"] not in ["scheduled", "confirmed"]:
        raise HTTPException(status_code=400, detail="当前班次状态不允许调班")

    target_agent = db.agents.get(body.target_agent_id)
    if not target_agent:
        raise HTTPException(status_code=404, detail="目标客服不存在")

    if not target_agent.get("active", False):
        raise HTTPException(status_code=400, detail="目标客服已离职，无法调班")

    start = parse_datetime(shift["start_time"])
    end = parse_datetime(shift["end_time"])

    conflict = check_agent_conflict(
        body.target_agent_id, start, end, db.shifts, exclude_shift_id=shift_id
    )
    if conflict:
        raise HTTPException(
            status_code=409,
            detail=f"目标客服时间冲突：班次 {conflict['id']}，"
                   f"时间 {conflict['start_time']} ~ {conflict['end_time']}"
        )

    required_skills = shift.get("required_skills", [])
    missing = check_skills_coverage(target_agent.get("skills", []), required_skills)
    if missing:
        raise HTTPException(
            status_code=422,
            detail={"message": f"目标客服缺少技能: {', '.join(missing)}", "missing_skills": missing}
        )

    before = dict(shift)

    shift["status"] = "swapping"
    shift["swap_info"] = {
        "original_agent_id": shift["agent_id"],
        "target_agent_id": body.target_agent_id,
        "initiator_id": x_user_id,
        "original_confirmed": False,
        "target_confirmed": False,
        "created_at": to_iso_format(now_utc()),
    }

    db.add_audit_log(make_audit_log(
        user_id=x_user_id,
        action="swap_initiate",
        resource_type="shift",
        resource_id=shift_id,
        before=before,
        after=shift,
    ))

    return shift


@router.post("/{shift_id}/swap/confirm")
def confirm_swap(
    shift_id: str,
    body: SwapConfirm,
):
    shift = db.shifts.get(shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="班次不存在")

    if shift["status"] != "swapping":
        raise HTTPException(status_code=400, detail="班次不在调班中")

    swap_info = shift.get("swap_info")
    if not swap_info:
        raise HTTPException(status_code=400, detail="无调班信息")

    before = dict(shift)

    if body.user_id == swap_info["original_agent_id"]:
        swap_info["original_confirmed"] = True
    elif body.user_id == swap_info["target_agent_id"]:
        swap_info["target_confirmed"] = True
    else:
        raise HTTPException(status_code=403, detail="无权确认此调班")

    if swap_info["original_confirmed"] and swap_info["target_confirmed"]:
        shift["status"] = "swapped"
        shift["swapped_at"] = to_iso_format(now_utc())
        shift["agent_id"] = swap_info["target_agent_id"]

    db.add_audit_log(make_audit_log(
        user_id=body.user_id,
        action="swap_confirm",
        resource_type="shift",
        resource_id=shift_id,
        before=before,
        after=shift,
    ))

    return shift

