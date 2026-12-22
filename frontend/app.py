import streamlit as st

import api_client

st.set_page_config(
    page_title="Library Management System",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 2rem;
    }
    .lms-card {
        background: #ffffff;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        padding: 1.1rem 1.25rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
        margin-bottom: 0.75rem;
    }
    .lms-kpi-label {
        font-size: 0.8rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #64748b;
        margin-bottom: 0.35rem;
    }
    .lms-kpi-value {
        font-size: 1.85rem;
        font-weight: 700;
        color: #0f172a;
        line-height: 1.1;
    }
    .lms-kpi-sub {
        font-size: 0.78rem;
        color: #64748b;
        margin-top: 0.3rem;
    }
    .lms-role-badge {
        display: inline-block;
        padding: 0.18rem 0.6rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        background: #e0e7ff;
        color: #3730a3;
        letter-spacing: 0.04em;
    }
    .lms-role-admin {
        background: #fee2e2;
        color: #991b1b;
    }
    .lms-login-header {
        text-align: center;
        margin-bottom: 1.5rem;
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def init_session():
    st.session_state.setdefault("access_token", None)
    st.session_state.setdefault("user", None)


def show_login_page():
    st.markdown("<div style='height: 3rem;'></div>", unsafe_allow_html=True)
    _, center, _ = st.columns([1.2, 1.4, 1.2])

    with center:
        st.markdown(
            """
            <div class="lms-login-header">
                <h1>📚 Library Management System</h1>
                <p style="color:#64748b;">Sign in to manage books, members, borrowing, and analytics</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. admin or staff")
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

        if submitted:
            clean_user = username.strip()
            if not clean_user or not password:
                st.error("Please enter both username and password.")
            else:
                try:
                    data = api_client.login(clean_user, password)
                    st.session_state.access_token = data["access_token"]
                    st.session_state.user = data["user"]
                    st.rerun()
                except api_client.APIError as err:
                    st.error(err.message)

        with st.expander("Default demo credentials"):
            st.markdown(
                "- **Admin:** `admin` / `admin123` (full catalog + user registration + staff access)\n"
                "- **Staff:** `staff` / `staff123` (members, borrowing, returns, catalog view, reports)"
            )
        st.caption(f"Backend API: `{api_client.API_BASE_URL}`")


def show_sidebar_footer():
    user = st.session_state.user or {}
    role = user.get("role", "staff")
    badge_cls = "lms-role-badge lms-role-admin" if role == "admin" else "lms-role-badge"

    with st.sidebar:
        st.markdown("---")
        st.markdown(
            f"**{user.get('full_name', 'User')}**  \n"
            f"`@{user.get('username', '')}` &nbsp; "
            f"<span class='{badge_cls}'>{role}</span>",
            unsafe_allow_html=True,
        )

        if role == "admin":
            with st.expander("Register System User"):
                with st.form("sidebar_register_user", clear_on_submit=True):
                    new_username = st.text_input("Username")
                    new_full_name = st.text_input("Full Name")
                    new_password = st.text_input("Password", type="password")
                    new_role = st.selectbox("Role", ["staff", "admin"])
                    create_btn = st.form_submit_button("Create Account", use_container_width=True)

                if create_btn:
                    if not new_username or not new_full_name or len(new_password) < 6:
                        st.error("Provide username, full name, and password (6+ chars).")
                    else:
                        try:
                            created = api_client.register_user(
                                new_username.strip(),
                                new_full_name.strip(),
                                new_password,
                                new_role,
                            )
                            st.success(f"Created {created['role']} user '{created['username']}'.")
                        except api_client.APIError as err:
                            st.error(err.message)

        if st.button("Sign Out", use_container_width=True):
            st.session_state.access_token = None
            st.session_state.user = None
            st.rerun()


def main():
    init_session()

    if not st.session_state.access_token or not st.session_state.user:
        show_login_page()
        return

    pages = [
        st.Page("pages/dashboard.py", title="Dashboard", icon="📊", default=True),
        st.Page("pages/books.py", title="Books", icon="📘"),
        st.Page("pages/members.py", title="Members", icon="👥"),
        st.Page("pages/borrowing.py", title="Borrow & Return", icon="🔄"),
        st.Page("pages/reports.py", title="Reports", icon="📈"),
    ]
    nav = st.navigation(pages)
    show_sidebar_footer()
    nav.run()


if __name__ == "__main__":
    main()
