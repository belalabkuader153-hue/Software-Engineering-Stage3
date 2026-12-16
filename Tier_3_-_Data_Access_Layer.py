"""
Tier 3: Data Layer (Database Persistence & Atomic CRUD Operations)
Covers 4 MVP Tables: Users, Tables, Reservations, Waitlist (FR-1 to FR-5, NFR-4).
"""

import os
import sqlite3
from typing import Any, Dict, List, Optional


class DatabaseManager:
    """Manages SQLite connection, schema initialization, and CRUD queries."""

    def __init__(self, db_path: str = "restaurant_mvp.db", schema_path: Optional[str] = None):
        self.db_path = db_path
        if schema_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            schema_path = os.path.join(base_dir, "database", "schema.sql")
        self.schema_path = schema_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")

    def initialize_schema(self) -> None:
        """Executes schema.sql to initialize the 4 normalized tables and seed data."""
        with open(self.schema_path, "r", encoding="utf-8") as f:
            sql_script = f.read()
        with self.conn:
            self.conn.executescript(sql_script)

    def close(self) -> None:
        self.conn.close()

    # -------------------- USERS (FR-1) --------------------
    def get_user_by_credentials(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        cur = self.conn.execute(
            "SELECT id_user, name_full, phone, username, role FROM Users WHERE username = ? AND password = ?",
            (username, password),
        )
        row = cur.fetchone()
        return dict(row) if row else None

    def get_user_by_id(self, id_user: int) -> Optional[Dict[str, Any]]:
        cur = self.conn.execute(
            "SELECT id_user, name_full, phone, username, role FROM Users WHERE id_user = ?",
            (id_user,),
        )
        row = cur.fetchone()
        return dict(row) if row else None

    # -------------------- TABLES (FR-2, FR-5) --------------------
    def get_tables(
        self,
        min_capacity: Optional[int] = None,
        location: Optional[str] = None,
        only_available: bool = False,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM Tables WHERE 1=1"
        params: List[Any] = []
        if only_available:
            query += " AND status = 'Available'"
        if min_capacity is not None:
            query += " AND capacity >= ?"
            params.append(min_capacity)
        if location:
            query += " AND LOWER(location) = LOWER(?)"
            params.append(location)
        query += " ORDER BY table_number ASC"
        cur = self.conn.execute(query, params)
        return [dict(r) for r in cur.fetchall()]

    def get_table_by_id(self, id_table: int) -> Optional[Dict[str, Any]]:
        cur = self.conn.execute("SELECT * FROM Tables WHERE id_table = ?", (id_table,))
        row = cur.fetchone()
        return dict(row) if row else None

    def create_table(self, table_number: str, capacity: int, location: str, status: str = "Available") -> int:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO Tables (table_number, capacity, location, status) VALUES (?, ?, ?, ?)",
                (table_number, capacity, location, status),
            )
            return int(cur.lastrowid)

    def update_table(self, id_table: int, capacity: int, location: str, status: str) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE Tables SET capacity = ?, location = ?, status = ? WHERE id_table = ?",
                (capacity, location, status, id_table),
            )
            return cur.rowcount > 0

    def delete_table(self, id_table: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM Tables WHERE id_table = ?", (id_table,))
            return cur.rowcount > 0

    # -------------------- RESERVATIONS (FR-3, FR-4) --------------------
    def is_table_booked_at(
        self, id_table: int, res_date: str, res_time: str, exclude_res_id: Optional[int] = None
    ) -> bool:
        query = """
            SELECT COUNT(*) AS cnt FROM Reservations
            WHERE id_table = ? AND res_date = ? AND res_time = ?
              AND status IN ('Confirmed', 'Modified')
        """
        params: List[Any] = [id_table, res_date, res_time]
        if exclude_res_id is not None:
            query += " AND id_reservation != ?"
            params.append(exclude_res_id)
        cur = self.conn.execute(query, params)
        return cur.fetchone()["cnt"] > 0

    def create_reservation_atomic(
        self, id_user: int, id_table: int, res_date: str, res_time: str, party_size: int
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO Reservations (id_user, id_table, res_date, res_time, party_size, status)
                VALUES (?, ?, ?, ?, ?, 'Confirmed')
                """,
                (id_user, id_table, res_date, res_time, party_size),
            )
            res_id = int(cur.lastrowid)
            self.conn.execute("UPDATE Tables SET status = 'Reserved' WHERE id_table = ?", (id_table,))
            return res_id

    def get_reservation_by_id(self, id_reservation: int) -> Optional[Dict[str, Any]]:
        cur = self.conn.execute("SELECT * FROM Reservations WHERE id_reservation = ?", (id_reservation,))
        row = cur.fetchone()
        return dict(row) if row else None

    def get_user_reservations(self, id_user: int) -> List[Dict[str, Any]]:
        cur = self.conn.execute(
            """
            SELECT r.*, t.table_number, t.location
            FROM Reservations r
            JOIN Tables t ON r.id_table = t.id_table
            WHERE r.id_user = ?
            ORDER BY r.res_date DESC, r.res_time DESC
            """,
            (id_user,),
        )
        return [dict(r) for r in cur.fetchall()]

    def update_reservation(self, id_reservation: int, res_date: str, res_time: str, party_size: int) -> bool:
        with self.conn:
            cur = self.conn.execute(
                """
                UPDATE Reservations
                SET res_date = ?, res_time = ?, party_size = ?, status = 'Modified'
                WHERE id_reservation = ? AND status IN ('Confirmed', 'Modified')
                """,
                (res_date, res_time, party_size, id_reservation),
            )
            return cur.rowcount > 0

    def cancel_reservation_atomic(self, id_reservation: int, id_table: int) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE Reservations SET status = 'Cancelled' WHERE id_reservation = ?",
                (id_reservation,),
            )
            self.conn.execute("UPDATE Tables SET status = 'Available' WHERE id_table = ?", (id_table,))
            return cur.rowcount > 0

    # -------------------- WAITLIST & REPORTS (FR-4, FR-5, NFR-5) --------------------
    def add_waitlist_entry(self, id_user: int, party_size: int, join_time: str, est_wait_mins: int) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO Waitlist (id_user, party_size, join_time, est_wait_mins, status)
                VALUES (?, ?, ?, ?, 'Waiting')
                """,
                (id_user, party_size, join_time, est_wait_mins),
            )
            return int(cur.lastrowid)

    def get_active_waitlist(self) -> List[Dict[str, Any]]:
        cur = self.conn.execute(
            """
            SELECT w.*, u.name_full, u.phone
            FROM Waitlist w
            JOIN Users u ON w.id_user = u.id_user
            WHERE w.status = 'Waiting'
            ORDER BY w.id_waitlist ASC
            """
        )
        return [dict(r) for r in cur.fetchall()]

    def get_waitlist_by_id(self, id_waitlist: int) -> Optional[Dict[str, Any]]:
        cur = self.conn.execute("SELECT * FROM Waitlist WHERE id_waitlist = ?", (id_waitlist,))
        row = cur.fetchone()
        return dict(row) if row else None

    def seat_waitlist_atomic(self, id_waitlist: int, id_table: int) -> bool:
        with self.conn:
            cur = self.conn.execute(
                "UPDATE Waitlist SET status = 'Seated' WHERE id_waitlist = ? AND status = 'Waiting'",
                (id_waitlist,),
            )
            if cur.rowcount == 0:
                return False
            self.conn.execute("UPDATE Tables SET status = 'Occupied' WHERE id_table = ?", (id_table,))
            return True

    def get_occupancy_summary(self) -> Dict[str, Any]:
        tables_cur = self.conn.execute(
            """
            SELECT
                COUNT(*) AS total_tables,
                SUM(CASE WHEN status = 'Available' THEN 1 ELSE 0 END) AS available_tables,
                SUM(CASE WHEN status = 'Reserved' THEN 1 ELSE 0 END) AS reserved_tables,
                SUM(CASE WHEN status = 'Occupied' THEN 1 ELSE 0 END) AS occupied_tables
            FROM Tables
            """
        ).fetchone()
        res_cnt = self.conn.execute(
            "SELECT COUNT(*) AS active_res FROM Reservations WHERE status IN ('Confirmed', 'Modified')"
        ).fetchone()["active_res"]
        wait_cnt = self.conn.execute(
            "SELECT COUNT(*) AS waiting_parties FROM Waitlist WHERE status = 'Waiting'"
        ).fetchone()["waiting_parties"]
        return {
            "total_tables": tables_cur["total_tables"] or 0,
            "available_tables": tables_cur["available_tables"] or 0,
            "reserved_tables": tables_cur["reserved_tables"] or 0,
            "occupied_tables": tables_cur["occupied_tables"] or 0,
            "active_reservations": res_cnt,
            "waiting_parties": wait_cnt,
        }