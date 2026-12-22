import os

import requests
import streamlit as st

API_BASE_URL = os.getenv("LMS_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = 15


class APIError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"[{status_code}] {message}")


def parse_error_message(response: requests.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return response.text or f"HTTP {response.status_code}"

    detail = data.get("detail")
    if isinstance(detail, str):
        return detail

    if isinstance(detail, list):
        parts = []
        for item in detail:
            loc = ".".join(str(p) for p in item.get("loc", []) if p != "body")
            msg = item.get("msg", "Invalid value")
            parts.append(f"{loc}: {msg}" if loc else msg)
        return "; ".join(parts) if parts else str(detail)

    return str(data)


def api_request(method: str, endpoint: str, params=None, json=None, require_auth: bool = True):
    url = f"{API_BASE_URL}/{endpoint.lstrip('/')}"
    headers = {"Accept": "application/json"}

    token = st.session_state.get("access_token")
    if require_auth and token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method.upper(),
            url,
            headers=headers,
            params=params,
            json=json,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.ConnectionError:
        raise APIError(503, f"Cannot connect to backend API at {API_BASE_URL}. Ensure FastAPI is running.")
    except requests.Timeout:
        raise APIError(504, "Backend API request timed out.")
    except requests.RequestException as err:
        raise APIError(500, f"HTTP request failed: {err}")

    if response.status_code == 204:
        return None

    if not response.ok:
        raise APIError(response.status_code, parse_error_message(response))

    try:
        return response.json()
    except ValueError:
        return None


# Auth
def login(username: str, password: str):
    return api_request(
        "POST",
        "/auth/login",
        json={"username": username, "password": password},
        require_auth=False,
    )


def register_user(username: str, full_name: str, password: str, role: str):
    return api_request(
        "POST",
        "/auth/register",
        json={
            "username": username,
            "full_name": full_name,
            "password": password,
            "role": role,
        },
    )


# Books
def list_books(skip=0, limit=100, search=None, category=None, available_only=False):
    params = {"skip": skip, "limit": limit, "available_only": available_only}
    if search:
        params["search"] = search
    if category:
        params["category"] = category
    return api_request("GET", "/books", params=params)


def create_book(payload: dict):
    return api_request("POST", "/books", json=payload)


def update_book(book_id: int, payload: dict):
    return api_request("PUT", f"/books/{book_id}", json=payload)


def delete_book(book_id: int):
    api_request("DELETE", f"/books/{book_id}")


# Members
def list_members(skip=0, limit=100, search=None, membership_status=None):
    params = {"skip": skip, "limit": limit}
    if search:
        params["search"] = search
    if membership_status:
        params["membership_status"] = membership_status
    return api_request("GET", "/members", params=params)


def create_member(payload: dict):
    return api_request("POST", "/members", json=payload)


def update_member(member_id: int, payload: dict):
    return api_request("PUT", f"/members/{member_id}", json=payload)


def delete_member(member_id: int):
    api_request("DELETE", f"/members/{member_id}")


# Borrowing
def borrow_book(member_id: int, book_id: int):
    return api_request("POST", "/borrow", json={"member_id": member_id, "book_id": book_id})


def return_book(borrowing_id: int):
    return api_request("POST", f"/return/{borrowing_id}")


def list_borrowings(skip=0, limit=100, status_filter=None, search=None):
    params = {"skip": skip, "limit": limit}
    if status_filter:
        params["status"] = status_filter
    if search:
        params["search"] = search
    return api_request("GET", "/borrowings", params=params)


# Reports
def get_dashboard_stats():
    return api_request("GET", "/reports/dashboard")


def get_overdue_report():
    return api_request("GET", "/reports/overdue")


def get_popular_books(limit=10):
    return api_request("GET", "/reports/popular-books", params={"limit": limit})


def get_active_members(limit=10):
    return api_request("GET", "/reports/active-members", params={"limit": limit})


def get_monthly_statistics():
    return api_request("GET", "/reports/monthly-statistics")
