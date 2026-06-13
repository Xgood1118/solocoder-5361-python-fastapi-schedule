from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


SHIFT_TYPES = ["morning", "afternoon", "evening", "overnight"]
SHIFT_STATUSES = ["scheduled", "confirmed", "swapping", "swapped", "completed"]


class ShiftBase(BaseModel):
    agent_id: str = Field(..., description="客服ID")
    start_time: datetime = Field(..., description="开始时间")
    end_time: datetime = Field(..., description="结束时间")
    type: Optional[str] = Field(default=None, description="班次类型：morning/afternoon/evening/overnight")
    notes: Optional[str] = Field(default=None, description="备注")
    required_skills: List[str] = Field(default_factory=list, description="需要的技能")


class ShiftCreate(ShiftBase):
    status: str = Field(default="scheduled", description="初始状态")


class ShiftUpdate(BaseModel):
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    type: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    required_skills: Optional[List[str]] = None
    agent_id: Optional[str] = None


class SwapInitiate(BaseModel):
    target_agent_id: str = Field(..., description="接班客服ID")


class SwapConfirm(BaseModel):
    user_id: str = Field(..., description="确认用户ID")


class SwapInfo(BaseModel):
    original_agent_id: str
    target_agent_id: str
    initiator_id: str
    original_confirmed: bool = False
    target_confirmed: bool = False
    created_at: str


class Shift(ShiftBase):
    id: str = Field(..., description="班次ID")
    status: str = Field(..., description="状态")
    swap_info: Optional[SwapInfo] = Field(default=None, description="调班信息")
    swapped_at: Optional[str] = Field(default=None, description="调班完成时间")
    created_by: Optional[str] = Field(default=None, description="创建人")

    class Config:
        from_attributes = True


class ConflictInfo(BaseModel):
    agent_id: str
    agent_name: str
    shift_a_id: str
    shift_a_start: str
    shift_a_end: str
    shift_b_id: str
    shift_b_start: str
    shift_b_end: str


class HandoverItem(BaseModel):
    previous_agent: str
    previous_shift_id: str
    previous_end: str
    next_agent: str
    next_shift_id: str
    next_start: str
    gap_minutes: int
    overlap_minutes: int
    risk: str = Field(..., description="normal/overlap/gap")
