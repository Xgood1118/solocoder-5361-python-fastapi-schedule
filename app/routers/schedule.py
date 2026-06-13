from datetime import datetime, timezone, timedelta
from collections import defaultdict
from fastapi import APIRouter, Query, HTTPException

from app.core.database import db
from app.core.utils import parse_iso_week, parse_datetime, parse_date
from app.services.conflict_service import get_shifts_in_range
from app.models.common import WeeklySchedule, MonthlySchedule

router = APIRouter()


@router.get("/weekly")
def get_weekly_schedule(week: str = Query(...)):
    try:
        start_date, end_date = parse_iso_week(week)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid ISO week format: {week}")

    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)

    shifts = get_shifts_in_range(start_dt, end_dt)

    shifts_by_date: dict[str, list] = defaultdict(list)
    for s in shifts:
        try:
            s_start = parse_datetime(s["start_time"])
        except (KeyError, ValueError):
            continue
        date_key = s_start.strftime("%Y-%m-%d")
        shifts_by_date[date_key].append(s)

    for date_key in shifts_by_date:
        shifts_by_date[date_key].sort(key=lambda x: x["start_time"])

    return WeeklySchedule(
        week=week,
        week_start=start_date.isoformat(),
        week_end=end_date.isoformat(),
        shifts_by_date=dict(shifts_by_date),
    )


@router.get("/monthly")
def get_monthly_schedule(year: int = Query(...), month: int = Query(...)):
    if month < 1 or month > 12:
        raise HTTPException(status_code=400, detail="month must be between 1 and 12")

    start_dt = datetime(year, month, 1, tzinfo=timezone.utc)
    if month == 12:
        end_dt = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end_dt = datetime(year, month + 1, 1, tzinfo=timezone.utc)

    shifts = get_shifts_in_range(start_dt, end_dt)

    shifts_by_date: dict[str, list] = defaultdict(list)
    for s in shifts:
        try:
            s_start = parse_datetime(s["start_time"])
        except (KeyError, ValueError):
            continue
        date_key = s_start.strftime("%Y-%m-%d")
        shifts_by_date[date_key].append(s)

    for date_key in shifts_by_date:
        shifts_by_date[date_key].sort(key=lambda x: x["start_time"])

    total_shifts = len(shifts)

    return MonthlySchedule(
        year=year,
        month=month,
        shifts_by_date=dict(shifts_by_date),
        total_shifts=total_shifts,
    )
