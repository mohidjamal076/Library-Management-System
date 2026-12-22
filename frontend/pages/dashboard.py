import pandas as pd
import streamlit as st

import api_client

st.title("📊 Dashboard")
st.caption("Real-time overview of library catalog, circulation, and fines.")

try:
    stats = api_client.get_dashboard_stats()
    overdue_items = api_client.get_overdue_report()
except api_client.APIError as err:
    st.error(f"Failed to load dashboard data: {err.message}")
    st.stop()


def metric_card(label: str, value: str, subtitle: str = "", accent: str = "#0f172a"):
    st.markdown(
        f"""
        <div class="lms-card">
            <div class="lms-kpi-label">{label}</div>
            <div class="lms-kpi-value" style="color:{accent};">{value}</div>
            <div class="lms-kpi-sub">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


col1, col2, col3 = st.columns(3)
with col1:
    metric_card("Total Book Titles", f"{stats['total_books']:,}", f"{stats['total_copies']:,} total physical copies", "#1d4ed8")
with col2:
    metric_card("Available Copies", f"{stats['available_copies']:,}", f"Out of {stats['total_copies']:,} copies in catalog", "#047857")
with col3:
    metric_card("Active Members", f"{stats['active_members']:,}", "Eligible to borrow books", "#4338ca")

col4, col5, col6 = st.columns(3)
with col4:
    metric_card("Currently Borrowed", f"{stats['currently_borrowed']:,}", "Unreturned active loans", "#0369a1")
with col5:
    overdue_color = "#b91c1c" if stats["overdue_books"] > 0 else "#047857"
    metric_card("Overdue Books", f"{stats['overdue_books']:,}", "Past due date & unreturned", overdue_color)
with col6:
    metric_card("Total Fines Collected", f"Rs. {stats['total_fines_collected']:,.2f}", "Cumulative returned fines", "#b45309")

st.markdown("### ⏰ Current Overdue Alerts")
if not overdue_items:
    st.success("No overdue books at the moment!")
else:
    df = pd.DataFrame(overdue_items)
    df["due_date"] = pd.to_datetime(df["due_date"]).dt.strftime("%Y-%m-%d")
    df["borrowing_date"] = pd.to_datetime(df["borrowing_date"]).dt.strftime("%Y-%m-%d")
    overdue_cols = {
        "borrowing_id": "Loan ID",
        "book_title": "Book Title",
        "member_name": "Member",
        "member_email": "Email",
        "due_date": "Due Date",
        "days_overdue": "Days Overdue",
        "estimated_fine": "Est. Fine (Rs.)",
    }
    st.dataframe(df[list(overdue_cols)].rename(columns=overdue_cols), use_container_width=True, hide_index=True)

st.markdown("### 🔄 Recent Circulation Activity")
try:
    recent = api_client.list_borrowings(skip=0, limit=10)
    items = recent.get("items", [])
    if items:
        rdf = pd.DataFrame(items)
        rdf["borrowing_date"] = pd.to_datetime(rdf["borrowing_date"]).dt.strftime("%Y-%m-%d")
        rdf["due_date"] = pd.to_datetime(rdf["due_date"]).dt.strftime("%Y-%m-%d")
        recent_cols = {
            "id": "Loan ID",
            "book_title": "Book",
            "member_name": "Member",
            "borrowing_date": "Borrowed",
            "due_date": "Due",
            "borrowing_status": "Status",
            "fine_amount": "Fine (Rs.)",
        }
        st.dataframe(rdf[list(recent_cols)].rename(columns=recent_cols), use_container_width=True, hide_index=True)
    else:
        st.info("No borrowing records yet.")
except api_client.APIError as err:
    st.warning(f"Could not load recent activity: {err.message}")
