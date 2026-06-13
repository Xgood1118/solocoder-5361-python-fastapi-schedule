import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from pathlib import Path


DATA_DIR = Path(__file__).parent.parent.parent / "data"
SEED_FILE = DATA_DIR / "seed.json"


DEFAULT_SEED = {
    "groups": [
        {
            "id": "g001",
            "name": "客服一组",
            "description": "负责常规在线和电话咨询",
            "created_at": "2026-01-01T00:00:00+00:00"
        },
        {
            "id": "g002",
            "name": "客服二组",
            "description": "负责退款和投诉处理",
            "created_at": "2026-01-01T00:00:00+00:00"
        },
        {
            "id": "g003",
            "name": "VIP组",
            "description": "专责VIP客户服务",
            "created_at": "2026-01-01T00:00:00+00:00"
        }
    ],
    "agents": [
        {
            "id": "a001",
            "name": "张伟",
            "email": "agent001@example.com",
            "skills": ["英文", "在线"],
            "hire_date": "2022-12-18",
            "current_load": 2,
            "active": True,
            "group_ids": ["g001", "g002"]
        },
        {
            "id": "a002",
            "name": "李娜",
            "email": "agent002@example.com",
            "skills": ["退款", "电话"],
            "hire_date": "2022-02-18",
            "current_load": 2,
            "active": True,
            "group_ids": ["g002"]
        },
        {
            "id": "a003",
            "name": "王芳",
            "email": "agent003@example.com",
            "skills": ["VIP", "投诉处理", "在线"],
            "hire_date": "2023-04-21",
            "current_load": 3,
            "active": True,
            "group_ids": ["g003"]
        },
        {
            "id": "a004",
            "name": "刘强",
            "email": "agent004@example.com",
            "skills": ["投诉处理", "电话", "英文"],
            "hire_date": "2023-07-22",
            "current_load": 3,
            "active": True,
            "group_ids": ["g001"]
        },
        {
            "id": "a005",
            "name": "陈静",
            "email": "agent005@example.com",
            "skills": ["在线", "退款"],
            "hire_date": "2024-01-25",
            "current_load": 2,
            "active": True,
            "group_ids": ["g002", "g003"]
        },
        {
            "id": "a006",
            "name": "杨磊",
            "email": "agent006@example.com",
            "skills": ["电话", "VIP", "英文"],
            "hire_date": "2024-07-20",
            "current_load": 2,
            "active": True,
            "group_ids": ["g003"]
        },
        {
            "id": "a007",
            "name": "赵敏",
            "email": "agent007@example.com",
            "skills": ["在线", "VIP", "退款"],
            "hire_date": "2024-10-21",
            "current_load": 0,
            "active": True,
            "group_ids": ["g001"]
        },
        {
            "id": "a008",
            "name": "黄鹏",
            "email": "agent008@example.com",
            "skills": ["英文", "投诉处理"],
            "hire_date": "2025-12-18",
            "current_load": 3,
            "active": True,
            "group_ids": ["g002"]
        },
        {
            "id": "a009",
            "name": "周婷",
            "email": "agent009@example.com",
            "skills": ["电话", "在线", "投诉处理"],
            "hire_date": "2025-03-08",
            "current_load": 1,
            "active": True,
            "group_ids": ["g003", "g001"]
        },
        {
            "id": "a010",
            "name": "吴昊",
            "email": "agent010@example.com",
            "skills": ["VIP", "英文", "退款", "电话"],
            "hire_date": "2026-01-26",
            "current_load": 3,
            "active": True,
            "group_ids": ["g001"]
        }
    ],
    "shifts": [],
    "tickets": []
}


class InMemoryDB:
    def __init__(self):
        self.groups: Dict[str, Any] = {}
        self.agents: Dict[str, Any] = {}
        self.shifts: Dict[str, Any] = {}
        self.tickets: Dict[str, Any] = {}
        self.audit_logs: List[Any] = []
        self._next_ids = {
            "group": 4,
            "agent": 11,
            "shift": 16,
            "ticket": 9,
            "audit": 1
        }

    def load_seed(self):
        if not SEED_FILE.exists():
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(SEED_FILE, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_SEED, f, ensure_ascii=False, indent=2)
        
        with open(SEED_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        for g in data.get("groups", []):
            self.groups[g["id"]] = g
        
        for a in data.get("agents", []):
            self.agents[a["id"]] = a
        
        for s in data.get("shifts", []):
            self.shifts[s["id"]] = s
        
        for t in data.get("tickets", []):
            self.tickets[t["id"]] = t

    def generate_id(self, prefix: str) -> str:
        key = prefix.strip("s") if prefix in ["shifts", "tickets"] else prefix
        num = self._next_ids.get(key, 1)
        self._next_ids[key] = num + 1
        return f"{prefix[0]}{num:04d}"

    def add_audit_log(self, log: Any):
        self.audit_logs.append(log)


db = InMemoryDB()
