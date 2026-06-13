from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from app.core.config import SystemConfig


class ConfigUpdate(BaseModel):
    min_shift_hours: Optional[int] = None
    max_shift_hours: Optional[int] = None
    offline_threshold_minutes: Optional[int] = None
    pending_ticket_warning_minutes: Optional[int] = None
    auto_assign_strategy: Optional[str] = None
    shift_time_precision: Optional[int] = None


class WeeklySchedule(BaseModel):
    week: str
    week_start: str
    week_end: str
    shifts_by_date: Dict[str, List[Any]]


class MonthlySchedule(BaseModel):
    year: int
    month: int
    shifts_by_date: Dict[str, List[Any]]
    total_shifts: int
