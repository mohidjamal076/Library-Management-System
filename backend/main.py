from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.auth import get_password_hash
from backend.config import settings
from backend.database import SessionLocal, init_db
from backend.models import Book, BorrowingRecord, Member, User, utcnow_naive
from backend.routers import auth, books, borrowing, members, reports


def seed_initial_data(db: Session):
    if db.query(User).count() == 0:
        db.add_all([
            User(
                username="admin",
                full_name="System Administrator",
                hashed_password=get_password_hash("admin123"),
                role="admin",
            ),
            User(
                username="staff",
                full_name="Library Staff",
                hashed_password=get_password_hash("staff123"),
                role="staff",
            ),
        ])
        db.commit()

    if db.query(Book).count() == 0:
        books_data = [
            ("978-0132350884", "Clean Code", "Robert C. Martin", "Software Engineering", "Prentice Hall", 5, 4),
            ("978-0201633610", "Design Patterns", "Erich Gamma et al.", "Software Engineering", "Addison-Wesley", 4, 3),
            ("978-0135957059", "The Pragmatic Programmer", "David Thomas & Andrew Hunt", "Software Engineering", "Addison-Wesley", 4, 4),
            ("978-1491950357", "Designing Data-Intensive Applications", "Martin Kleppmann", "Databases", "O'Reilly Media", 3, 2),
            ("978-0262033848", "Introduction to Algorithms", "Thomas H. Cormen", "Computer Science", "MIT Press", 6, 5),
            ("978-0143127741", "Sapiens", "Yuval Noah Harari", "History", "Harper", 4, 4),
            ("978-0062316097", "Thinking, Fast and Slow", "Daniel Kahneman", "Psychology", "Farrar, Straus and Giroux", 3, 3),
            ("978-0451524935", "1984", "George Orwell", "Fiction", "Signet Classic", 5, 5),
        ]
        for isbn, title, author, category, publisher, total, avail in books_data:
            db.add(Book(
                isbn=isbn,
                title=title,
                author=author,
                category=category,
                publisher=publisher,
                total_copies=total,
                available_copies=avail,
            ))
        db.commit()

    if db.query(Member).count() == 0:
        now = utcnow_naive()
        members_data = [
            ("Ayesha Khan", "ayesha.khan@example.com", "+92-300-1112233", 90, "Active"),
            ("Bilal Ahmed", "bilal.ahmed@example.com", "+92-301-4445566", 75, "Active"),
            ("Sara Malik", "sara.malik@example.com", "+92-302-7778899", 45, "Active"),
            ("Usman Tariq", "usman.tariq@example.com", "+92-303-1234567", 30, "Inactive"),
        ]
        for name, email, phone, days_ago, status in members_data:
            db.add(Member(
                full_name=name,
                email=email,
                phone_number=phone,
                registration_date=now - timedelta(days=days_ago),
                membership_status=status,
            ))
        db.commit()

    if db.query(BorrowingRecord).count() == 0:
        staff = db.query(User).filter(User.username == "staff").first()
        all_books = db.query(Book).order_by(Book.id.asc()).all()
        all_members = db.query(Member).order_by(Member.id.asc()).all()

        if staff and len(all_books) >= 5 and len(all_members) >= 3:
            now = utcnow_naive()
            period = settings.BORROWING_PERIOD_DAYS
            rate = settings.FINE_PER_OVERDUE_DAY

            db.add_all([
                # returned on time
                BorrowingRecord(
                    member_id=all_members[0].id,
                    book_id=all_books[0].id,
                    staff_user_id=staff.id,
                    borrowing_date=now - timedelta(days=65),
                    due_date=now - timedelta(days=65 - period),
                    actual_return_date=now - timedelta(days=56),
                    fine_amount=0.0,
                    borrowing_status="Returned",
                ),
                # returned 3 days late
                BorrowingRecord(
                    member_id=all_members[1].id,
                    book_id=all_books[3].id,
                    staff_user_id=staff.id,
                    borrowing_date=now - timedelta(days=48),
                    due_date=now - timedelta(days=48 - period),
                    actual_return_date=now - timedelta(days=48 - period - 3),
                    fine_amount=round(3 * rate, 2),
                    borrowing_status="Returned",
                ),
                # active loans matching available_copies above
                BorrowingRecord(
                    member_id=all_members[0].id,
                    book_id=all_books[0].id,
                    staff_user_id=staff.id,
                    borrowing_date=now - timedelta(days=3),
                    due_date=now - timedelta(days=3) + timedelta(days=period),
                    actual_return_date=None,
                    fine_amount=0.0,
                    borrowing_status="Borrowed",
                ),
                BorrowingRecord(
                    member_id=all_members[2].id,
                    book_id=all_books[1].id,
                    staff_user_id=staff.id,
                    borrowing_date=now - timedelta(days=5),
                    due_date=now - timedelta(days=5) + timedelta(days=period),
                    actual_return_date=None,
                    fine_amount=0.0,
                    borrowing_status="Borrowed",
                ),
                # overdue loan
                BorrowingRecord(
                    member_id=all_members[1].id,
                    book_id=all_books[3].id,
                    staff_user_id=staff.id,
                    borrowing_date=now - timedelta(days=period + 4),
                    due_date=now - timedelta(days=4),
                    actual_return_date=None,
                    fine_amount=0.0,
                    borrowing_status="Overdue",
                ),
                BorrowingRecord(
                    member_id=all_members[2].id,
                    book_id=all_books[4].id,
                    staff_user_id=staff.id,
                    borrowing_date=now - timedelta(days=2),
                    due_date=now - timedelta(days=2) + timedelta(days=period),
                    actual_return_date=None,
                    fine_amount=0.0,
                    borrowing_status="Borrowed",
                ),
            ])
            db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="REST API for the Library Management System.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(books.router)
app.include_router(members.router)
app.include_router(borrowing.router)
app.include_router(reports.router)


@app.get("/", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }
