from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


TICKET_STATUSES = ["pending", "assigned", "in_progress", "resolved", "closed", "reopened"]
TICKET_PRIORITIES = ["high", "normal", "low"]


class TicketHistoryItem(BaseModel):
    timestamp: str
    action: str
    user_id: Optional[str]
    details: Dict[str, Any] = Field(default_factory=dict)


class AssignmentRecord(BaseModel):
    agent_id: str
    agent_name: str
    assigned_at: str
    previous_attempts: int = 0
    reason: Optional[str] = None


class TicketBase(BaseModel):
    title: str = Field(..., description="工单标题")
    description: Optional[str] = Field(default=None, description="工单描述")
    required_skills: List[str] = Field(default_factory=list, description="需要的技能")
    priority: str = Field(default="normal", description="优先级：high/normal/low")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="自定义元数据")


class TicketCreate(TicketBase):
    pass


class TicketStatusUpdate(BaseModel):
    status: str = Field(..., description="目标状态")
    note: Optional[str] = Field(default=None, description="状态变更备注")
    agent_id: Optional[str] = Field(default=None, description="分配的客服ID（status=assigned 时使用）")


class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    required_skills: Optional[List[str]] = None
    priority: Optional[str] = None
    agent_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class Ticket(TicketBase):
    id: str = Field(..., description="工单ID")
    status: str = Field(..., description="状态")
    agent_id: Optional[str] = Field(default=None, description="分配的客服ID")
    history: List[TicketHistoryItem] = Field(default_factory=list)
    created_at: str = Field(..., description="创建时间")
    assigned_at: Optional[str] = Field(default=None, description="分配时间")
    resolved_at: Optional[str] = Field(default=None, description="解决时间")
    closed_at: Optional[str] = Field(default=None, description="关闭时间")
    previous_attempts: int = Field(default=0, description="尝试分配次数")

    class Config:
        from_attributes = True


class TicketAssignmentDetail(BaseModel):
    ticket_id: str
    ticket_title: str
    status: str
    current_agent_id: Optional[str]
    current_agent_name: Optional[str]
    assigned_at: Optional[str]
    previous_attempts: int
    assignment_history: List[AssignmentRecord]
    created_at: str
    pending_since: Optional[str]
