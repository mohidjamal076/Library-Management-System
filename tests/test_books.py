def test_admin_book_crud_lifecycle(client, admin_headers):
    payload = {
        "isbn": "978-0135957059",
        "title": "The Pragmatic Programmer",
        "author": "David Thomas",
        "category": "Software Engineering",
        "publisher": "Addison-Wesley",
        "total_copies": 4,
    }
    created = client.post("/books", json=payload, headers=admin_headers)
    assert created.status_code == 201
    book = created.json()
    assert book["available_copies"] == 4
    book_id = book["id"]

    fetched = client.get(f"/books/{book_id}", headers=admin_headers)
    assert fetched.status_code == 200
    assert fetched.json()["isbn"] == payload["isbn"]

    updated = client.put(
        f"/books/{book_id}",
        json={"title": "The Pragmatic Programmer (20th Anniv.)", "total_copies": 6},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["total_copies"] == 6
    assert updated.json()["available_copies"] == 6

    deleted = client.delete(f"/books/{book_id}", headers=admin_headers)
    assert deleted.status_code == 204
    assert client.get(f"/books/{book_id}", headers=admin_headers).status_code == 404


def test_staff_read_only_on_books(client, staff_headers, sample_book):
    assert client.get("/books", headers=staff_headers).status_code == 200
    assert client.get(f"/books/{sample_book.id}", headers=staff_headers).status_code == 200

    create_resp = client.post(
        "/books",
        json={
            "isbn": "978-1111111111",
            "title": "Forbidden Book",
            "author": "Nobody",
            "category": "Test",
            "publisher": "None",
            "total_copies": 1,
        },
        headers=staff_headers,
    )
    assert create_resp.status_code == 403

    update_resp = client.put(
        f"/books/{sample_book.id}",
        json={"title": "Edited by Staff"},
        headers=staff_headers,
    )
    assert update_resp.status_code == 403
    assert client.delete(f"/books/{sample_book.id}", headers=staff_headers).status_code == 403


def test_duplicate_isbn_blocked(client, admin_headers, sample_book):
    resp = client.post(
        "/books",
        json={
            "isbn": sample_book.isbn,
            "title": "Duplicate Book",
            "author": "Someone",
            "category": "Tech",
            "publisher": "Pub",
            "total_copies": 3,
        },
        headers=admin_headers,
    )
    assert resp.status_code == 400
    assert "ISBN" in resp.json()["detail"]


def test_search_and_pagination(client, admin_headers, sample_book):
    client.post(
        "/books",
        json={
            "isbn": "978-0451524935",
            "title": "1984",
            "author": "George Orwell",
            "category": "Fiction",
            "publisher": "Signet",
            "total_copies": 2,
        },
        headers=admin_headers,
    )

    page = client.get("/books?skip=0&limit=1", headers=admin_headers).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1

    searched = client.get("/books?search=Orwell", headers=admin_headers).json()
    assert searched["total"] == 1
    assert searched["items"][0]["title"] == "1984"


def test_cannot_reduce_total_copies_below_borrowed(
    client, admin_headers, staff_headers, sample_book, sample_member
):
    borrow = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert borrow.status_code == 201

    bad_update = client.put(
        f"/books/{sample_book.id}",
        json={"total_copies": 0},
        headers=admin_headers,
    )
    assert bad_update.status_code == 400

    # Reducing 2 -> 1 with 1 copy borrowed leaves 0 available.
    ok_update = client.put(
        f"/books/{sample_book.id}",
        json={"total_copies": 1},
        headers=admin_headers,
    )
    assert ok_update.status_code == 200
    assert ok_update.json()["available_copies"] == 0


def test_cannot_delete_book_with_unreturned_or_historical_borrowing(
    client, admin_headers, staff_headers, sample_book, sample_member
):
    borrow = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert borrow.status_code == 201
    borrowing_id = borrow.json()["id"]

    active_del = client.delete(f"/books/{sample_book.id}", headers=admin_headers)
    assert active_del.status_code == 400
    assert "unreturned" in active_del.json()["detail"].lower()

    assert client.post(f"/return/{borrowing_id}", headers=staff_headers).status_code == 200
    history_del = client.delete(f"/books/{sample_book.id}", headers=admin_headers)
    assert history_del.status_code == 400
