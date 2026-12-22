from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import Book, BorrowingRecord
from backend.schemas import BookCreate, BookUpdate


def get_book_or_404(db: Session, book_id: int) -> Book:
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Book with id {book_id} not found",
        )
    return book


def list_books(
    db: Session,
    skip: int = 0,
    limit: int = 20,
    search: str | None = None,
    category: str | None = None,
    available_only: bool = False,
):
    query = db.query(Book)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Book.title.ilike(pattern),
                Book.author.ilike(pattern),
                Book.isbn.ilike(pattern),
                Book.publisher.ilike(pattern),
                Book.category.ilike(pattern),
            )
        )
    if category:
        query = query.filter(Book.category.ilike(category.strip()))
    if available_only:
        query = query.filter(Book.available_copies > 0)

    total = query.count()
    items = query.order_by(Book.id.asc()).offset(skip).limit(limit).all()
    return total, items


def create_book(db: Session, payload: BookCreate) -> Book:
    isbn = payload.isbn.strip()
    if db.query(Book).filter(Book.isbn == isbn).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A book with ISBN '{isbn}' already exists",
        )

    book = Book(
        isbn=isbn,
        title=payload.title.strip(),
        author=payload.author.strip(),
        category=payload.category.strip(),
        publisher=payload.publisher.strip(),
        total_copies=payload.total_copies,
        available_copies=payload.total_copies,
    )
    db.add(book)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A book with ISBN '{isbn}' already exists",
        )
    db.refresh(book)
    return book


def update_book(db: Session, book_id: int, payload: BookUpdate) -> Book:
    book = get_book_or_404(db, book_id)
    changes = payload.model_dump(exclude_unset=True)

    if changes.get("isbn") is not None:
        new_isbn = changes["isbn"].strip()
        if new_isbn != book.isbn:
            taken = db.query(Book).filter(Book.isbn == new_isbn, Book.id != book_id).first()
            if taken:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"A book with ISBN '{new_isbn}' already exists",
                )
        book.isbn = new_isbn

    for field in ("title", "author", "category", "publisher"):
        if changes.get(field) is not None:
            setattr(book, field, changes[field].strip())

    if changes.get("total_copies") is not None:
        new_total = changes["total_copies"]
        borrowed = book.total_copies - book.available_copies
        if new_total < borrowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reduce total_copies to {new_total}; {borrowed} cop(ies) are currently borrowed",
            )
        book.total_copies = new_total
        book.available_copies = new_total - borrowed

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database constraint violated while updating book",
        )
    db.refresh(book)
    return book


def delete_book(db: Session, book_id: int):
    book = get_book_or_404(db, book_id)

    unreturned = (
        db.query(BorrowingRecord)
        .filter(
            BorrowingRecord.book_id == book_id,
            BorrowingRecord.actual_return_date.is_(None),
        )
        .count()
    )
    if unreturned > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete book '{book.title}' because it has {unreturned} unreturned borrowing record(s)",
        )

    db.delete(book)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete book '{book.title}' because it is referenced by historical borrowing records",
        )
