from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# Auth & Users
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["admin", "staff"] = "staff"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# Books
class BookBase(BaseModel):
    isbn: str = Field(..., min_length=3, max_length=32)
    title: str = Field(..., min_length=1, max_length=200)
    author: str = Field(..., min_length=1, max_length=150)
    category: str = Field(..., min_length=1, max_length=100)
    publisher: str = Field(..., min_length=1, max_length=150)
    total_copies: int = Field(..., ge=1)


class BookCreate(BookBase):
    pass


class BookUpdate(BaseModel):
    isbn: str | None = Field(default=None, min_length=3, max_length=32)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    author: str | None = Field(default=None, min_length=1, max_length=150)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    publisher: str | None = Field(default=None, min_length=1, max_length=150)
    total_copies: int | None = Field(default=None, ge=0)


class BookResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    isbn: str
    title: str
    author: str
    category: str
    publisher: str
    total_copies: int
    available_copies: int


class PaginatedBooks(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[BookResponse]


# Members
class MemberBase(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone_number: str = Field(..., min_length=5, max_length=30)
    membership_status: Literal["Active", "Inactive"] = "Active"


class MemberCreate(MemberBase):
    pass


class MemberUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    phone_number: str | None = Field(default=None, min_length=5, max_length=30)
    membership_status: Literal["Active", "Inactive"] | None = None


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone_number: str
    registration_date: datetime
    membership_status: str


class PaginatedMembers(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[MemberResponse]


# Borrowing & Returns
class BorrowRequest(BaseModel):
    member_id: int = Field(..., ge=1)
    book_id: int = Field(..., ge=1)


class BorrowingRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    book_id: int
    staff_user_id: int
    borrowing_date: datetime
    due_date: datetime
    actual_return_date: datetime | None
    fine_amount: float
    borrowing_status: str
    member_name: str | None = None
    book_title: str | None = None
    book_isbn: str | None = None
    staff_username: str | None = None


class PaginatedBorrowings(BaseModel):
    total: int
    skip: int
    limit: int
    items: list[BorrowingRecordResponse]


# Reports
class DashboardStats(BaseModel):
    total_books: int
    total_copies: int
    available_copies: int
    active_members: int
    currently_borrowed: int
    overdue_books: int
    total_fines_collected: float


class OverdueRecord(BaseModel):
    borrowing_id: int
    member_id: int
    member_name: str
    member_email: str
    book_id: int
    book_title: str
    book_isbn: str
    borrowing_date: datetime
    due_date: datetime
    days_overdue: int
    estimated_fine: float


class PopularBook(BaseModel):
    book_id: int
    isbn: str
    title: str
    author: str
    category: str
    borrow_count: int


class ActiveMember(BaseModel):
    member_id: int
    full_name: str
    email: str
    membership_status: str
    borrow_count: int
    active_borrowings: int


class MonthlyStatistic(BaseModel):
    month: str
    borrowed_count: int
    returned_count: int
    total_fines: float
