from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

from app.core.database import db
from app.core.utils import (
    parse_datetime, has_time_overlap, check_agent_conflict,
    parse_date, now_utc
)


def find_all_conflicts() -> List[Dict[str, Any]]:
    conflicts = []
    shift_list = list(db.shifts.values())
    seen_pairs = set()

    for i, s1 in enumerate(shift_list):
        if s1.get("status") == "completed":
            continue

        agent1 = s1.get("agent_id")
        try:
            s1_start = parse_datetime(s1["start_time"])
            s1_end = parse_datetime(s1["end_time"])
        except (KeyError, ValueError):
            continue

        for j, s2 in enumerate(shift_list):
            if i >= j:
                continue
            if s2.get("status") == "completed":
                continue

            agent2 = s2.get("agent_id")
            if agent1 != agent2:
                continue

            pair_key = tuple(sorted([s1["id"], s2["id"]]))
            if pair_key in seen_pairs:
                continue

            try:
                s2_start = parse_datetime(s2["start_time"])
                s2_end = parse_datetime(s2["end_time"])
            except (KeyError, ValueError):
                continue

            if has_time_overlap(s1_start, s1_end, s2_start, s2_end):
                seen_pairs.add(pair_key)
                agent_name = db.agents.get(agent1, {}).get("name", agent1)
                conflicts.append({
                    "agent_id": agent1,
                    "agent_name": agent_name,
                    "shift_a_id": s1["id"],
                    "shift_a_start": s1["start_time"],
                    "shift_a_end": s1["end_time"],
                    "shift_a_status": s1.get("status"),
                    "shift_b_id": s2["id"],
                    "shift_b_start": s2["start_time"],
                    "shift_b_end": s2["end_time"],
                    "shift_b_status": s2.get("status"),
                    "overlap_minutes": int(
                        (min(s1_end, s2_end) - max(s1_start, s2_start)).total_seconds() / 60
                    )
                })

    return conflicts


def find_conflicts_for_agent(agent_id: str) -> List[Dict[str, Any]]:
    return [c for c in find_all_conflicts() if c["agent_id"] == agent_id]


def compute_handover(target_date_str: str) -> Dict[str, Any]:
    target_date = parse_date(target_date_str)
    day_start = datetime.combine(target_date, datetime.min.time(), tzinfo=__import__("datetime").timezone.utc)
    day_end = day_start + timedelta(days=1)

    day_shifts = []
    for s in db.shifts.values():
        try:
            s_start = parse_datetime(s["start_time"])
            s_end = parse_datetime(s["end_time"])
        except (KeyError, ValueError):
            continue

        if s_end <= day_start or s_start >= day_end:
            continue

        agent = db.agents.get(s.get("agent_id", ""), {})
        day_shifts.append({
            "id": s["id"],
            "agent_id": s.get("agent_id"),
            "agent_name": agent.get("name", s.get("agent_id", "")),
            "start_time": s_start,
            "end_time": s_end,
            "start_str": s["start_time"],
            "end_str": s["end_time"],
            "status": s.get("status"),
            "required_skills": s.get("required_skills", [])
        })

    day_shifts.sort(key=lambda x: x["start_time"])

    handovers = []
    for i in range(len(day_shifts) - 1):
        prev = day_shifts[i]
        nxt = day_shifts[i + 1]

        gap_seconds = (nxt["start_time"] - prev["end_time"]).total_seconds()
        gap_minutes = int(gap_seconds / 60)
        overlap_minutes = 0

        if gap_seconds < 0:
            overlap_minutes = int(abs(gap_seconds) / 60)
            gap_minutes = 0

        if overlap_minutes > 0:
            risk = "overlap"
        elif gap_minutes > 60:
            risk = "gap"
        else:
            risk = "normal"

        handovers.append({
            "previous_agent": prev["agent_name"],
            "previous_agent_id": prev["agent_id"],
            "previous_shift_id": prev["id"],
            "previous_end": prev["end_str"],
            "next_agent": nxt["agent_name"],
            "next_agent_id": nxt["agent_id"],
            "next_shift_id": nxt["id"],
            "next_start": nxt["start_str"],
            "gap_minutes": gap_minutes,
            "overlap_minutes": overlap_minutes,
            "risk": risk
        })

    return {
        "date": target_date_str,
        "total_shifts": len(day_shifts),
        "shifts": [
            {k: v for k, v in s.items() if k not in ["start_time", "end_time"]}
            for s in day_shifts
        ],
        "handovers": handovers,
        "summary": {
            "overlap_count": sum(1 for h in handovers if h["risk"] == "overlap"),
            "long_gap_count": sum(1 for h in handovers if h["risk"] == "gap"),
            "normal_count": sum(1 for h in handovers if h["risk"] == "normal")
        }
    }


def validate_shift_create(
    agent_id: str,
    start: datetime,
    end: datetime,
    required_skills: List[str],
    exclude_shift_id: Optional[str] = None
) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    agent = db.agents.get(agent_id)
    if not agent:
        return False, f"客服 {agent_id} 不存在", None

    if not agent.get("active", False):
        return False, "该客服已离职，无法排班", None

    conflict = check_agent_conflict(agent_id, start, end, db.shifts, exclude_shift_id)
    if conflict:
        return False, (
            f"时间冲突：客服已有班次 {conflict['id']}，"
            f"时间 {conflict['start_time']} ~ {conflict['end_time']}"
        ), conflict

    from app.core.utils import check_skills_coverage, validate_shift_time
    missing = check_skills_coverage(agent.get("skills", []), required_skills)
    if missing:
        return False, f"客服缺少技能: {', '.join(missing)}", {"missing_skills": missing}

    ok, err = validate_shift_time(start, end)
    if not ok:
        return False, err, None

    return True, None, None


def get_shifts_in_range(start_date: datetime, end_date: datetime) -> List[Dict[str, Any]]:
    result = []
    for s in db.shifts.values():
        try:
            s_start = parse_datetime(s["start_time"])
            s_end = parse_datetime(s["end_time"])
        except (KeyError, ValueError):
            continue
        if s_end > start_date and s_start < end_date:
            result.append(s)
    result.sort(key=lambda x: x["start_time"])
    return result


def get_agent_schedule(
    agent_id: str,
    start_str: str,
    end_str: str
) -> List[Dict[str, Any]]:
    try:
        start = parse_datetime(start_str) if "T" in start_str else datetime.combine(
            parse_date(start_str), datetime.min.time(), tzinfo=__import__("datetime").timezone.utc
        )
        end = parse_datetime(end_str) if "T" in end_str else datetime.combine(
            parse_date(end_str), datetime.max.time().replace(microsecond=0), tzinfo=__import__("datetime").timezone.utc
        )
    except ValueError as e:
        raise ValueError(f"日期格式错误: {e}")

    shifts = get_shifts_in_range(start, end)
    return [s for s in shifts if s.get("agent_id") == agent_id]
