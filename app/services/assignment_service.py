from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime, timezone, timedelta
import logging

from app.core.database import db
from app.core.utils import (
    now_utc, parse_datetime, to_iso_format, check_skills_coverage,
    calculate_years_since, is_on_shift, parse_date
)
from app.core.config import system_config

logger = logging.getLogger(__name__)


def find_eligible_agents(
    required_skills: List[str],
    check_time: Optional[datetime] = None,
    priority: str = "normal"
) -> List[Dict[str, Any]]:
    if check_time is None:
        check_time = now_utc()

    eligible = []
    for agent in db.agents.values():
        if not agent.get("active", False):
            continue

        shift = is_on_shift(agent["id"], check_time, db.shifts)
        if not shift:
            continue

        missing = check_skills_coverage(agent.get("skills", []), required_skills)
        if missing:
            continue

        seniority = calculate_years_since(agent.get("hire_date", "2026-01-01"))
        eligible.append({
            "agent": agent,
            "current_shift": shift,
            "load": agent.get("current_load", 0),
            "seniority": seniority
        })

    strategy = system_config.auto_assign_strategy
    if strategy == "seniority_first":
        eligible.sort(key=lambda x: (-x["seniority"], x["load"]))
    else:
        eligible.sort(key=lambda x: (x["load"], -x["seniority"]))

    return eligible


def auto_assign_ticket(ticket_data: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
    ticket_id = ticket_data["id"]
    required_skills = ticket_data.get("required_skills", [])
    priority = ticket_data.get("priority", "normal")

    eligible = find_eligible_agents(required_skills, priority=priority)

    ticket_data["previous_attempts"] = ticket_data.get("previous_attempts", 0) + 1

    if not eligible:
        try:
            created_at_str = ticket_data.get("created_at")
            if created_at_str:
                created_at = parse_datetime(created_at_str)
                waiting = (now_utc() - created_at).total_seconds() / 60
                if waiting >= system_config.pending_ticket_warning_minutes:
                    logger.warning(f"工单 {ticket_id} 等待分配超过 {system_config.pending_ticket_warning_minutes} 分钟 (已等待 {int(waiting)} 分钟)")
        except Exception as e:
            logger.warning(f"检查工单 {ticket_id} 等待时间失败: {e}")

        ticket_data["status"] = "pending"
        ticket_data["agent_id"] = None
        ticket_data["assigned_at"] = None

        history_item = {
            "timestamp": to_iso_format(now_utc()),
            "action": "assign_attempt",
            "user_id": user_id,
            "details": {
                "result": "no_available_agent",
                "required_skills": required_skills,
                "attempts": ticket_data["previous_attempts"]
            }
        }
        if "history" not in ticket_data:
            ticket_data["history"] = []
        ticket_data["history"].append(history_item)

        return {
            "success": False,
            "reason": "no_eligible_agents_on_shift",
            "required_skills": required_skills,
            "ticket": ticket_data
        }

    selected = eligible[0]["agent"]
    selected_shift = eligible[0]["current_shift"]

    old_load = selected.get("current_load", 0)
    selected["current_load"] = old_load + 1

    ticket_data["status"] = "assigned"
    ticket_data["agent_id"] = selected["id"]
    assigned_at = now_utc()
    ticket_data["assigned_at"] = to_iso_format(assigned_at)

    if "assignment_history" not in ticket_data:
        ticket_data["assignment_history"] = []
    ticket_data["assignment_history"].append({
        "agent_id": selected["id"],
        "agent_name": selected.get("name", ""),
        "assigned_at": ticket_data["assigned_at"],
        "previous_attempts": ticket_data["previous_attempts"] - 1,
        "reason": f"selected from {len(eligible)} eligible agents (load {old_load})"
    })

    history_item = {
        "timestamp": to_iso_format(now_utc()),
        "action": "auto_assign",
        "user_id": user_id,
        "details": {
            "agent_id": selected["id"],
            "agent_name": selected.get("name", ""),
            "old_load": old_load,
            "new_load": old_load + 1,
            "shift_id": selected_shift.get("id"),
            "eligible_count": len(eligible),
            "attempts": ticket_data["previous_attempts"]
        }
    }
    if "history" not in ticket_data:
        ticket_data["history"] = []
    ticket_data["history"].append(history_item)

    db.add_audit_log({
        "id": __import__("uuid").uuid4().__str__(),
        "timestamp": to_iso_format(now_utc()),
        "user_id": user_id,
        "action": "auto_assign",
        "resource_type": "ticket",
        "resource_id": ticket_id,
        "before": {"agent_id": None, "status": "pending"},
        "after": {"agent_id": selected["id"], "status": "assigned"},
        "details": {
            "eligible_count": len(eligible),
            "agent_load_before": old_load,
            "agent_load_after": old_load + 1
        }
    })

    return {
        "success": True,
        "agent_id": selected["id"],
        "agent_name": selected.get("name", ""),
        "ticket": ticket_data
    }


def retry_pending_tickets(user_id: Optional[str] = None) -> Dict[str, Any]:
    assigned_count = 0
    still_pending = []
    now = now_utc()

    for ticket in list(db.tickets.values()):
        if ticket.get("status") != "pending":
            continue

        try:
            created_at_str = ticket.get("created_at")
            if created_at_str:
                created_at = parse_datetime(created_at_str)
                waiting = (now - created_at).total_seconds() / 60
                if waiting >= system_config.pending_ticket_warning_minutes:
                    logger.warning(
                        f"工单 {ticket['id']} 等待分配超过 {system_config.pending_ticket_warning_minutes} 分钟 "
                        f"(已等待 {int(waiting)} 分钟，优先级: {ticket.get('priority', 'normal')})"
                    )
        except Exception as e:
            logger.warning(f"检查工单 {ticket.get('id')} 等待时间失败: {e}")

        result = auto_assign_ticket(ticket, user_id=user_id)
        if result["success"]:
            assigned_count += 1
        else:
            still_pending.append(ticket["id"])

    return {
        "assigned_count": assigned_count,
        "still_pending_count": len(still_pending),
        "still_pending_ids": still_pending
    }


def manual_assign_ticket(
    ticket_id: str,
    agent_id: str,
    user_id: Optional[str] = None
) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    ticket = db.tickets.get(ticket_id)
    if not ticket:
        return "工单不存在", None

    agent = db.agents.get(agent_id)
    if not agent:
        return "客服不存在", None

    if not agent.get("active", False):
        return "该客服已离职", None

    missing = check_skills_coverage(agent.get("skills", []), ticket.get("required_skills", []))
    if missing:
        return f"客服缺少技能: {', '.join(missing)}", None

    old_agent_id = ticket.get("agent_id")
    if old_agent_id and old_agent_id in db.agents:
        db.agents[old_agent_id]["current_load"] = max(
            0, db.agents[old_agent_id].get("current_load", 0) - 1
        )

    old_load = agent.get("current_load", 0)
    agent["current_load"] = old_load + 1

    before = {"agent_id": ticket.get("agent_id"), "status": ticket.get("status")}

    ticket["agent_id"] = agent_id
    ticket["status"] = "assigned"
    ticket["assigned_at"] = to_iso_format(now_utc())

    if "assignment_history" not in ticket:
        ticket["assignment_history"] = []
    ticket["assignment_history"].append({
        "agent_id": agent_id,
        "agent_name": agent.get("name", ""),
        "assigned_at": ticket["assigned_at"],
        "previous_attempts": ticket.get("previous_attempts", 0),
        "reason": "manual_assign"
    })

    ticket["history"].append({
        "timestamp": to_iso_format(now_utc()),
        "action": "manual_assign",
        "user_id": user_id,
        "details": {
            "from_agent_id": old_agent_id,
            "to_agent_id": agent_id,
            "to_agent_name": agent.get("name", "")
        }
    })

    db.add_audit_log({
        "id": __import__("uuid").uuid4().__str__(),
        "timestamp": to_iso_format(now_utc()),
        "user_id": user_id,
        "action": "manual_assign",
        "resource_type": "ticket",
        "resource_id": ticket_id,
        "before": before,
        "after": {"agent_id": agent_id, "status": "assigned"},
        "details": {}
    })

    return None, ticket
