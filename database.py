"""SQLite persistence and allocation rules for the hostel room app."""

from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3


DB_PATH = Path(__file__).with_name("hostel_rooms.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (
    room_id INTEGER PRIMARY KEY,
    room_number TEXT NOT NULL,
    block TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    room_type TEXT NOT NULL,
    UNIQUE (block, room_number)
);

CREATE TABLE IF NOT EXISTS residents (
    resident_id INTEGER PRIMARY KEY,
    usn TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    contact TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS allocations (
    allocation_id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms(room_id),
    resident_id INTEGER NOT NULL REFERENCES residents(resident_id),
    check_in_date TEXT NOT NULL,
    check_out_date TEXT,
    status TEXT NOT NULL CHECK (status IN ('active', 'checked_out')),
    CHECK (
        (status = 'active' AND check_out_date IS NULL)
        OR (status = 'checked_out' AND check_out_date IS NOT NULL)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS one_active_allocation_per_resident
    ON allocations(resident_id)
    WHERE status = 'active';

CREATE TRIGGER IF NOT EXISTS prevent_room_over_capacity_on_insert
BEFORE INSERT ON allocations
WHEN NEW.status = 'active'
BEGIN
    SELECT CASE
        WHEN (
            SELECT COUNT(*) FROM allocations
            WHERE room_id = NEW.room_id AND status = 'active'
        ) >= (SELECT capacity FROM rooms WHERE room_id = NEW.room_id)
        THEN RAISE(ABORT, 'Room has no vacant beds')
    END;
END;

CREATE TRIGGER IF NOT EXISTS prevent_room_over_capacity_on_update
BEFORE UPDATE OF room_id, status ON allocations
WHEN NEW.status = 'active'
BEGIN
    SELECT CASE
        WHEN (
            SELECT COUNT(*) FROM allocations
            WHERE room_id = NEW.room_id
              AND status = 'active'
              AND allocation_id != OLD.allocation_id
        ) >= (SELECT capacity FROM rooms WHERE room_id = NEW.room_id)
        THEN RAISE(ABORT, 'Room has no vacant beds')
    END;
END;

CREATE TRIGGER IF NOT EXISTS prevent_capacity_below_occupancy
BEFORE UPDATE OF capacity ON rooms
BEGIN
    SELECT CASE
        WHEN NEW.capacity < (
            SELECT COUNT(*) FROM allocations
            WHERE room_id = OLD.room_id AND status = 'active'
        )
        THEN RAISE(ABORT, 'Capacity cannot be lower than current occupancy')
    END;
END;
"""


def connect_db(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_db(db_path: str | Path = DB_PATH) -> None:
    with closing(connect_db(db_path)) as connection:
        connection.executescript(SCHEMA)


def add_room(
    room_number: str,
    block: str,
    capacity: int,
    room_type: str,
    db_path: str | Path = DB_PATH,
) -> int:
    with closing(connect_db(db_path)) as connection, connection:
        cursor = connection.execute(
            """INSERT INTO rooms (room_number, block, capacity, room_type)
               VALUES (?, ?, ?, ?)""",
            (room_number.strip(), block.strip(), capacity, room_type.strip()),
        )
        return int(cursor.lastrowid)


def add_resident(
    usn: str,
    name: str,
    contact: str,
    db_path: str | Path = DB_PATH,
) -> int:
    with closing(connect_db(db_path)) as connection, connection:
        cursor = connection.execute(
            """INSERT INTO residents (usn, name, contact)
               VALUES (?, ?, ?)""",
            (usn.strip().upper(), name.strip(), contact.strip()),
        )
        return int(cursor.lastrowid)


def allocate_room(
    room_id: int,
    resident_id: int,
    check_in_date: date,
    db_path: str | Path = DB_PATH,
) -> int:
    with closing(connect_db(db_path)) as connection, connection:
        cursor = connection.execute(
            """INSERT INTO allocations
               (room_id, resident_id, check_in_date, status)
               VALUES (?, ?, ?, 'active')""",
            (room_id, resident_id, check_in_date.isoformat()),
        )
        return int(cursor.lastrowid)


def change_room(
    resident_id: int,
    new_room_id: int,
    change_date: date,
    db_path: str | Path = DB_PATH,
) -> int:
    change_date_text = change_date.isoformat()
    with closing(connect_db(db_path)) as connection, connection:
        current = connection.execute(
            """SELECT allocation_id, room_id, check_in_date
               FROM allocations
               WHERE resident_id = ? AND status = 'active'""",
            (resident_id,),
        ).fetchone()
        if current is None:
            raise ValueError("Resident has no active room allocation.")
        if current["room_id"] == new_room_id:
            raise ValueError("Resident is already allocated to that room.")
        if change_date_text < current["check_in_date"]:
            raise ValueError("Change date cannot be before the current check-in date.")

        connection.execute(
            """UPDATE allocations
               SET status = 'checked_out', check_out_date = ?
               WHERE allocation_id = ?""",
            (change_date_text, current["allocation_id"]),
        )
        cursor = connection.execute(
            """INSERT INTO allocations
               (room_id, resident_id, check_in_date, status)
               VALUES (?, ?, ?, 'active')""",
            (new_room_id, resident_id, change_date_text),
        )
        return int(cursor.lastrowid)


def check_out(
    resident_id: int,
    check_out_date: date,
    db_path: str | Path = DB_PATH,
) -> None:
    with closing(connect_db(db_path)) as connection, connection:
        current = connection.execute(
            """SELECT allocation_id, check_in_date
               FROM allocations
               WHERE resident_id = ? AND status = 'active'""",
            (resident_id,),
        ).fetchone()
        if current is None:
            raise ValueError("Resident has no active room allocation.")
        if check_out_date.isoformat() < current["check_in_date"]:
            raise ValueError("Check-out date cannot be before the check-in date.")
        connection.execute(
            """UPDATE allocations
               SET status = 'checked_out', check_out_date = ?
               WHERE allocation_id = ?""",
            (check_out_date.isoformat(), current["allocation_id"]),
        )


def get_rooms(db_path: str | Path = DB_PATH) -> list[sqlite3.Row]:
    with closing(connect_db(db_path)) as connection:
        return connection.execute(
            "SELECT room_id, room_number, block, capacity, room_type "
            "FROM rooms ORDER BY block, room_number"
        ).fetchall()


def get_residents_without_active_allocation(
    db_path: str | Path = DB_PATH,
) -> list[sqlite3.Row]:
    with closing(connect_db(db_path)) as connection:
        return connection.execute(
            """SELECT r.resident_id, r.usn, r.name
               FROM residents AS r
               WHERE NOT EXISTS (
                   SELECT 1 FROM allocations AS a
                   WHERE a.resident_id = r.resident_id AND a.status = 'active'
               )
               ORDER BY r.name"""
        ).fetchall()


def get_active_allocations(db_path: str | Path = DB_PATH) -> list[sqlite3.Row]:
    with closing(connect_db(db_path)) as connection:
        return connection.execute(
            """SELECT r.resident_id, r.usn, r.name, a.room_id,
                      rm.room_number, rm.block, a.check_in_date
               FROM allocations AS a
               JOIN residents AS r ON r.resident_id = a.resident_id
               JOIN rooms AS rm ON rm.room_id = a.room_id
               WHERE a.status = 'active'
               ORDER BY r.name"""
        ).fetchall()


def search_residents(
    query: str, db_path: str | Path = DB_PATH
) -> list[sqlite3.Row]:
    search_term = f"%{query.strip()}%"
    with closing(connect_db(db_path)) as connection:
        return connection.execute(
            """SELECT r.usn, r.name, r.contact, rm.room_number, rm.block,
                      a.check_in_date, a.status
               FROM residents AS r
               LEFT JOIN allocations AS a
                   ON a.resident_id = r.resident_id AND a.status = 'active'
               LEFT JOIN rooms AS rm ON rm.room_id = a.room_id
               WHERE r.usn LIKE ? OR r.name LIKE ?
               ORDER BY r.name""",
            (search_term, search_term),
        ).fetchall()


def get_room_occupancy(db_path: str | Path = DB_PATH) -> list[sqlite3.Row]:
    with closing(connect_db(db_path)) as connection:
        return connection.execute(
            """SELECT rm.room_id, rm.room_number, rm.block, rm.capacity,
                      rm.room_type,
                      COUNT(a.allocation_id) AS occupied_beds,
                      rm.capacity - COUNT(a.allocation_id) AS vacant_beds
               FROM rooms AS rm
               LEFT JOIN allocations AS a
                   ON a.room_id = rm.room_id AND a.status = 'active'
               GROUP BY rm.room_id
               ORDER BY rm.block, rm.room_number"""
        ).fetchall()
