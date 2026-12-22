from datetime import datetime, timedelta

from backend.config import settings
from backend.models import Book, BorrowingRecord, Member, utcnow_naive


def test_borrow_and_return_on_time_flow(client, staff_headers, sample_book, sample_member):
    borrow_resp = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert borrow_resp.status_code == 201
    record = borrow_resp.json()
    borrowing_id = record["id"]

    borrowed_dt = datetime.fromisoformat(record["borrowing_date"])
    due_dt = datetime.fromisoformat(record["due_date"])
    assert (due_dt.date() - borrowed_dt.date()).days == settings.BORROWING_PERIOD_DAYS
    assert record["borrowing_status"] == "Borrowed"

    book_after_borrow = client.get(f"/books/{sample_book.id}", headers=staff_headers).json()
    assert book_after_borrow["available_copies"] == 1

    return_resp = client.post(f"/return/{borrowing_id}", headers=staff_headers)
    assert return_resp.status_code == 200
    returned = return_resp.json()
    assert returned["borrowing_status"] == "Returned"
    assert returned["fine_amount"] == 0.0
    assert returned["actual_return_date"] is not None

    book_after_return = client.get(f"/books/{sample_book.id}", headers=staff_headers).json()
    assert book_after_return["available_copies"] == 2

    # returning the same loan twice should fail
    double_return = client.post(f"/return/{borrowing_id}", headers=staff_headers)
    assert double_return.status_code == 400


def test_zero_available_copies_blocked(client, staff_headers, db_session, sample_member):
    single_copy = Book(
        isbn="978-1491950357",
        title="DDIA",
        author="Martin Kleppmann",
        category="Databases",
        publisher="O'Reilly",
        total_copies=1,
        available_copies=1,
    )
    db_session.add(single_copy)
    db_session.commit()
    db_session.refresh(single_copy)

    first = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": single_copy.id},
        headers=staff_headers,
    )
    assert first.status_code == 201

    second = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": single_copy.id},
        headers=staff_headers,
    )
    assert second.status_code == 400
    assert "available copies" in second.json()["detail"].lower()


def test_inactive_member_cannot_borrow(client, staff_headers, db_session, sample_book):
    inactive = Member(
        full_name="Inactive Member",
        email="blocked@example.com",
        phone_number="+92-300-9998887",
        membership_status="Inactive",
    )
    db_session.add(inactive)
    db_session.commit()
    db_session.refresh(inactive)

    resp = client.post(
        "/borrow",
        json={"member_id": inactive.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert resp.status_code == 400
    assert "inactive" in resp.json()["detail"].lower()


def test_overdue_member_blocked_and_exact_fine_calculated(
    client, staff_headers, db_session, sample_book, sample_member
):
    overdue_days = 5
    now = utcnow_naive()
    staff_id = client.post(
        "/auth/login",
        json={"username": "staff", "password": "staff123"},
    ).json()["user"]["id"]

    overdue_rec = BorrowingRecord(
        member_id=sample_member.id,
        book_id=sample_book.id,
        staff_user_id=staff_id,
        borrowing_date=now - timedelta(days=settings.BORROWING_PERIOD_DAYS + overdue_days),
        due_date=now - timedelta(days=overdue_days),
        actual_return_date=None,
        fine_amount=0.0,
        borrowing_status="Borrowed",
    )
    sample_book.available_copies = 1
    db_session.add(overdue_rec)
    db_session.commit()
    db_session.refresh(overdue_rec)

    blocked = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert blocked.status_code == 400
    assert "overdue" in blocked.json()["detail"].lower()

    report = client.get("/reports/overdue", headers=staff_headers)
    assert report.status_code == 200
    items = report.json()
    assert len(items) == 1
    expected_fine = round(overdue_days * settings.FINE_PER_OVERDUE_DAY, 2)
    assert items[0]["days_overdue"] == overdue_days
    assert items[0]["estimated_fine"] == expected_fine

    returned = client.post(f"/return/{overdue_rec.id}", headers=staff_headers)
    assert returned.status_code == 200
    assert returned.json()["fine_amount"] == expected_fine
    assert returned.json()["borrowing_status"] == "Returned"

    # once returned, the member can borrow again
    ok_borrow = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert ok_borrow.status_code == 201


def test_reports_endpoints(client, staff_headers, sample_book, sample_member):
    b_resp = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert b_resp.status_code == 201

    dash = client.get("/reports/dashboard", headers=staff_headers)
    assert dash.status_code == 200
    stats = dash.json()
    assert stats["total_books"] == 1
    assert stats["total_copies"] == 2
    assert stats["available_copies"] == 1
    assert stats["active_members"] == 1
    assert stats["currently_borrowed"] == 1
    assert stats["overdue_books"] == 0

    popular = client.get("/reports/popular-books", headers=staff_headers)
    assert popular.status_code == 200
    assert len(popular.json()) == 1
    assert popular.json()[0]["borrow_count"] == 1

    active = client.get("/reports/active-members", headers=staff_headers)
    assert active.status_code == 200
    assert len(active.json()) == 1
    assert active.json()[0]["active_borrowings"] == 1

    monthly = client.get("/reports/monthly-statistics", headers=staff_headers)
    assert monthly.status_code == 200
    assert len(monthly.json()) >= 1
    assert monthly.json()[-1]["borrowed_count"] == 1
