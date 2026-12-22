import pandas as pd
import plotly.express as px
import streamlit as st

import api_client

st.title("📈 Reports & Analytics")
st.caption("Insights on popular books, active members, overdue loans, and monthly trends.")

try:
    popular_books = api_client.get_popular_books(limit=10)
    active_members = api_client.get_active_members(limit=10)
    monthly_stats = api_client.get_monthly_statistics()
    overdue_records = api_client.get_overdue_report()
except api_client.APIError as err:
    st.error(f"Failed to load reports: {err.message}")
    st.stop()

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("📚 Most Popular Books")
    if popular_books:
        pdf = pd.DataFrame(popular_books).sort_values("borrow_count", ascending=True)
        fig = px.bar(
            pdf,
            x="borrow_count",
            y="title",
            orientation="h",
            color="category",
            labels={"borrow_count": "Total Borrows", "title": "Book Title", "category": "Category"},
            text="borrow_count",
        )
        fig.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No borrowing data available for popular books.")

with col_right:
    st.subheader("👥 Most Active Members")
    if active_members:
        mdf = pd.DataFrame(active_members).sort_values("borrow_count", ascending=True)
        fig = px.bar(
            mdf,
            x="borrow_count",
            y="full_name",
            orientation="h",
            color="membership_status",
            labels={
                "borrow_count": "Total Borrows",
                "full_name": "Member",
                "membership_status": "Status",
            },
            text="borrow_count",
            color_discrete_map={"Active": "#047857", "Inactive": "#64748b"},
        )
        fig.update_layout(height=380, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No borrowing data available for active members.")

st.markdown("---")
st.subheader("📅 Monthly Borrowing & Return Trends")
if monthly_stats:
    tdf = pd.DataFrame(monthly_stats)
    c1, c2 = st.columns([1.6, 1])

    with c1:
        melted = tdf.melt(
            id_vars=["month"],
            value_vars=["borrowed_count", "returned_count"],
            var_name="Metric",
            value_name="Count",
        )
        melted["Metric"] = melted["Metric"].replace({
            "borrowed_count": "Borrowed",
            "returned_count": "Returned",
        })
        fig_trend = px.line(
            melted,
            x="month",
            y="Count",
            color="Metric",
            markers=True,
            labels={"month": "Month", "Count": "Transactions"},
            color_discrete_map={"Borrowed": "#1d4ed8", "Returned": "#047857"},
        )
        fig_trend.update_layout(height=340, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_trend, use_container_width=True)

    with c2:
        fig_fines = px.bar(
            tdf,
            x="month",
            y="total_fines",
            labels={"month": "Month", "total_fines": "Fines Collected (Rs.)"},
            text="total_fines",
            color_discrete_sequence=["#b45309"],
        )
        fig_fines.update_layout(height=340, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_fines, use_container_width=True)

    month_cols = {
        "month": "Month",
        "borrowed_count": "Borrowed",
        "returned_count": "Returned",
        "total_fines": "Fines Collected (Rs.)",
    }
    st.dataframe(tdf.rename(columns=month_cols), use_container_width=True, hide_index=True)
else:
    st.info("No monthly trend data recorded yet.")

st.markdown("---")
st.subheader("⏰ Overdue Books Report")
if overdue_records:
    odf = pd.DataFrame(overdue_records)
    odf["borrowing_date"] = pd.to_datetime(odf["borrowing_date"]).dt.strftime("%Y-%m-%d")
    odf["due_date"] = pd.to_datetime(odf["due_date"]).dt.strftime("%Y-%m-%d")
    overdue_cols = {
        "borrowing_id": "Loan ID",
        "book_title": "Book",
        "book_isbn": "ISBN",
        "member_name": "Member",
        "member_email": "Email",
        "borrowing_date": "Borrowed",
        "due_date": "Due Date",
        "days_overdue": "Days Overdue",
        "estimated_fine": "Est. Fine (Rs.)",
    }
    st.dataframe(odf[list(overdue_cols)].rename(columns=overdue_cols), use_container_width=True, hide_index=True)
else:
    st.success("All borrowed books are currently within their due dates.")
