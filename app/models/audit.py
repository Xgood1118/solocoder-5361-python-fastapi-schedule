from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class AuditLog(BaseModel):
    id: str = Field(..., description="日志ID")
    timestamp: str = Field(..., description="操作时间")
    user_id: Optional[str] = Field(default=None, description="操作人ID")
    action: str = Field(..., description="操作类型：create/update/delete")
    resource_type: str = Field(..., description="资源类型：shift/ticket/agent/group/config")
    resource_id: Optional[str] = Field(default=None, description="资源ID")
    before: Optional[Any] = Field(default=None, description="变更前")
    after: Optional[Any] = Field(default=None, description="变更后")
    details: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        from_attributes = True


class AuditLogQuery(BaseModel):
    user_id: Optional[str] = None
    resource_type: Optional[str] = None
    action: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    limit: int = 100
    offset: int = 0
