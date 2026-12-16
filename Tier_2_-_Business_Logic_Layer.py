"""
Tier 2: Business Logic / Application Layer
Enforces validation, RBAC security (NFR-3), double-booking prevention (NFR-4),
and readiness alerts (NFR-5) across FR-1 through FR-5.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from src.data_layer import DatabaseManager


class BusinessRuleError(Exception):
    """Raised when a domain rule, validation check, or RBAC guard fails."""


class RestaurantService:
    """Encapsulates all business rules for the Restaurant Reservation & Waitlist MVP."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    # -------------------- FR-1: Authentication & Role Check --------------------
    def login(self, username: str, password: str) -> Dict[str, Any]:
        if not username or not password:
            raise BusinessRuleError("Username and password are required.")
        user = self.db.get_user_by_credentials(username.strip(), password)
        if not user:
            raise BusinessRuleError("Invalid username or password.")
        return user

    def _require_admin(self, actor: Dict[str, Any]) -> None:
        if not actor or actor.get("role") != "Admin":
            raise BusinessRuleError("Unauthorized: Admin privileges required (NFR-3).")

    # -------------------- FR-2: Browse & Search Tables --------------------
    def browse_tables(
        self,
        res_date: Optional[str] = None,
        res_time: Optional[str] = None,
        party_size: Optional[int] = None,
        location: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if party_size is not None and party_size <= 0:
            raise BusinessRuleError("Party size must be greater than zero.")

        candidates = self.db.get_tables(
            min_capacity=party_size,
            location=location,
            only_available=True,
        )
        if res_date and res_time:
            candidates = [
                t for t in candidates if not self.db.is_table_booked_at(t["id_table"], res_date, res_time)
            ]
        return candidates

    # -------------------- FR-3: Book a Table (Create) --------------------
    def book_table(
        self,
        actor: Dict[str, Any],
        id_table: int,
        res_date: str,
        res_time: str,
        party_size: int,
    ) -> Dict[str, Any]:
        if not actor:
            raise BusinessRuleError("Authentication required to create a reservation.")
        if party_size <= 0:
            raise BusinessRuleError("Party size must be at least 1 guest.")
        if not res_date or not res_time:
            raise BusinessRuleError("Reservation date and time slot are required.")

        table = self.db.get_table_by_id(id_table)
        if not table:
            raise BusinessRuleError("Selected table does not exist.")
        if party_size > table["capacity"]:
            raise BusinessRuleError(
                f"Party size ({party_size}) exceeds table {table['table_number']} capacity ({table['capacity']})."
            )
        if table["status"] != "Available" or self.db.is_table_booked_at(id_table, res_date, res_time):
            raise BusinessRuleError(
                f"Table {table['table_number']} is already reserved or unavailable for {res_date} at {res_time}."
            )

        res_id = self.db.create_reservation_atomic(
            id_user=actor["id_user"],
            id_table=id_table,
            res_date=res_date,
            res_time=res_time,
            party_size=party_size,
        )
        return {
            "id_reservation": res_id,
            "table_number": table["table_number"],
            "status": "Confirmed",
            "message": f"Reservation #{res_id} confirmed for table {table['table_number']}.",
        }

    # -------------------- FR-4: Modify/Cancel Booking & Join Waitlist --------------------
    def modify_reservation(
        self,
        actor: Dict[str, Any],
        id_reservation: int,
        new_date: str,
        new_time: str,
        new_party_size: int,
    ) -> Dict[str, Any]:
        reservation = self.db.get_reservation_by_id(id_reservation)
        if not reservation:
            raise BusinessRuleError("Reservation record not found.")
        if actor["role"] != "Admin" and reservation["id_user"] != actor["id_user"]:
            raise BusinessRuleError("Access denied: You can only modify your own reservations (NFR-3).")
        if reservation["status"] == "Cancelled":
            raise BusinessRuleError("Cancelled reservations cannot be modified.")
        if new_party_size <= 0:
            raise BusinessRuleError("Party size must be greater than zero.")

        table = self.db.get_table_by_id(reservation["id_table"])
        if table and new_party_size > table["capacity"]:
            raise BusinessRuleError("Updated party size exceeds assigned table capacity.")
        if self.db.is_table_booked_at(
            reservation["id_table"], new_date, new_time, exclude_res_id=id_reservation
        ):
            raise BusinessRuleError("Table is already booked for the requested new time slot.")

        self.db.update_reservation(id_reservation, new_date, new_time, new_party_size)
        return {"id_reservation": id_reservation, "status": "Modified"}

    def cancel_reservation(self, actor: Dict[str, Any], id_reservation: int) -> Dict[str, Any]:
        reservation = self.db.get_reservation_by_id(id_reservation)
        if not reservation:
            raise BusinessRuleError("Reservation record not found.")
        if actor["role"] != "Admin" and reservation["id_user"] != actor["id_user"]:
            raise BusinessRuleError("Access denied: You can only cancel your own reservations (NFR-3).")
        if reservation["status"] == "Cancelled":
            raise BusinessRuleError("Reservation is already cancelled.")

        self.db.cancel_reservation_atomic(id_reservation, reservation["id_table"])
        readiness = self.check_waitlist_readiness_alerts()
        return {
            "id_reservation": id_reservation,
            "status": "Cancelled",
            "readiness_alerts": readiness,
        }

    def join_waitlist(self, actor: Dict[str, Any], party_size: int, join_time: Optional[str] = None) -> Dict[str, Any]:
        if not actor:
            raise BusinessRuleError("Authentication required to join the waitlist.")
        if party_size <= 0:
            raise BusinessRuleError("Party size must be at least 1 guest.")

        current_queue = self.db.get_active_waitlist()
        position = len(current_queue) + 1
        est_wait = position * 15
        timestamp = join_time or datetime.now().strftime("%H:%M")

        wait_id = self.db.add_waitlist_entry(actor["id_user"], party_size, timestamp, est_wait)
        return {
            "id_waitlist": wait_id,
            "queue_position": position,
            "est_wait_mins": est_wait,
            "status": "Waiting",
        }

    # -------------------- FR-5 & NFR-5: Admin CRUD, Seating & Reports --------------------
    def admin_add_table(
        self, actor: Dict[str, Any], table_number: str, capacity: int, location: str
    ) -> Dict[str, Any]:
        self._require_admin(actor)
        if not table_number or not location or capacity <= 0:
            raise BusinessRuleError("Valid table number, positive capacity, and location are required.")
        try:
            table_id = self.db.create_table(table_number.strip(), capacity, location.strip())
        except Exception as exc:
            raise BusinessRuleError(f"Could not create table '{table_number}': {exc}") from exc
        return {"id_table": table_id, "table_number": table_number.strip(), "status": "Available"}

    def admin_update_table(
        self, actor: Dict[str, Any], id_table: int, capacity: int, location: str, status: str
    ) -> bool:
        self._require_admin(actor)
        if capacity <= 0 or status not in ("Available", "Reserved", "Occupied"):
            raise BusinessRuleError("Invalid table capacity or status.")
        if not self.db.update_table(id_table, capacity, location, status):
            raise BusinessRuleError("Target table not found.")
        return True

    def admin_delete_table(self, actor: Dict[str, Any], id_table: int) -> bool:
        self._require_admin(actor)
        try:
            deleted = self.db.delete_table(id_table)
        except Exception as exc:
            raise BusinessRuleError("Cannot delete table linked to existing reservations.") from exc
        if not deleted:
            raise BusinessRuleError("Target table not found.")
        return True

    def admin_seat_waitlist_customer(
        self, actor: Dict[str, Any], id_waitlist: int, id_table: int
    ) -> Dict[str, Any]:
        self._require_admin(actor)
        entry = self.db.get_waitlist_by_id(id_waitlist)
        table = self.db.get_table_by_id(id_table)
        if not entry or entry["status"] != "Waiting":
            raise BusinessRuleError("Waitlist entry is invalid or no longer waiting.")
        if not table or table["status"] != "Available":
            raise BusinessRuleError("Selected table is not currently available.")
        if entry["party_size"] > table["capacity"]:
            raise BusinessRuleError("Table capacity is smaller than waitlist party size.")

        self.db.seat_waitlist_atomic(id_waitlist, id_table)
        return {"id_waitlist": id_waitlist, "id_table": id_table, "status": "Seated"}

    def check_waitlist_readiness_alerts(self) -> List[Dict[str, Any]]:
        """NFR-5: Flags waiting parties that match a currently available table."""
        available_tables = self.db.get_tables(only_available=True)
        waiting_list = self.db.get_active_waitlist()
        alerts: List[Dict[str, Any]] = []
        for entry in waiting_list:
            matching = [t["table_number"] for t in available_tables if t["capacity"] >= entry["party_size"]]
            if matching:
                alerts.append(
                    {
                        "id_waitlist": entry["id_waitlist"],
                        "customer_name": entry["name_full"],
                        "party_size": entry["party_size"],
                        "ready_tables": matching,
                        "badge": f"READY: Table {', '.join(matching)} available",
                    }
                )
        return alerts

    def admin_get_occupancy_report(self, actor: Dict[str, Any]) -> Dict[str, Any]:
        self._require_admin(actor)
        report = self.db.get_occupancy_summary()
        report["readiness_alerts"] = self.check_waitlist_readiness_alerts()
        return report