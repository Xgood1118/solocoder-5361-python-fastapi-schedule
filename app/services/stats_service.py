from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta, timezone
from collections import defaultdict

from app.core.database import db
from app.core.utils import parse_datetime, now_utc, parse_date


def compute_agent_workload(agent_id: str) -> Dict[str, Any]:
    agent = db.agents.get(agent_id)
    if not agent:
        raise ValueError(f"客服 {agent_id} 不存在")

    now = now_utc()
    seven_days_ago = now - timedelta(days=7)

    resolved_last_7d = []
    used_skills = set()
    total_resolve_minutes = 0.0

    for ticket in db.tickets.values():
        ticket_agent = ticket.get("agent_id")
        if ticket_agent != agent_id:
            continue

        if ticket.get("required_skills"):
            used_skills.update(ticket.get("required_skills", []))

        status = ticket.get("status")
        if status in ["resolved", "closed"]:
            resolved_at_str = ticket.get("resolved_at")
            if resolved_at_str:
                try:
                    resolved_at = parse_datetime(resolved_at_str)
                except (ValueError, TypeError):
                    continue
                if resolved_at >= seven_days_ago:
                    resolved_last_7d.append(ticket)

                    created_at_str = ticket.get("created_at")
                    if created_at_str:
                        try:
                            created_at = parse_datetime(created_at_str)
                            duration = (resolved_at - created_at).total_seconds() / 60
                            total_resolve_minutes += duration
                        except (ValueError, TypeError):
                            pass

    all_skills = agent.get("skills", [])
    if all_skills:
        covered = [s for s in all_skills if s in used_skills]
        skill_utilization = len(covered) / len(all_skills)
    else:
        skill_utilization = 0.0

    avg_minutes = total_resolve_minutes / len(resolved_last_7d) if resolved_last_7d else 0.0

    return {
        "agent_id": agent_id,
        "agent_name": agent.get("name", ""),
        "current_load": agent.get("current_load", 0),
        "tickets_last_7d": len(resolved_last_7d),
        "avg_resolve_minutes": round(avg_minutes, 1),
        "skill_utilization": round(skill_utilization, 2),
        "used_skills": sorted(list(used_skills)),
        "all_skills": all_skills,
        "active": agent.get("active", False),
        "hire_date": agent.get("hire_date")
    }


def compute_group_stats(group_id: str) -> Dict[str, Any]:
    group = db.groups.get(group_id)
    if not group:
        raise ValueError(f"组 {group_id} 不存在")

    today = now_utc().date()
    today_start = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
    today_end = today_start + timedelta(days=1)

    group_agents = [a for a in db.agents.values() if group_id in a.get("group_ids", [])]
    active_agents = [a for a in group_agents if a.get("active", False)]
    agent_ids = {a["id"] for a in group_agents}

    today_tickets = []
    resolved_tickets = []
    total_resolve_minutes = 0.0

    for ticket in db.tickets.values():
        try:
            created = parse_datetime(ticket["created_at"])
        except (KeyError, ValueError, TypeError):
            continue

        if today_start <= created < today_end:
            today_tickets.append(ticket)

        ticket_agent = ticket.get("agent_id")
        if ticket_agent not in agent_ids:
            continue

        if ticket.get("status") in ["resolved", "closed"] and ticket.get("resolved_at"):
            try:
                resolved = parse_datetime(ticket["resolved_at"])
            except (ValueError, TypeError):
                continue
            resolved_tickets.append(ticket)
            try:
                created_t = parse_datetime(ticket["created_at"])
                total_resolve_minutes += (resolved - created_t).total_seconds() / 60
            except (ValueError, TypeError):
                pass

    all_group_skills = defaultdict(int)
    for a in active_agents:
        for s in a.get("skills", []):
            all_group_skills[s] += 1

    total_active = len(active_agents)
    skill_coverage = {}
    if total_active > 0:
        for skill, count in all_group_skills.items():
            skill_coverage[skill] = round(count / total_active, 2)

    avg_minutes = total_resolve_minutes / len(resolved_tickets) if resolved_tickets else 0.0

    return {
        "group_id": group_id,
        "group_name": group.get("name", ""),
        "today_tickets": len(today_tickets),
        "avg_resolve_minutes": round(avg_minutes, 1),
        "skill_coverage": skill_coverage,
        "agent_count": len(group_agents),
        "active_agents": total_active
    }


def get_tickets_by_status(status: Optional[str] = None) -> List[Dict[str, Any]]:
    tickets = list(db.tickets.values())
    if status:
        tickets = [t for t in tickets if t.get("status") == status]
    tickets.sort(key=lambda t: t["created_at"], reverse=True)
    return tickets


def get_pending_overdue(warning_minutes: int = 30) -> List[Dict[str, Any]]:
    now = now_utc()
    overdue = []
    for ticket in db.tickets.values():
        if ticket.get("status") != "pending":
            continue
        try:
            created = parse_datetime(ticket["created_at"])
        except (KeyError, ValueError, TypeError):
            continue
        waiting = (now - created).total_seconds() / 60
        if waiting >= warning_minutes:
            overdue.append({
                "ticket_id": ticket["id"],
                "title": ticket.get("title", ""),
                "waiting_minutes": int(waiting),
                "created_at": ticket["created_at"],
                "required_skills": ticket.get("required_skills", []),
                "priority": ticket.get("priority", "normal")
            })
    overdue.sort(key=lambda x: -x["waiting_minutes"])
    return overdue
