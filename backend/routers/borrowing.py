from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import require_staff_or_admin
from backend.models import User
from backend.schemas import BorrowRequest, BorrowingRecordResponse, PaginatedBorrowings
from backend.services import borrowing_service

router = APIRouter(tags=["Borrowing & Returns"])


@router.post("/borrow", response_model=BorrowingRecordResponse, status_code=status.HTTP_201_CREATED)
def borrow_book(
    payload: BorrowRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff_or_admin),
):
    record = borrowing_service.borrow_book(db, payload.member_id, payload.book_id, current_user.id)
    return BorrowingRecordResponse(**record)


@router.post("/return/{borrowing_id}", response_model=BorrowingRecordResponse)
def return_book(
    borrowing_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff_or_admin),
):
    record = borrowing_service.return_book(db, borrowing_id)
    return BorrowingRecordResponse(**record)


@router.get("/borrowings", response_model=PaginatedBorrowings)
def list_borrowings(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status_filter: str | None = Query(None, alias="status"),
    member_id: int | None = Query(None, ge=1),
    book_id: int | None = Query(None, ge=1),
    search: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff_or_admin),
):
    total, items = borrowing_service.list_borrowings(
        db, skip, limit, status_filter, member_id, book_id, search
    )
    return PaginatedBorrowings(
        total=total,
        skip=skip,
        limit=limit,
        items=[BorrowingRecordResponse(**item) for item in items],
    )


@router.get("/borrowings/{borrowing_id}", response_model=BorrowingRecordResponse)
def get_borrowing(
    borrowing_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff_or_admin),
):
    record = borrowing_service.get_borrowing_or_404(db, borrowing_id)
    return BorrowingRecordResponse(**record)
