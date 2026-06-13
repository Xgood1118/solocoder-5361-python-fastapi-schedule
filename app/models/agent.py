from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from datetime import date


class AgentBase(BaseModel):
    name: str = Field(..., description="客服姓名")
    email: str = Field(..., description="邮箱")
    skills: List[str] = Field(default_factory=list, description="技能标签列表")
    hire_date: date = Field(..., description="入职日期")
    active: bool = Field(default=True, description="是否在职")
    group_ids: List[str] = Field(default_factory=list, description="所属组ID列表")


class AgentCreate(AgentBase):
    pass


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    skills: Optional[List[str]] = None
    hire_date: Optional[date] = None
    active: Optional[bool] = None
    group_ids: Optional[List[str]] = None
    current_load: Optional[int] = None


class Agent(AgentBase):
    id: str = Field(..., description="客服ID")
    current_load: int = Field(default=0, description="当前手头工单数")

    class Config:
        from_attributes = True


class AgentWorkload(BaseModel):
    agent_id: str
    agent_name: str
    current_load: int = Field(..., description="当前在手工单数")
    tickets_last_7d: int = Field(..., description="过去7天处理工单数")
    avg_resolve_minutes: float = Field(..., description="平均处理时长(分钟)")
    skill_utilization: float = Field(..., description="技能利用率(0-1)")
    used_skills: List[str] = Field(default_factory=list)
    all_skills: List[str] = Field(default_factory=list)
