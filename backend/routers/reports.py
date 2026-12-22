from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import require_staff_or_admin
from backend.models import User
from backend.schemas import (
    ActiveMember,
    DashboardStats,
    MonthlyStatistic,
    OverdueRecord,
    PopularBook,
)
from backend.services import report_service

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/dashboard", response_model=DashboardStats)
def dashboard_stats(
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    return DashboardStats(**report_service.get_dashboard_stats(db))


@router.get("/overdue", response_model=list[OverdueRecord])
def overdue_report(
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    return [OverdueRecord(**row) for row in report_service.get_overdue_records(db)]


@router.get("/popular-books", response_model=list[PopularBook])
def popular_books_report(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    return [PopularBook(**row) for row in report_service.get_popular_books(db, limit)]


@router.get("/active-members", response_model=list[ActiveMember])
def active_members_report(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    return [ActiveMember(**row) for row in report_service.get_active_members(db, limit)]


@router.get("/monthly-statistics", response_model=list[MonthlyStatistic])
def monthly_statistics_report(
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    return [MonthlyStatistic(**row) for row in report_service.get_monthly_statistics(db)]
