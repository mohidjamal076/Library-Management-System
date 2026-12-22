# Library Management System

A production-ready **3-tier Library Management System** built with **FastAPI**, **SQLAlchemy ORM**, **SQLite**, and **Streamlit**. The Streamlit presentation tier communicates with the FastAPI application tier exclusively over HTTP (`requests`) and never imports backend modules or accesses the database directly.

---
## Demonstration Video

https://github.com/user-attachments/assets/d6377c4b-6dbd-4e04-9ccb-8832db97f9e3



https://github.com/user-attachments/assets/45074538-6ea0-4ab8-bb62-d94852885478


---

## Architecture Overview

```text
[ Streamlit Frontend ]  --HTTP/JSON (Bearer JWT)-->  [ FastAPI REST API ]  --SQLAlchemy ORM-->  [ SQLite (WAL + FK) ]
```

### Project Structure

```text
LibraryManagementSystem/
├── backend/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── auth.py
│   ├── dependencies.py
│   ├── main.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── books.py
│   │   ├── members.py
│   │   ├── borrowing.py
│   │   └── reports.py
│   └── services/
│       ├── __init__.py
│       ├── book_service.py
│       ├── borrowing_service.py
│       └── report_service.py
├── frontend/
│   ├── api_client.py
│   ├── app.py
│   └── pages/
│       ├── dashboard.py
│       ├── books.py
│       ├── members.py
│       ├── borrowing.py
│       └── reports.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_books.py
│   ├── test_members.py
│   └── test_borrowing.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Features

- **JWT Authentication & RBAC**
  - Bcrypt password hashing (`passlib[bcrypt]` with `bcrypt==4.0.1`).
  - `POST /auth/login` issues HS256 JWT Bearer tokens.
  - **Admin:** Full book CRUD, system user registration (`POST /auth/register`), plus all staff privileges.
  - **Staff:** View/search books, full member CRUD, issue/return books, view borrowing history, and view dashboard/reports.
- **Database Integrity & Concurrency Safety**
  - SQLite configured with `check_same_thread=False`, `PRAGMA journal_mode=WAL;`, and `PRAGMA foreign_keys=ON;`.
  - `ON DELETE RESTRICT` foreign keys and `CHECK` constraints (`available_copies >= 0`, `available_copies <= total_copies`).
  - Atomic conditional `UPDATE` on borrow (`available_copies > 0`) and return (`actual_return_date IS NULL`) to prevent race conditions.
- **Configurable Business Rules (`backend/config.py`)**
  - `DATABASE_URL` (default: `sqlite:///./library.db`)
  - `SECRET_KEY`, `ALGORITHM` (`HS256`), `ACCESS_TOKEN_EXPIRE_MINUTES` (`120`)
  - `BORROWING_PERIOD_DAYS` (default: `14`)
  - `FINE_PER_OVERDUE_DAY` (default: `50.0` Rs./day)
- **Analytics & Reporting**
  - SQL aggregation endpoints for dashboard KPIs, overdue books, popular books, active members, and monthly trends.
  - Interactive Plotly charts in Streamlit.

---

## Setup Instructions

### 1. Create & Activate Virtual Environment

```bash
cd LibraryManagementSystem
python -m venv .venv
```

- **Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. (Optional) Configure Environment Variables

Create a `.env` file in `LibraryManagementSystem/` to override defaults:

```env
DATABASE_URL=sqlite:///./library.db
SECRET_KEY=replace-with-a-strong-random-secret-key
ACCESS_TOKEN_EXPIRE_MINUTES=120
BORROWING_PERIOD_DAYS=14
FINE_PER_OVERDUE_DAY=50.0
```

For the Streamlit frontend, you can override the backend URL with `LMS_API_BASE_URL` (default: `http://127.0.0.1:8000`).

---

## Running the Application

Open **two terminals** inside `LibraryManagementSystem/` with your virtual environment activated:

### Terminal 1 — FastAPI Backend

```bash
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

- Interactive Swagger Docs: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- On first startup, the database schema is created and seeded automatically with sample books, members, borrowing records, and default user accounts.

### Terminal 2 — Streamlit Frontend

```bash
streamlit run frontend/app.py
```

- Web UI: <http://localhost:8501>

### Default Login Credentials

| Role  | Username | Password   | Permissions |
|-------|----------|------------|-------------|
| Admin | `admin`  | `admin123` | Book CRUD, register users, plus all staff permissions |
| Staff | `staff`  | `staff123` | View/search books, member CRUD, borrow/return, reports |

---

## API Endpoint Reference

| Method | Endpoint | Access | Description |
|--------|----------|--------|-------------|
| `POST` | `/auth/login` | Public | Authenticate and receive JWT Bearer token |
| `POST` | `/auth/register` | Admin | Register a new admin/staff account |
| `POST` | `/books` | Admin | Add a new book |
| `GET` | `/books` | Staff/Admin | List & search books (`skip`, `limit`, `search`, `category`, `available_only`) |
| `GET` | `/books/{id}` | Staff/Admin | Get book by ID |
| `PUT` | `/books/{id}` | Admin | Update book metadata or `total_copies` |
| `DELETE` | `/books/{id}` | Admin | Delete book (restricted if referenced by loans) |
| `POST` | `/members` | Staff/Admin | Register a new library member |
| `GET` | `/members` | Staff/Admin | List & search members (`skip`, `limit`, `search`, `membership_status`) |
| `GET` | `/members/{id}` | Staff/Admin | Get member by ID |
| `PUT` | `/members/{id}` | Staff/Admin | Update member profile or status |
| `DELETE` | `/members/{id}` | Staff/Admin | Delete member (restricted if referenced by loans) |
| `POST` | `/borrow` | Staff/Admin | Issue a book atomically |
| `POST` | `/return/{id}` | Staff/Admin | Return a book & compute overdue fine |
| `GET` | `/borrowings` | Staff/Admin | List borrowing history (`skip`, `limit`, `status`, `member_id`, `book_id`, `search`) |
| `GET` | `/borrowings/{id}` | Staff/Admin | Get borrowing record by ID |
| `GET` | `/reports/dashboard` | Staff/Admin | KPI summary metrics |
| `GET` | `/reports/overdue` | Staff/Admin | Current overdue loans & estimated fines |
| `GET` | `/reports/popular-books` | Staff/Admin | Most frequently borrowed books |
| `GET` | `/reports/active-members` | Staff/Admin | Most active members |
| `GET` | `/reports/monthly-statistics` | Staff/Admin | Monthly borrowing, return, and fine trends |

---

## Running Automated Tests

The test suite uses an isolated `test_library.db` SQLite database reset between tests and automatically cleaned up afterward:

```bash
pytest -v
```
