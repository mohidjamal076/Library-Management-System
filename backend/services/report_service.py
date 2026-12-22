from sqlalchemy import case, func
from sqlalchemy.orm import Session, joinedload

from backend.config import settings
from backend.models import Book, BorrowingRecord, Member, utcnow_naive
from backend.services.borrowing_service import sync_overdue_statuses


def get_dashboard_stats(db: Session) -> dict:
    sync_overdue_statuses(db)
    now = utcnow_naive()

    total_books, total_copies, available_copies = db.query(
        func.count(Book.id),
        func.coalesce(func.sum(Book.total_copies), 0),
        func.coalesce(func.sum(Book.available_copies), 0),
    ).one()

    active_members = (
        db.query(func.count(Member.id))
        .filter(Member.membership_status == "Active")
        .scalar()
        or 0
    )
    currently_borrowed = (
        db.query(func.count(BorrowingRecord.id))
        .filter(BorrowingRecord.actual_return_date.is_(None))
        .scalar()
        or 0
    )
    overdue_books = (
        db.query(func.count(BorrowingRecord.id))
        .filter(
            BorrowingRecord.actual_return_date.is_(None),
            BorrowingRecord.due_date < now,
        )
        .scalar()
        or 0
    )
    total_fines = db.query(func.coalesce(func.sum(BorrowingRecord.fine_amount), 0.0)).scalar() or 0.0

    return {
        "total_books": int(total_books),
        "total_copies": int(total_copies),
        "available_copies": int(available_copies),
        "active_members": int(active_members),
        "currently_borrowed": int(currently_borrowed),
        "overdue_books": int(overdue_books),
        "total_fines_collected": round(float(total_fines), 2),
    }


def get_overdue_records(db: Session) -> list[dict]:
    sync_overdue_statuses(db)
    now = utcnow_naive()

    records = (
        db.query(BorrowingRecord)
        .options(joinedload(BorrowingRecord.member), joinedload(BorrowingRecord.book))
        .filter(
            BorrowingRecord.actual_return_date.is_(None),
            BorrowingRecord.due_date < now,
        )
        .order_by(BorrowingRecord.due_date.asc())
        .all()
    )

    result = []
    for rec in records:
        days_overdue = max(0, (now.date() - rec.due_date.date()).days)
        result.append({
            "borrowing_id": rec.id,
            "member_id": rec.member_id,
            "member_name": rec.member.full_name,
            "member_email": rec.member.email,
            "book_id": rec.book_id,
            "book_title": rec.book.title,
            "book_isbn": rec.book.isbn,
            "borrowing_date": rec.borrowing_date,
            "due_date": rec.due_date,
            "days_overdue": days_overdue,
            "estimated_fine": round(days_overdue * settings.FINE_PER_OVERDUE_DAY, 2),
        })
    return result


def get_popular_books(db: Session, limit: int = 10) -> list[dict]:
    rows = (
        db.query(
            Book.id,
            Book.isbn,
            Book.title,
            Book.author,
            Book.category,
            func.count(BorrowingRecord.id).label("borrow_count"),
        )
        .join(BorrowingRecord, Book.id == BorrowingRecord.book_id)
        .group_by(Book.id, Book.isbn, Book.title, Book.author, Book.category)
        .order_by(func.count(BorrowingRecord.id).desc(), Book.title.asc())
        .limit(limit)
        .all()
    )

    return [
        {
            "book_id": row.id,
            "isbn": row.isbn,
            "title": row.title,
            "author": row.author,
            "category": row.category,
            "borrow_count": int(row.borrow_count),
        }
        for row in rows
    ]


def get_active_members(db: Session, limit: int = 10) -> list[dict]:
    is_active = case((BorrowingRecord.actual_return_date.is_(None), 1), else_=0)
    rows = (
        db.query(
            Member.id,
            Member.full_name,
            Member.email,
            Member.membership_status,
            func.count(BorrowingRecord.id).label("borrow_count"),
            func.coalesce(func.sum(is_active), 0).label("active_borrowings"),
        )
        .join(BorrowingRecord, Member.id == BorrowingRecord.member_id)
        .group_by(Member.id, Member.full_name, Member.email, Member.membership_status)
        .order_by(func.count(BorrowingRecord.id).desc(), Member.full_name.asc())
        .limit(limit)
        .all()
    )

    return [
        {
            "member_id": row.id,
            "full_name": row.full_name,
            "email": row.email,
            "membership_status": row.membership_status,
            "borrow_count": int(row.borrow_count),
            "active_borrowings": int(row.active_borrowings),
        }
        for row in rows
    ]


def get_monthly_statistics(db: Session) -> list[dict]:
    borrowed_rows = (
        db.query(
            func.strftime("%Y-%m", BorrowingRecord.borrowing_date).label("month"),
            func.count(BorrowingRecord.id).label("borrowed_count"),
        )
        .group_by("month")
        .all()
    )
    returned_rows = (
        db.query(
            func.strftime("%Y-%m", BorrowingRecord.actual_return_date).label("month"),
            func.count(BorrowingRecord.id).label("returned_count"),
            func.coalesce(func.sum(BorrowingRecord.fine_amount), 0.0).label("total_fines"),
        )
        .filter(BorrowingRecord.actual_return_date.is_not(None))
        .group_by("month")
        .all()
    )

    stats = {}

    def get_entry(month: str) -> dict:
        if month not in stats:
            stats[month] = {
                "month": month,
                "borrowed_count": 0,
                "returned_count": 0,
                "total_fines": 0.0,
            }
        return stats[month]

    for row in borrowed_rows:
        if row.month:
            get_entry(row.month)["borrowed_count"] = int(row.borrowed_count)

    for row in returned_rows:
        if row.month:
            entry = get_entry(row.month)
            entry["returned_count"] = int(row.returned_count)
            entry["total_fines"] = round(float(row.total_fines), 2)

    return [stats[m] for m in sorted(stats)]
