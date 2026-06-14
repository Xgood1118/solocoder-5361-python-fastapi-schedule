from datetime import datetime, timezone, timedelta, date
from typing import Tuple, Optional, List, Dict, Any
import re
import uuid
from copy import deepcopy


def parse_iso_week(week_str: str) -> Tuple[date, date]:
    match = re.match(r"(\d{4})-W(\d{1,2})", week_str)
    if not match:
        raise ValueError(f"Invalid ISO week format: {week_str}")
    year, week = int(match.group(1)), int(match.group(2))
    start = date.fromisocalendar(year, week, 1)
    end = date.fromisocalendar(year, week, 7)
    return start, end


def parse_date(date_str: str) -> date:
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def parse_datetime(dt_str: str) -> datetime:
    if dt_str.endswith("Z"):
        dt_str = dt_str.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(dt_str)
    except ValueError:
        try:
            dt = datetime.strptime(dt_str, "%Y-%m-%d")
            dt = dt.replace(tzinfo=timezone.utc)
        except ValueError:
            try:
                dt = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M:%S")
                dt = dt.replace(tzinfo=timezone.utc)
            except ValueError:
                dt = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M")
                dt = dt.replace(tzinfo=timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def to_iso_format(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def is_on_shift(agent_id: str, check_time: datetime, shifts: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    for s in shifts.values():
        if s.get("agent_id") != agent_id:
            continue
        if s.get("status") not in ["scheduled", "confirmed", "swapping", "swapped"]:
            continue
        try:
            start = parse_datetime(s["start_time"])
            end = parse_datetime(s["end_time"])
        except (KeyError, ValueError):
            continue
        if start <= check_time <= end:
            return s
    return None


def has_time_overlap(start1: datetime, end1: datetime, start2: datetime, end2: datetime) -> bool:
    return start1 < end2 and start2 < end1


def check_agent_conflict(
    agent_id: str,
    new_start: datetime,
    new_end: datetime,
    shifts: Dict[str, Any],
    exclude_shift_id: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    for sid, s in shifts.items():
        if exclude_shift_id and sid == exclude_shift_id:
            continue
        if s.get("agent_id") != agent_id:
            continue
        if s.get("status") in ["completed"]:
            continue
        try:
            s_start = parse_datetime(s["start_time"])
            s_end = parse_datetime(s["end_time"])
        except (KeyError, ValueError):
            continue
        if has_time_overlap(new_start, new_end, s_start, s_end):
            return s
    return None


def check_skills_coverage(agent_skills: List[str], required_skills: List[str]) -> List[str]:
    return [s for s in required_skills if s not in agent_skills]


def validate_shift_time(start: datetime, end: datetime) -> Tuple[bool, Optional[str]]:
    if start.minute not in [0, 30]:
        return False, "班次开始时间必须是整点或半点（0分或30分）"
    if end.minute not in [0, 30]:
        return False, "班次结束时间必须是整点或半点（0分或30分）"
    duration_hours = (end - start).total_seconds() / 3600
    if duration_hours < 4:
        return False, f"班次时长不足4小时（当前{duration_hours:.1f}小时）"
    if duration_hours > 12:
        return False, f"班次时长超过12小时（当前{duration_hours:.1f}小时）"
    if start >= end:
        return False, "班次开始时间必须早于结束时间"
    return True, None


def determine_shift_type(start: datetime) -> str:
    hour = start.hour
    if 6 <= hour < 12:
        return "morning"
    elif 12 <= hour < 18:
        return "afternoon"
    elif 18 <= hour < 24:
        return "evening"
    else:
        return "overnight"


def calculate_years_since(hire_date_str: str, now: Optional[datetime] = None) -> float:
    if now is None:
        now = now_utc()
    try:
        hd = datetime.strptime(hire_date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return 0.0
    return (now - hd).days / 365.25


def generate_id(prefix: str, seq: int) -> str:
    return f"{prefix}{seq:04d}"


def make_audit_log(
    user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str],
    before: Optional[Any] = None,
    after: Optional[Any] = None,
    details: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    log: Dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "timestamp": to_iso_format(now_utc()),
        "user_id": user_id,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "before": deepcopy(before) if before is not None else None,
        "after": deepcopy(after) if after is not None else None,
        "details": details or {}
    }
    return log


TICKET_STATUS_TRANSITIONS: Dict[str, List[str]] = {
    "pending": ["assigned"],
    "assigned": ["in_progress", "pending"],
    "in_progress": ["resolved"],
    "resolved": ["closed", "reopened"],
    "closed": ["reopened"],
    "reopened": ["in_progress", "resolved"]
}


def is_valid_ticket_transition(current: str, target: str) -> bool:
    return target in TICKET_STATUS_TRANSITIONS.get(current, [])