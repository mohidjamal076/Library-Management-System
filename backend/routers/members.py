from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import require_staff_or_admin
from backend.models import BorrowingRecord, Member, User
from backend.schemas import MemberCreate, MemberResponse, MemberUpdate, PaginatedMembers

router = APIRouter(prefix="/members", tags=["Members"])


def get_member_or_404(db: Session, member_id: int) -> Member:
    member = db.query(Member).filter(Member.id == member_id).first()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Member with id {member_id} not found",
        )
    return member


@router.post("", response_model=MemberResponse, status_code=status.HTTP_201_CREATED)
def create_member(
    payload: MemberCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    email = str(payload.email).strip().lower()
    if db.query(Member).filter(Member.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A member with email '{email}' already exists",
        )

    member = Member(
        full_name=payload.full_name.strip(),
        email=email,
        phone_number=payload.phone_number.strip(),
        membership_status=payload.membership_status,
    )
    db.add(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A member with email '{email}' already exists",
        )
    db.refresh(member)
    return MemberResponse.model_validate(member)


@router.get("", response_model=PaginatedMembers)
def list_members(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=200),
    search: str | None = None,
    membership_status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    query = db.query(Member)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Member.full_name.ilike(pattern),
                Member.email.ilike(pattern),
                Member.phone_number.ilike(pattern),
            )
        )
    if membership_status:
        query = query.filter(Member.membership_status == membership_status)

    total = query.count()
    items = query.order_by(Member.id.asc()).offset(skip).limit(limit).all()
    return PaginatedMembers(
        total=total,
        skip=skip,
        limit=limit,
        items=[MemberResponse.model_validate(m) for m in items],
    )


@router.get("/{member_id}", response_model=MemberResponse)
def get_member(
    member_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    member = get_member_or_404(db, member_id)
    return MemberResponse.model_validate(member)


@router.put("/{member_id}", response_model=MemberResponse)
def update_member(
    member_id: int,
    payload: MemberUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    member = get_member_or_404(db, member_id)
    changes = payload.model_dump(exclude_unset=True)

    if changes.get("email") is not None:
        new_email = str(changes["email"]).strip().lower()
        if new_email != member.email:
            taken = db.query(Member).filter(Member.email == new_email, Member.id != member_id).first()
            if taken:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"A member with email '{new_email}' already exists",
                )
        member.email = new_email

    if changes.get("full_name") is not None:
        member.full_name = changes["full_name"].strip()
    if changes.get("phone_number") is not None:
        member.phone_number = changes["phone_number"].strip()
    if changes.get("membership_status") is not None:
        member.membership_status = changes["membership_status"]

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Database constraint violated while updating member",
        )
    db.refresh(member)
    return MemberResponse.model_validate(member)


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(
    member_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff_or_admin),
):
    member = get_member_or_404(db, member_id)

    unreturned = (
        db.query(BorrowingRecord)
        .filter(
            BorrowingRecord.member_id == member_id,
            BorrowingRecord.actual_return_date.is_(None),
        )
        .count()
    )
    if unreturned > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete member '{member.full_name}' because they have {unreturned} unreturned book(s)",
        )

    db.delete(member)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete member '{member.full_name}' because they have historical borrowing records",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
