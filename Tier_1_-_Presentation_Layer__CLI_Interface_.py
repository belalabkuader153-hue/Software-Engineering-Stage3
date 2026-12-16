"""
Tier 1: Presentation Layer (Interactive Console Interface)
Provides role-specific menus for Customer (User) and Restaurant Manager (Admin)
covering FR-1 through FR-5 with clear feedback banners (NFR-1).
"""

import os
from src.data_layer import DatabaseManager
from src.logic_layer import BusinessRuleError, RestaurantService


def run_cli() -> None:
    db_file = "restaurant_mvp.db"
    is_new = not os.path.exists(db_file)
    db = DatabaseManager(db_path=db_file)
    if is_new:
        db.initialize_schema()

    service = RestaurantService(db)
    print("=" * 64)
    print(" Restaurant Table Reservation & Waitlist Management System (MVP)")
    print(" Idea #15 | Section S1 | Al al-Bayt University (901341)")
    print("=" * 64)

    while True:
        print("\n[1] Sign In (FR-1)   [0] Exit")
        choice = input("Select option: ").strip()
        if choice == "0":
            db.close()
            print("System closed.")
            break
        if choice != "1":
            print("[ERROR] Invalid option.")
            continue

        username = input("Username: ").strip()
        password = input("Password: ").strip()
        try:
            user = service.login(username, password)
            print(f"\n[SUCCESS] Welcome, {user['name_full']} (Role: {user['role']})")
            if user["role"] == "Admin":
                _admin_menu(service, user)
            else:
                _customer_menu(service, user)
        except BusinessRuleError as err:
            print(f"[ERROR] {err}")


def _customer_menu(service: RestaurantService, user: dict) -> None:
    while True:
        print("\n--- Customer Dashboard (FR-2 to FR-4) ---")
        print("[1] Browse & Filter Available Tables (FR-2)")
        print("[2] Book a Table (FR-3)")
        print("[3] View / Modify / Cancel My Reservations (FR-4)")
        print("[4] Join Digital Waitlist (FR-4)")
        print("[0] Logout")
        choice = input("Select action: ").strip()

        try:
            if choice == "0":
                break
            elif choice == "1":
                date_in = input("Date (YYYY-MM-DD, optional): ").strip() or None
                time_in = input("Time (HH:MM, optional): ").strip() or None
                size_raw = input("Party Size (optional): ").strip()
                size_in = int(size_raw) if size_raw else None
                loc_in = input("Zone/Location (optional): ").strip() or None
                tables = service.browse_tables(date_in, time_in, size_in, loc_in)
                if not tables:
                    print("[INFO] No matching available tables. You may join the Digital Waitlist.")
                for t in tables:
                    print(
                        f"  ID:{t['id_table']} | {t['table_number']} | Seats:{t['capacity']} | "
                        f"Zone:{t['location']} | Status:{t['status']}"
                    )
            elif choice == "2":
                id_table = int(input("Table ID: ").strip())
                res_date = input("Date (YYYY-MM-DD): ").strip()
                res_time = input("Time (HH:MM): ").strip()
                party_size = int(input("Party Size: ").strip())
                res = service.book_table(user, id_table, res_date, res_time, party_size)
                print(f"[SUCCESS] {res['message']}")
            elif choice == "3":
                my_res = service.db.get_user_reservations(user["id_user"])
                for r in my_res:
                    print(
                        f"  Res#{r['id_reservation']} | Table:{r['table_number']} | "
                        f"{r['res_date']} {r['res_time']} | Guests:{r['party_size']} | Status:{r['status']}"
                    )
                sub = input("[M] Modify  [C] Cancel  [Enter] Back: ").strip().upper()
                if sub == "M":
                    rid = int(input("Reservation ID: ").strip())
                    nd = input("New Date (YYYY-MM-DD): ").strip()
                    nt = input("New Time (HH:MM): ").strip()
                    np = int(input("New Party Size: ").strip())
                    service.modify_reservation(user, rid, nd, nt, np)
                    print("[SUCCESS] Reservation updated.")
                elif sub == "C":
                    rid = int(input("Reservation ID: ").strip())
                    service.cancel_reservation(user, rid)
                    print("[SUCCESS] Reservation cancelled and table freed.")
            elif choice == "4":
                party_size = int(input("Party Size: ").strip())
                w = service.join_waitlist(user, party_size)
                print(
                    f"[SUCCESS] Added to Waitlist #{w['id_waitlist']} | "
                    f"Position: {w['queue_position']} | Est. Wait: {w['est_wait_mins']} mins"
                )
            else:
                print("[ERROR] Invalid choice.")
        except (BusinessRuleError, ValueError) as err:
            print(f"[ERROR] {err}")


def _admin_menu(service: RestaurantService, admin: dict) -> None:
    while True:
        print("\n--- Admin Dashboard (FR-5 & NFR-5) ---")
        print("[1] Add New Table (Create)")
        print("[2] Update Table (Update)")
        print("[3] Delete Table (Delete)")
        print("[4] View Waitlist & Seat Next Customer")
        print("[5] View Live Occupancy & Readiness Report")
        print("[0] Logout")
        choice = input("Select action: ").strip()

        try:
            if choice == "0":
                break
            elif choice == "1":
                num = input("Table Number (e.g., T-05): ").strip()
                cap = int(input("Capacity: ").strip())
                loc = input("Location: ").strip()
                created = service.admin_add_table(admin, num, cap, loc)
                print(f"[SUCCESS] Table {created['table_number']} created.")
            elif choice == "2":
                tid = int(input("Table ID: ").strip())
                cap = int(input("New Capacity: ").strip())
                loc = input("New Location: ").strip()
                st = input("Status (Available/Reserved/Occupied): ").strip()
                service.admin_update_table(admin, tid, cap, loc, st)
                print("[SUCCESS] Table updated.")
            elif choice == "3":
                tid = int(input("Table ID to delete: ").strip())
                service.admin_delete_table(admin, tid)
                print("[SUCCESS] Table deleted.")
            elif choice == "4":
                queue = service.db.get_active_waitlist()
                for q in queue:
                    print(
                        f"  WaitID:{q['id_waitlist']} | {q['name_full']} | "
                        f"Party:{q['party_size']} | Joined:{q['join_time']}"
                    )
                if queue:
                    wid = int(input("Waitlist ID to seat: ").strip())
                    tid = int(input("Assign Table ID: ").strip())
                    service.admin_seat_waitlist_customer(admin, wid, tid)
                    print("[SUCCESS] Customer seated and table marked Occupied.")
            elif choice == "5":
                rep = service.admin_get_occupancy_report(admin)
                print(
                    f"  Total Tables: {rep['total_tables']} | Available: {rep['available_tables']} | "
                    f"Reserved: {rep['reserved_tables']} | Occupied: {rep['occupied_tables']}"
                )
                print(
                    f"  Active Reservations: {rep['active_reservations']} | "
                    f"Waiting Parties: {rep['waiting_parties']}"
                )
                for alert in rep["readiness_alerts"]:
                    print(f"  [NFR-5 ALERT] {alert['customer_name']} ({alert['party_size']}p) -> {alert['badge']}")
            else:
                print("[ERROR] Invalid choice.")
        except (BusinessRuleError, ValueError) as err:
            print(f"[ERROR] {err}")


if __name__ == "__main__":
    run_cli()