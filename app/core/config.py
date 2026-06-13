from pydantic import BaseModel, Field
from typing import Optional


class SystemConfig(BaseModel):
    min_shift_hours: int = Field(default=4, description="班次最小时长（小时）")
    max_shift_hours: int = Field(default=12, description="班次最大时长（小时）")
    offline_threshold_minutes: int = Field(default=30, description="离线判定阈值（分钟）")
    pending_ticket_warning_minutes: int = Field(default=30, description="待分配工单警告阈值（分钟）")
    auto_assign_strategy: str = Field(default="load_first", description="自动分配策略：load_first / seniority_first")
    shift_time_precision: int = Field(default=30, description="班次时间精度（分钟），必须是 0 或 30")


system_config = SystemConfig()
