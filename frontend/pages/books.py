import pandas as pd
import streamlit as st

import api_client

user = st.session_state.get("user") or {}
is_admin = user.get("role") == "admin"

st.title("📘 Book Catalog Management")
if is_admin:
    st.caption("Admin mode: Search, add, update, and remove books.")
else:
    st.caption("Staff mode: View and search available books (read-only).")

# Filters
col_search, col_cat, col_avail = st.columns([2.5, 1.5, 1])
with col_search:
    search_query = st.text_input("Search books", placeholder="Title, author, ISBN, category, or publisher...")
with col_cat:
    category_filter = st.text_input("Filter by category", placeholder="e.g. Software Engineering")
with col_avail:
    st.write("")
    available_only = st.checkbox("Available only")

try:
    data = api_client.list_books(
        limit=200,
        search=search_query.strip() or None,
        category=category_filter.strip() or None,
        available_only=available_only,
    )
    books = data.get("items", [])
    total = data.get("total", len(books))
except api_client.APIError as err:
    st.error(f"Failed to load books: {err.message}")
    st.stop()

st.markdown(f"**Showing {len(books)} of {total} book(s)**")
if books:
    columns = {
        "id": "ID",
        "isbn": "ISBN",
        "title": "Title",
        "author": "Author",
        "category": "Category",
        "publisher": "Publisher",
        "total_copies": "Total",
        "available_copies": "Available",
    }
    df = pd.DataFrame(books)[list(columns)].rename(columns=columns)
    st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.info("No books match your search criteria.")

# Only admins can add/edit/delete books
if not is_admin:
    st.stop()

st.markdown("---")
tab_add, tab_edit, tab_delete = st.tabs(["➕ Add Book", "✏️ Update Book", "🗑️ Delete Book"])
book_options = {f"[{b['id']}] {b['title']} ({b['isbn']})": b for b in books}

with tab_add:
    with st.form("add_book_form", clear_on_submit=True):
        left, right = st.columns(2)
        with left:
            isbn = st.text_input("ISBN *", placeholder="978-0134685991")
            title = st.text_input("Title *")
            author = st.text_input("Author *")
        with right:
            category = st.text_input("Category *", placeholder="Computer Science")
            publisher = st.text_input("Publisher *")
            total_copies = st.number_input("Total Copies *", min_value=1, value=1, step=1)
        submitted = st.form_submit_button("Add Book", type="primary")

    if submitted:
        fields = [isbn.strip(), title.strip(), author.strip(), category.strip(), publisher.strip()]
        if not all(fields):
            st.error("All fields are required.")
        else:
            try:
                created = api_client.create_book({
                    "isbn": isbn.strip(),
                    "title": title.strip(),
                    "author": author.strip(),
                    "category": category.strip(),
                    "publisher": publisher.strip(),
                    "total_copies": int(total_copies),
                })
                st.success(f"Added '{created['title']}' (ID {created['id']}).")
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)

with tab_edit:
    if not books:
        st.info("No books available to edit.")
    else:
        selected_label = st.selectbox("Select book to update", list(book_options))
        selected_book = book_options[selected_label]
        borrowed_count = selected_book["total_copies"] - selected_book["available_copies"]

        with st.form("edit_book_form"):
            left, right = st.columns(2)
            with left:
                u_isbn = st.text_input("ISBN", value=selected_book["isbn"])
                u_title = st.text_input("Title", value=selected_book["title"])
                u_author = st.text_input("Author", value=selected_book["author"])
            with right:
                u_category = st.text_input("Category", value=selected_book["category"])
                u_publisher = st.text_input("Publisher", value=selected_book["publisher"])
                u_total = st.number_input(
                    f"Total Copies (currently borrowed: {borrowed_count})",
                    min_value=0,
                    value=int(selected_book["total_copies"]),
                    step=1,
                )
            save_btn = st.form_submit_button("Save Changes", type="primary")

        if save_btn:
            try:
                updated = api_client.update_book(selected_book["id"], {
                    "isbn": u_isbn.strip(),
                    "title": u_title.strip(),
                    "author": u_author.strip(),
                    "category": u_category.strip(),
                    "publisher": u_publisher.strip(),
                    "total_copies": int(u_total),
                })
                st.success(
                    f"Updated '{updated['title']}' — {updated['available_copies']}/{updated['total_copies']} available."
                )
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)

with tab_delete:
    if not books:
        st.info("No books available to delete.")
    else:
        del_label = st.selectbox("Select book to delete", list(book_options), key="del_book_sel")
        del_book = book_options[del_label]
        st.warning(
            "Books with unreturned or historical borrowing records cannot be deleted "
            "due to referential integrity constraints."
        )
        if st.button("Delete Selected Book", type="primary"):
            try:
                api_client.delete_book(del_book["id"])
                st.success(f"Deleted '{del_book['title']}'.")
                st.rerun()
            except api_client.APIError as err:
                st.error(err.message)
