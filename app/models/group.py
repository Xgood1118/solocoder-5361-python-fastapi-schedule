from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class GroupBase(BaseModel):
    name: str = Field(..., description="组名")
    description: Optional[str] = Field(default="", description="组描述")


class GroupCreate(GroupBase):
    pass


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class Group(GroupBase):
    id: str = Field(..., description="组ID")
    created_at: str = Field(..., description="创建时间")

    class Config:
        from_attributes = True


class GroupStats(BaseModel):
    group_id: str
    group_name: str
    today_tickets: int = Field(..., description="今日工单数")
    avg_resolve_minutes: float = Field(..., description="平均处理时长(分钟)")
    skill_coverage: Dict[str, float] = Field(..., description="各技能覆盖率")
    agent_count: int = Field(..., description="组内客服数")
    active_agents: int = Field(..., description="在职客服数")
