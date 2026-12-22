import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.auth import get_password_hash
from backend.database import Base, get_db
from backend.main import app
from backend.models import Book, Member, User

TEST_DB_PATH = os.path.abspath("test_library.db")
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_PATH}"

test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})


@event.listens_for(test_engine, "connect")
def set_sqlite_pragmas(dbapi_conn, _record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    db = TestingSessionLocal()
    try:
        db.add_all([
            User(
                username="admin",
                full_name="Test Admin",
                hashed_password=get_password_hash("admin123"),
                role="admin",
            ),
            User(
                username="staff",
                full_name="Test Staff",
                hashed_password=get_password_hash("staff123"),
                role="staff",
            ),
        ])
        db.commit()
    finally:
        db.close()

    yield


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_db():
    yield
    test_engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        path = TEST_DB_PATH + suffix
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass


@pytest.fixture()
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client():
    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def get_auth_headers(client, username, password):
    resp = client.post("/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client):
    return get_auth_headers(client, "admin", "admin123")


@pytest.fixture()
def staff_headers(client):
    return get_auth_headers(client, "staff", "staff123")


@pytest.fixture()
def sample_book(db_session):
    book = Book(
        isbn="978-0132350884",
        title="Clean Code",
        author="Robert C. Martin",
        category="Software Engineering",
        publisher="Prentice Hall",
        total_copies=2,
        available_copies=2,
    )
    db_session.add(book)
    db_session.commit()
    db_session.refresh(book)
    return book


@pytest.fixture()
def sample_member(db_session):
    member = Member(
        full_name="Ayesha Khan",
        email="ayesha@example.com",
        phone_number="+92-300-1112233",
        membership_status="Active",
    )
    db_session.add(member)
    db_session.commit()
    db_session.refresh(member)
    return member
