import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

import database


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_hostel.db"
        database.initialize_db(self.db_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def add_room(self, number: str, capacity: int) -> int:
        return database.add_room(number, "A", capacity, "Double", self.db_path)

    def add_resident(self, usn: str) -> int:
        return database.add_resident(usn, usn, "555-0100", self.db_path)

    def test_allocation_cannot_exceed_room_capacity(self) -> None:
        room_id = self.add_room("101", 1)
        first_resident = self.add_resident("STU001")
        second_resident = self.add_resident("STU002")
        database.allocate_room(room_id, first_resident, date(2026, 1, 1), self.db_path)

        with self.assertRaisesRegex(sqlite3.IntegrityError, "no vacant beds"):
            database.allocate_room(
                room_id, second_resident, date(2026, 1, 2), self.db_path
            )

    def test_failed_room_change_keeps_original_allocation_active(self) -> None:
        old_room = self.add_room("101", 1)
        full_room = self.add_room("102", 1)
        resident = self.add_resident("STU001")
        other_resident = self.add_resident("STU002")
        database.allocate_room(old_room, resident, date(2026, 1, 1), self.db_path)
        database.allocate_room(full_room, other_resident, date(2026, 1, 1), self.db_path)

        with self.assertRaisesRegex(sqlite3.IntegrityError, "no vacant beds"):
            database.change_room(resident, full_room, date(2026, 1, 5), self.db_path)

        active = database.get_active_allocations(self.db_path)
        resident_allocation = next(row for row in active if row["resident_id"] == resident)
        self.assertEqual(resident_allocation["room_id"], old_room)

    def test_checkout_releases_bed_and_occupancy_updates(self) -> None:
        room_id = self.add_room("101", 2)
        resident = self.add_resident("STU001")
        database.allocate_room(room_id, resident, date(2026, 1, 1), self.db_path)

        database.check_out(resident, date(2026, 1, 10), self.db_path)

        occupancy = database.get_room_occupancy(self.db_path)[0]
        self.assertEqual(occupancy["occupied_beds"], 0)
        self.assertEqual(occupancy["vacant_beds"], 2)

    def test_resident_cannot_have_two_active_allocations(self) -> None:
        first_room = self.add_room("101", 2)
        second_room = self.add_room("102", 2)
        resident = self.add_resident("STU001")
        database.allocate_room(first_room, resident, date(2026, 1, 1), self.db_path)

        with self.assertRaises(sqlite3.IntegrityError):
            database.allocate_room(second_room, resident, date(2026, 1, 2), self.db_path)


if __name__ == "__main__":
    unittest.main()
