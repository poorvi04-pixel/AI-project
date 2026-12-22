"""Streamlit interface for hostel room allocation."""

from datetime import date
import sqlite3

import pandas as pd
import streamlit as st

import database


st.set_page_config(page_title="Hostel Room Allocation", page_icon="🏠", layout="wide")
database.initialize_db()

st.title("Hostel Room Allocation System")
st.caption("Manage rooms, resident records, allocations, room changes, and occupancy.")

rooms = database.get_rooms()
residents_without_room = database.get_residents_without_active_allocation()
active_allocations = database.get_active_allocations()
room_occupancy = database.get_room_occupancy()

tab_rooms, tab_residents, tab_allocations, tab_search, tab_occupancy = st.tabs(
    ["Rooms", "Residents", "Allocate / Change", "Search", "Occupancy"]
)

with tab_rooms:
    st.subheader("Add a room")
    with st.form("add_room_form", clear_on_submit=True):
        room_number = st.text_input("Room number")
        block = st.text_input("Block")
        capacity = st.number_input("Bed capacity", min_value=1, max_value=100, value=2)
        room_type = st.selectbox("Room type", ["Single", "Double", "Triple", "Dormitory", "Other"])
        add_room_submitted = st.form_submit_button("Add room")
    if add_room_submitted:
        if not room_number.strip() or not block.strip():
            st.error("Room number and block are required.")
        else:
            try:
                database.add_room(room_number, block, int(capacity), room_type)
            except sqlite3.IntegrityError as error:
                st.error(f"Could not add room: {error}")
            else:
                st.success("Room added.")
                st.rerun()

    st.subheader("Room list")
    if rooms:
        st.dataframe(
            pd.DataFrame([dict(room) for room in rooms]),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No rooms yet. Add a room to get started.")

with tab_residents:
    st.subheader("Add a resident")
    with st.form("add_resident_form", clear_on_submit=True):
        usn = st.text_input("USN")
        resident_name = st.text_input("Full name")
        contact = st.text_input("Contact number")
        add_resident_submitted = st.form_submit_button("Add resident")
    if add_resident_submitted:
        if not usn.strip() or not resident_name.strip() or not contact.strip():
            st.error("USN, name, and contact number are required.")
        else:
            try:
                database.add_resident(usn, resident_name, contact)
            except sqlite3.IntegrityError as error:
                st.error(f"Could not add resident: {error}")
            else:
                st.success("Resident added.")
                st.rerun()

    st.subheader("Residents ready for allocation")
    if residents_without_room:
        st.dataframe(
            pd.DataFrame([dict(resident) for resident in residents_without_room]),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No residents are waiting for an allocation.")

with tab_allocations:
    st.subheader("Allocate a room")
    vacant_rooms = [room for room in room_occupancy if room["vacant_beds"] > 0]
    if not residents_without_room:
        st.info("Add a resident without an active allocation before allocating a room.")
    elif not vacant_rooms:
        st.info("No vacant beds are currently available.")
    else:
        resident_options = {
            f'{resident["name"]} ({resident["usn"]})': resident["resident_id"]
            for resident in residents_without_room
        }
        room_options = {
            f'{room["block"]} / Room {room["room_number"]} '
            f'({room["vacant_beds"]} vacant)': room["room_id"]
            for room in vacant_rooms
        }
        with st.form("allocate_form"):
            selected_resident = st.selectbox("Resident", list(resident_options))
            selected_room = st.selectbox("Room", list(room_options))
            allocation_date = st.date_input("Check-in date", value=date.today())
            allocate_submitted = st.form_submit_button("Allocate room")
        if allocate_submitted:
            try:
                database.allocate_room(
                    room_options[selected_room],
                    resident_options[selected_resident],
                    allocation_date,
                )
            except sqlite3.IntegrityError as error:
                st.error(f"Could not allocate room: {error}")
            else:
                st.success("Room allocated.")
                st.rerun()

    st.divider()
    st.subheader("Change room or check out")
    if not active_allocations:
        st.info("There are no active allocations to change or check out.")
    else:
        active_options = {
            f'{allocation["name"]} ({allocation["usn"]}) — '
            f'{allocation["block"]} / Room {allocation["room_number"]}':
            allocation
            for allocation in active_allocations
        }
        action = st.radio(
            "Action", ["Change room", "Check out"], horizontal=True
        )
        with st.form("change_or_checkout_form"):
            selected_allocation_label = st.selectbox(
                "Active resident", list(active_options)
            )
            action_date = st.date_input("Effective date", value=date.today())
            change_room_options = {
                f'{room["block"]} / Room {room["room_number"]} '
                f'({room["vacant_beds"]} vacant)': room["room_id"]
                for room in vacant_rooms
                if room["room_id"] != active_options[selected_allocation_label]["room_id"]
            }
            if action == "Change room":
                if change_room_options:
                    selected_new_room = st.selectbox(
                        "New room", list(change_room_options)
                    )
                else:
                    st.info("No other rooms have vacant beds.")
                    selected_new_room = None
            else:
                selected_new_room = None
            action_submitted = st.form_submit_button(
                "Confirm room change" if action == "Change room" else "Confirm check-out",
                disabled=action == "Change room" and not change_room_options,
            )
        if action_submitted:
            resident_id = active_options[selected_allocation_label]["resident_id"]
            try:
                if action == "Change room" and selected_new_room is not None:
                    database.change_room(
                        resident_id,
                        change_room_options[selected_new_room],
                        action_date,
                    )
                elif action == "Check out":
                    database.check_out(resident_id, action_date)
            except (sqlite3.IntegrityError, ValueError) as error:
                st.error(f"Could not complete the request: {error}")
            else:
                st.success("Room change recorded." if action == "Change room" else "Resident checked out.")
                st.rerun()

with tab_search:
    st.subheader("Search for a resident")
    search_query = st.text_input("Search by USN or name")
    if search_query.strip():
        search_results = database.search_residents(search_query)
        if search_results:
            display_rows = []
            for result in search_results:
                row = dict(result)
                row["allocation_status"] = (
                    "Allocated" if row["room_number"] is not None else "No active room"
                )
                display_rows.append(row)
            st.dataframe(
                pd.DataFrame(display_rows),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No matching residents found.")

with tab_occupancy:
    st.subheader("Vacant beds and room occupancy")
    if room_occupancy:
        occupancy_df = pd.DataFrame([dict(room) for room in room_occupancy])
        total_capacity = int(occupancy_df["capacity"].sum())
        total_occupied = int(occupancy_df["occupied_beds"].sum())
        total_vacant = int(occupancy_df["vacant_beds"].sum())
        metric_columns = st.columns(3)
        metric_columns[0].metric("Total beds", total_capacity)
        metric_columns[1].metric("Occupied beds", total_occupied)
        metric_columns[2].metric("Vacant beds", total_vacant)

        block_occupancy = (
            occupancy_df.groupby("block", as_index=False)[
                ["capacity", "occupied_beds", "vacant_beds"]
            ]
            .sum()
            .rename(columns={"capacity": "total_beds"})
        )
        block_occupancy["occupancy_percent"] = (
            block_occupancy["occupied_beds"] / block_occupancy["total_beds"] * 100
        ).round(1)
        st.markdown("**Block-wise occupancy**")
        st.dataframe(block_occupancy, use_container_width=True, hide_index=True)
        st.markdown("**Room-wise occupancy**")
        st.dataframe(occupancy_df, use_container_width=True, hide_index=True)
    else:
        st.info("Add rooms to see vacant beds and block-wise occupancy.")
