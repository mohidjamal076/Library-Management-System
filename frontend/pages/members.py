import pandas as pd
import streamlit as st

import api_client

st.title("👥 Member Management")
st.caption("Register, search, update, and manage library members.")

col_search, col_status = st.columns([3, 1.2])
with col_search:
    search_query = st.text_input("Search members", placeholder="Name, email, or phone number...")
with col_status:
    status_filter = st.selectbox("Status", ["All", "Active", "Inactive"])

try:
    data = api_client.list_members(
        limit=200,
        search=search_query.strip() or None,
        membership_status=None if status_filter == "All" else status_filter,
    )
    members = data.get("items", [])
    total = data.get("total", len(members))
except api_client.APIError as err:
    st.error(f"Failed to load members: {err.message}")
    st.stop()

st.markdown(f"**Showing {len(members)} of {total} member(s)**")
if members:
    df = pd.DataFrame(members)
    df["registration_date"] = pd.to_datetime(df["registration_date"]).dt.strftime("%Y-%m-%d")
    columns = {
        "id": "ID",
        "full_name": "Full Name",
        "email": "Email",
        "phone_number": "Phone",
        "registration_date": "Registered",
        "membership_status": "Status",
    }
    st.dataframe(df[list(columns)].rename(columns=columns), use_container_width=True, hide_index=True)
else:
    st.info("No members found.")

st.markdown("---")
tab_add, tab_edit, tab_delete = st.tabs(["➕ Register Member", "✏️ Update Member", "🗑️ Delete Member"])
member_options = {f"[{m['id']}] {m['full_name']} ({m['email']})": m for m in members}

with tab_add:
    with st.form("add_member_form", clear_on_submit=True):
        left, right = st.columns(2)
        with left:
            full_name = st.text_input("Full Name *")
            email = st.text_input("Email *", placeholder="member@example.com")
        with right:
            phone = st.text_input("Phone Number *", placeholder="+92-300-0000000")
            m_status = st.selectbox("Membership Status", ["Active", "Inactive"])
        submitted = st.form_submit_button("Register Member", type="primary")

    if submitted:
        if not all([full_name.strip(), email.strip(), phone.strip()]):
            st.error("All fields are required.")
        else:
            try:
                created = api_client.create_member({
                    "full_name": full_name.strip(),
                    "email": email.strip(),
                    "phone_number": phone.strip(),
                    "membership_status": m_status,
                })
                st.success(f"Registered '{created['full_name']}' (ID {created['id']}).")
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)

with tab_edit:
    if not members:
        st.info("No members available to update.")
    else:
        sel_label = st.selectbox("Select member to update", list(member_options))
        sel_mem = member_options[sel_label]

        with st.form("edit_member_form"):
            left, right = st.columns(2)
            with left:
                u_name = st.text_input("Full Name", value=sel_mem["full_name"])
                u_email = st.text_input("Email", value=sel_mem["email"])
            with right:
                u_phone = st.text_input("Phone Number", value=sel_mem["phone_number"])
                u_status = st.selectbox(
                    "Membership Status",
                    ["Active", "Inactive"],
                    index=0 if sel_mem["membership_status"] == "Active" else 1,
                )
            save_btn = st.form_submit_button("Save Changes", type="primary")

        if save_btn:
            try:
                updated = api_client.update_member(sel_mem["id"], {
                    "full_name": u_name.strip(),
                    "email": u_email.strip(),
                    "phone_number": u_phone.strip(),
                    "membership_status": u_status,
                })
                st.success(f"Updated '{updated['full_name']}' ({updated['membership_status']}).")
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)

with tab_delete:
    if not members:
        st.info("No members available to delete.")
    else:
        del_label = st.selectbox("Select member to delete", list(member_options), key="del_mem_sel")
        del_mem = member_options[del_label]
        st.warning("Members with unreturned or historical borrowing records cannot be deleted.")
        if st.button("Delete Selected Member", type="primary"):
            try:
                api_client.delete_member(del_mem["id"])
                st.success(f"Deleted '{del_mem['full_name']}'.")
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)
