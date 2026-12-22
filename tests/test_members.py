def test_staff_member_crud_lifecycle(client, staff_headers):
    payload = {
        "full_name": "Bilal Ahmed",
        "email": "bilal@example.com",
        "phone_number": "+92-301-4445566",
        "membership_status": "Active",
    }
    created = client.post("/members", json=payload, headers=staff_headers)
    assert created.status_code == 201
    member_id = created.json()["id"]

    fetched = client.get(f"/members/{member_id}", headers=staff_headers)
    assert fetched.status_code == 200
    assert fetched.json()["email"] == "bilal@example.com"

    updated = client.put(
        f"/members/{member_id}",
        json={"membership_status": "Inactive", "phone_number": "+92-301-9999999"},
        headers=staff_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["membership_status"] == "Inactive"
    assert updated.json()["phone_number"] == "+92-301-9999999"

    deleted = client.delete(f"/members/{member_id}", headers=staff_headers)
    assert deleted.status_code == 204
    assert client.get(f"/members/{member_id}", headers=staff_headers).status_code == 404


def test_duplicate_email_and_invalid_email(client, staff_headers, sample_member):
    dup = client.post(
        "/members",
        json={
            "full_name": "Duplicate Email User",
            "email": sample_member.email,
            "phone_number": "+92-300-0000000",
        },
        headers=staff_headers,
    )
    assert dup.status_code == 400

    invalid = client.post(
        "/members",
        json={
            "full_name": "Bad Email",
            "email": "not-an-email",
            "phone_number": "+92-300-0000000",
        },
        headers=staff_headers,
    )
    assert invalid.status_code == 422


def test_cannot_delete_member_with_unreturned_or_historical_borrowing(
    client, staff_headers, sample_book, sample_member
):
    borrow = client.post(
        "/borrow",
        json={"member_id": sample_member.id, "book_id": sample_book.id},
        headers=staff_headers,
    )
    assert borrow.status_code == 201
    borrowing_id = borrow.json()["id"]

    blocked_active = client.delete(f"/members/{sample_member.id}", headers=staff_headers)
    assert blocked_active.status_code == 400
    assert "unreturned" in blocked_active.json()["detail"].lower()

    assert client.post(f"/return/{borrowing_id}", headers=staff_headers).status_code == 200
    blocked_hist = client.delete(f"/members/{sample_member.id}", headers=staff_headers)
    assert blocked_hist.status_code == 400


def test_member_search_and_status_filter(client, staff_headers, sample_member):
    client.post(
        "/members",
        json={
            "full_name": "Inactive User",
            "email": "inactive@example.com",
            "phone_number": "+92-322-5556677",
            "membership_status": "Inactive",
        },
        headers=staff_headers,
    )

    inactive_only = client.get("/members?membership_status=Inactive", headers=staff_headers).json()
    assert inactive_only["total"] == 1
    assert inactive_only["items"][0]["email"] == "inactive@example.com"

    search = client.get("/members?search=Ayesha", headers=staff_headers).json()
    assert search["total"] == 1
    assert search["items"][0]["id"] == sample_member.id
