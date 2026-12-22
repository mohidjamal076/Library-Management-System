from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy import or_, update
from sqlalchemy.orm import Session, joinedload

from backend.config import settings
from backend.models import Book, BorrowingRecord, Member, utcnow_naive


def to_dict(record: BorrowingRecord) -> dict:
    now = utcnow_naive()
    current_status = record.borrowing_status
    if record.actual_return_date is None and record.due_date < now:
        current_status = "Overdue"

    return {
        "id": record.id,
        "member_id": record.member_id,
        "book_id": record.book_id,
        "staff_user_id": record.staff_user_id,
        "borrowing_date": record.borrowing_date,
        "due_date": record.due_date,
        "actual_return_date": record.actual_return_date,
        "fine_amount": record.fine_amount,
        "borrowing_status": current_status,
        "member_name": record.member.full_name if record.member else None,
        "book_title": record.book.title if record.book else None,
        "book_isbn": record.book.isbn if record.book else None,
        "staff_username": record.staff_user.username if record.staff_user else None,
    }


def load_record_with_relations(db: Session, borrowing_id: int) -> BorrowingRecord | None:
    return (
        db.query(BorrowingRecord)
        .options(
            joinedload(BorrowingRecord.member),
            joinedload(BorrowingRecord.book),
            joinedload(BorrowingRecord.staff_user),
        )
        .filter(BorrowingRecord.id == borrowing_id)
        .first()
    )


def sync_overdue_statuses(db: Session) -> int:
    now = utcnow_naive()
    result = db.execute(
        update(BorrowingRecord)
        .where(
            BorrowingRecord.actual_return_date.is_(None),
            BorrowingRecord.due_date < now,
            BorrowingRecord.borrowing_status != "Overdue",
        )
        .values(borrowing_status="Overdue")
    )
    if result.rowcount:
        db.commit()
    return result.rowcount or 0


def borrow_book(db: Session, member_id: int, book_id: int, staff_user_id: int) -> dict:
    member = db.query(Member).filter(Member.id == member_id).first()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Member with id {member_id} not found",
        )
    if member.membership_status != "Active":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot borrow books: member account is Inactive",
        )

    now = utcnow_naive()
    overdue_count = (
        db.query(BorrowingRecord)
        .filter(
            BorrowingRecord.member_id == member_id,
            BorrowingRecord.actual_return_date.is_(None),
            BorrowingRecord.due_date < now,
        )
        .count()
    )
    if overdue_count > 0:
        sync_overdue_statuses(db)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot borrow books: member has {overdue_count} unreturned overdue book(s)",
        )

    if not db.query(Book.id).filter(Book.id == book_id).first():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Book with id {book_id} not found",
        )

    # Decrement conditionally in SQL so concurrent requests can't over-issue copies.
    try:
        updated = db.execute(
            update(Book)
            .where(Book.id == book_id, Book.available_copies > 0)
            .values(available_copies=Book.available_copies - 1)
        )
        if updated.rowcount == 0:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No available copies of this book",
            )

        borrowed_at = utcnow_naive()
        record = BorrowingRecord(
            member_id=member_id,
            book_id=book_id,
            staff_user_id=staff_user_id,
            borrowing_date=borrowed_at,
            due_date=borrowed_at + timedelta(days=settings.BORROWING_PERIOD_DAYS),
            actual_return_date=None,
            fine_amount=0.0,
            borrowing_status="Borrowed",
        )
        db.add(record)
        db.commit()
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise

    loaded = load_record_with_relations(db, record.id)
    return to_dict(loaded)


def return_book(db: Session, borrowing_id: int) -> dict:
    record = db.query(BorrowingRecord).filter(BorrowingRecord.id == borrowing_id).first()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Borrowing record with id {borrowing_id} not found",
        )
    if record.actual_return_date is not None or record.borrowing_status == "Returned":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This borrowing record has already been returned",
        )

    returned_at = utcnow_naive()
    overdue_days = max(0, (returned_at.date() - record.due_date.date()).days)
    fine = round(overdue_days * settings.FINE_PER_OVERDUE_DAY, 2)

    # Guard against duplicate returns coming in at the same time.
    try:
        rec_update = db.execute(
            update(BorrowingRecord)
            .where(
                BorrowingRecord.id == borrowing_id,
                BorrowingRecord.actual_return_date.is_(None),
            )
            .values(
                actual_return_date=returned_at,
                fine_amount=fine,
                borrowing_status="Returned",
            )
        )
        if rec_update.rowcount == 0:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This borrowing record has already been returned",
            )

        book_update = db.execute(
            update(Book)
            .where(Book.id == record.book_id, Book.available_copies < Book.total_copies)
            .values(available_copies=Book.available_copies + 1)
        )
        if book_update.rowcount == 0:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot increment available_copies beyond total_copies",
            )

        db.commit()
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        raise

    db.expire_all()
    loaded = load_record_with_relations(db, borrowing_id)
    return to_dict(loaded)


def get_borrowing_or_404(db: Session, borrowing_id: int) -> dict:
    sync_overdue_statuses(db)
    record = load_record_with_relations(db, borrowing_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Borrowing record with id {borrowing_id} not found",
        )
    return to_dict(record)


def list_borrowings(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    status_filter: str | None = None,
    member_id: int | None = None,
    book_id: int | None = None,
    search: str | None = None,
):
    sync_overdue_statuses(db)
    query = (
        db.query(BorrowingRecord)
        .join(Member, BorrowingRecord.member_id == Member.id)
        .join(Book, BorrowingRecord.book_id == Book.id)
        .options(
            joinedload(BorrowingRecord.member),
            joinedload(BorrowingRecord.book),
            joinedload(BorrowingRecord.staff_user),
        )
    )

    if status_filter:
        query = query.filter(BorrowingRecord.borrowing_status == status_filter)
    if member_id is not None:
        query = query.filter(BorrowingRecord.member_id == member_id)
    if book_id is not None:
        query = query.filter(BorrowingRecord.book_id == book_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Member.full_name.ilike(pattern),
                Member.email.ilike(pattern),
                Book.title.ilike(pattern),
                Book.isbn.ilike(pattern),
            )
        )

    total = query.count()
    records = (
        query.order_by(BorrowingRecord.borrowing_date.desc(), BorrowingRecord.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return total, [to_dict(r) for r in records]
