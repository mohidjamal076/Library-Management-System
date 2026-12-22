from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import require_admin, require_staff_or_admin
from backend.models import User
from backend.schemas import BookCreate, BookResponse, BookUpdate, PaginatedBooks
from backend.services import book_service

router = APIRouter(prefix="/books", tags=["Books"])


@router.post("", response_model=BookResponse, status_code=status.HTTP_201_CREATED)
def create_book(
    payload: BookCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    book = book_service.create_book(db, payload)
    return BookResponse.model_validate(book)


@router.get("", response_model=PaginatedBooks)
def list_books(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=200),
    search: str | None = None,
    category: str | None = None,
    available_only: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    total, items = book_service.list_books(db, skip, limit, search, category, available_only)
    return PaginatedBooks(
        total=total,
        skip=skip,
        limit=limit,
        items=[BookResponse.model_validate(b) for b in items],
    )


@router.get("/{book_id}", response_model=BookResponse)
def get_book(
    book_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    book = book_service.get_book_or_404(db, book_id)
    return BookResponse.model_validate(book)


@router.put("/{book_id}", response_model=BookResponse)
def update_book(
    book_id: int,
    payload: BookUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    book = book_service.update_book(db, book_id, payload)
    return BookResponse.model_validate(book)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    book_service.delete_book(db, book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
