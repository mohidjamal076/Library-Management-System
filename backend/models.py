from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utcnow_naive() -> datetime:
    # Store naive UTC timestamps so SQLite date comparisons stay consistent.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'staff')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="staff")

    borrowing_records: Mapped[list["BorrowingRecord"]] = relationship(
        back_populates="staff_user", passive_deletes=True
    )


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("total_copies >= 0", name="ck_books_total_copies_non_negative"),
        CheckConstraint("available_copies >= 0", name="ck_books_available_copies_non_negative"),
        CheckConstraint("available_copies <= total_copies", name="ck_books_available_lte_total"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    isbn: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    author: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    publisher: Mapped[str] = mapped_column(String(150), nullable=False)
    total_copies: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    available_copies: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    borrowing_records: Mapped[list["BorrowingRecord"]] = relationship(
        back_populates="book", passive_deletes=True
    )


class Member(Base):
    __tablename__ = "members"
    __table_args__ = (
        CheckConstraint("membership_status IN ('Active', 'Inactive')", name="ck_members_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone_number: Mapped[str] = mapped_column(String(30), nullable=False)
    registration_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)
    membership_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Active")

    borrowing_records: Mapped[list["BorrowingRecord"]] = relationship(
        back_populates="member", passive_deletes=True
    )


class BorrowingRecord(Base):
    __tablename__ = "borrowing_records"
    __table_args__ = (
        CheckConstraint("fine_amount >= 0", name="ck_borrowing_fine_non_negative"),
        CheckConstraint(
            "borrowing_status IN ('Borrowed', 'Returned', 'Overdue')",
            name="ck_borrowing_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    member_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("members.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    book_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("books.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    staff_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    borrowing_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow_naive)
    due_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    actual_return_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    fine_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    borrowing_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Borrowed")

    member: Mapped["Member"] = relationship(back_populates="borrowing_records")
    book: Mapped["Book"] = relationship(back_populates="borrowing_records")
    staff_user: Mapped["User"] = relationship(back_populates="borrowing_records")
