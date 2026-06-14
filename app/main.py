from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.core.database import db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    db.load_seed()
    logger.info("系统启动完成，数据加载成功")
    yield


app = FastAPI(
    title="客服排班管理系统",
    description="客服组排班、工单分配、调班等核心功能",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.routers.shifts import router as shifts_router
from app.routers.tickets import router as tickets_router
from app.routers.agents import router as agents_router
from app.routers.groups import router as groups_router
from app.routers.schedule import router as schedule_router
from app.routers.audit import router as audit_router

app.include_router(shifts_router, prefix="/api/shifts", tags=["班次管理"])
app.include_router(tickets_router, prefix="/api/tickets", tags=["工单管理"])
app.include_router(agents_router, prefix="/api/agents", tags=["客服管理"])
app.include_router(groups_router, prefix="/api/groups", tags=["组管理"])
app.include_router(schedule_router, prefix="/api/schedule", tags=["排班视图"])
app.include_router(audit_router, prefix="/api", tags=["审计日志与配置"])
