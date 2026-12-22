import pandas as pd
import streamlit as st

import api_client

st.title("🔄 Borrow & Return")
st.caption("Issue books to active members, process returns with automatic fines, and browse history.")

tab_issue, tab_return, tab_history = st.tabs(["📤 Issue Book", "📥 Return Book", "📜 Borrowing History"])

with tab_issue:
    try:
        all_members = api_client.list_members(limit=200).get("items", [])
        all_books = api_client.list_books(limit=200).get("items", [])
    except api_client.APIError as err:
        st.error(f"Could not load members/books: {err.message}")
        all_members, all_books = [], []

    active_members = [m for m in all_members if m["membership_status"] == "Active"]
    available_books = [b for b in all_books if b["available_copies"] > 0]

    if not active_members:
        st.warning("No active members available. Register or activate a member first.")
    elif not available_books:
        st.warning("No books with available copies right now.")
    else:
        member_map = {f"[{m['id']}] {m['full_name']} — {m['email']}": m["id"] for m in active_members}
        book_map = {
            f"[{b['id']}] {b['title']} ({b['available_copies']}/{b['total_copies']} avail.)": b["id"]
            for b in available_books
        }

        with st.form("issue_book_form"):
            selected_member = st.selectbox("Select Active Member", list(member_map))
            selected_book = st.selectbox("Select Available Book", list(book_map))
            issue_btn = st.form_submit_button("Issue Book", type="primary")

        if issue_btn:
            try:
                record = api_client.borrow_book(member_map[selected_member], book_map[selected_book])
                due_str = pd.to_datetime(record["due_date"]).strftime("%Y-%m-%d")
                st.success(
                    f"Issued **{record['book_title']}** to **{record['member_name']}** "
                    f"(Loan #{record['id']}). Due date: **{due_str}**."
                )
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)

with tab_return:
    try:
        borrowed = api_client.list_borrowings(limit=200, status_filter="Borrowed").get("items", [])
        overdue = api_client.list_borrowings(limit=200, status_filter="Overdue").get("items", [])
        open_loans = overdue + borrowed
    except api_client.APIError as err:
        st.error(f"Could not load active borrowings: {err.message}")
        open_loans = []

    if not open_loans:
        st.info("There are no currently borrowed or overdue books to return.")
    else:
        loan_map = {
            (
                f"Loan #{r['id']} | {r['book_title']} → {r['member_name']} "
                f"| Due {pd.to_datetime(r['due_date']).strftime('%Y-%m-%d')} ({r['borrowing_status']})"
            ): r
            for r in open_loans
        }
        selected_label = st.selectbox("Select Borrowing Record to Return", list(loan_map))
        selected_loan = loan_map[selected_label]

        c1, c2, c3 = st.columns(3)
        c1.metric("Borrowed Date", pd.to_datetime(selected_loan["borrowing_date"]).strftime("%Y-%m-%d"))
        c2.metric("Due Date", pd.to_datetime(selected_loan["due_date"]).strftime("%Y-%m-%d"))
        c3.metric("Current Status", selected_loan["borrowing_status"])

        if st.button("Confirm Return", type="primary"):
            try:
                returned = api_client.return_book(selected_loan["id"])
                fine = returned["fine_amount"]
                if fine > 0:
                    st.warning(f"Book returned! Overdue fine charged: **Rs. {fine:,.2f}** (Loan #{returned['id']}).")
                else:
                    st.success(f"Book returned on time with Rs. 0.00 fine (Loan #{returned['id']}).")
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)

with tab_history:
    col_search, col_status = st.columns([3, 1.2])
    with col_search:
        history_search = st.text_input("Search history", placeholder="Book title, ISBN, member name, or email...")
    with col_status:
        history_status = st.selectbox("Filter status", ["All", "Borrowed", "Overdue", "Returned"])

    try:
        hist = api_client.list_borrowings(
            limit=200,
            status_filter=None if history_status == "All" else history_status,
            search=history_search.strip() or None,
        )
        rows = hist.get("items", [])
        total = hist.get("total", len(rows))
    except api_client.APIError as err:
        st.error(f"Failed to load history: {err.message}")
        rows, total = [], 0

    st.markdown(f"**Showing {len(rows)} of {total} record(s)**")
    if rows:
        df = pd.DataFrame(rows)
        df["borrowing_date"] = pd.to_datetime(df["borrowing_date"]).dt.strftime("%Y-%m-%d")
        df["due_date"] = pd.to_datetime(df["due_date"]).dt.strftime("%Y-%m-%d")
        df["actual_return_date"] = pd.to_datetime(df["actual_return_date"]).dt.strftime("%Y-%m-%d").fillna("—")
        columns = {
            "id": "Loan ID",
            "book_title": "Book",
            "member_name": "Member",
            "staff_username": "Staff",
            "borrowing_date": "Borrowed",
            "due_date": "Due",
            "actual_return_date": "Returned",
            "borrowing_status": "Status",
            "fine_amount": "Fine (Rs.)",
        }
        st.dataframe(df[list(columns)].rename(columns=columns), use_container_width=True, hide_index=True)
    else:
        st.info("No borrowing records match your filters.")
