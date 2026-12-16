"""
Unit Tests & Functional Verification Suite (FR-1 to FR-5 & NFR-2 to NFR-5)
Run with: python -m unittest discover -s tests -v
"""

import time
import unittest
from src.data_layer import DatabaseManager
from src.logic_layer import BusinessRuleError, RestaurantService


class TestRestaurantMVP(unittest.TestCase):
    def setUp(self) -> None:
        self.db = DatabaseManager(db_path=":memory:")
        self.db.initialize_schema()
        self.service = RestaurantService(self.db)
        self.admin = self.service.login("admin", "admin123")
        self.customer = self.service.login("bilal", "user123")
        self.other_customer = self.service.login("mohammad", "user123")

    def tearDown(self) -> None:
        self.db.close()

    # TC-01 & TC-02: FR-1 Authentication & RBAC
    def test_fr1_authentication_and_invalid_login(self) -> None:
        self.assertEqual(self.admin["role"], "Admin")
        self.assertEqual(self.customer["role"], "User")
        with self.assertRaises(BusinessRuleError):
            self.service.login("bilal", "wrong_password")

    # TC-03: FR-2 Browse & Filter Tables (Read)
    def test_fr2_browse_and_filter_tables(self) -> None:
        tables = self.service.browse_tables(party_size=4, location="VIP Booth")
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["table_number"], "T-04")

    # TC-04 & TC-05: FR-3 Book a Table (Create) & Double-Booking Prevention (NFR-4)
    def test_fr3_book_table_and_prevent_double_booking(self) -> None:
        booking = self.service.book_table(self.customer, id_table=1, res_date="2026-12-20", res_time="19:00", party_size=2)
        self.assertEqual(booking["status"], "Confirmed")
        table = self.db.get_table_by_id(1)
        self.assertEqual(table["status"], "Reserved")

        # Attempt double booking on same table
        with self.assertRaises(BusinessRuleError):
            self.service.book_table(self.other_customer, id_table=1, res_date="2026-12-20", res_time="19:00", party_size=2)

    # TC-06: FR-3 Capacity Validation (NFR-1)
    def test_fr3_reject_party_exceeding_capacity(self) -> None:
        with self.assertRaises(BusinessRuleError):
            self.service.book_table(self.customer, id_table=1, res_date="2026-12-20", res_time="20:00", party_size=6)

    # TC-07 & TC-08: FR-4 Modify & Cancel Reservation
    def test_fr4_modify_and_cancel_reservation(self) -> None:
        res = self.service.book_table(self.customer, id_table=2, res_date="2026-12-21", res_time="18:00", party_size=3)
        rid = res["id_reservation"]

        mod = self.service.modify_reservation(self.customer, rid, "2026-12-21", "20:30", 4)
        self.assertEqual(mod["status"], "Modified")

        # Unauthorized user cannot cancel another customer's booking (NFR-3)
        with self.assertRaises(BusinessRuleError):
            self.service.cancel_reservation(self.other_customer, rid)

        cancel = self.service.cancel_reservation(self.customer, rid)
        self.assertEqual(cancel["status"], "Cancelled")
        self.assertEqual(self.db.get_table_by_id(2)["status"], "Available")

    # TC-09: FR-4 Digital Waitlist Queue
    def test_fr4_join_digital_waitlist(self) -> None:
        entry = self.service.join_waitlist(self.customer, party_size=4, join_time="19:15")
        self.assertEqual(entry["queue_position"], 1)
        self.assertEqual(entry["est_wait_mins"], 15)
        self.assertEqual(entry["status"], "Waiting")

    # TC-10 & TC-11: FR-5 Admin Table CRUD & Security Guard (NFR-3)
    def test_fr5_admin_table_crud_and_rbac(self) -> None:
        with self.assertRaises(BusinessRuleError):
            self.service.admin_add_table(self.customer, "T-99", 4, "Terrace")

        created = self.service.admin_add_table(self.admin, "T-05", 8, "Family Hall")
        tid = created["id_table"]
        self.assertTrue(self.service.admin_update_table(self.admin, tid, 10, "Banquet", "Available"))
        self.assertTrue(self.service.admin_delete_table(self.admin, tid))

    # TC-12: FR-5 Seat Waitlist Customer, Occupancy Report & NFR-5 Readiness Alert
    def test_fr5_seat_waitlist_and_readiness_alert(self) -> None:
        w = self.service.join_waitlist(self.customer, party_size=2, join_time="19:30")
        alerts = self.service.check_waitlist_readiness_alerts()
        self.assertTrue(len(alerts) >= 1)
        self.assertIn("T-01", alerts[0]["ready_tables"])

        seated = self.service.admin_seat_waitlist_customer(self.admin, w["id_waitlist"], id_table=1)
        self.assertEqual(seated["status"], "Seated")
        self.assertEqual(self.db.get_table_by_id(1)["status"], "Occupied")

        report = self.service.admin_get_occupancy_report(self.admin)
        self.assertEqual(report["occupied_tables"], 1)
        self.assertEqual(report["waiting_parties"], 0)

    # TC-13: NFR-2 Performance Latency (< 3.0 seconds)
    def test_nfr2_query_performance_under_threshold(self) -> None:
        start = time.perf_counter()
        self.service.browse_tables(party_size=2)
        self.service.book_table(self.customer, id_table=3, res_date="2026-12-22", res_time="21:00", party_size=4)
        elapsed = time.perf_counter() - start
        self.assertLess(elapsed, 3.0)


if __name__ == "__main__":
    unittest.main()