# Restaurant Table Reservation & Waitlist Management System (MVP)
**Course:** Software Engineering (901341) — Stage 3: Implementation & Testing  
**University:** Al al-Bayt University | Prince Al Hussein bin Abdullah II College for IT  
**Instructor:** Prof. Omar Shatanwi (`dromali123-lang`) | **Section:** S1 | **Idea:** #15

---

## 1. Project Overview & MVP Scope
This repository implements the Minimum Viable Product (MVP) for **Idea #15: Restaurant Table Reservation & Waitlist Management System** using **Python 3** and **SQLite** following a strict **3-Tier Architecture**:
- **Tier 1 (`src/presentation_layer.py`):** Role-based CLI presentation layer for Customer (`User`) and Manager (`Admin`).
- **Tier 2 (`src/logic_layer.py`):** Business logic layer enforcing validation, RBAC security (`NFR-3`), double-booking prevention (`NFR-4`), and table readiness alerts (`NFR-5`).
- **Tier 3 (`src/data_layer.py` & `database/schema.sql`):** Relational persistence layer built on 4 normalized tables (`Users`, `Tables`, `Reservations`, `Waitlist`).

---

## 2. Repository Structure
```text
se901341-stage3-idea15/
├── database/
│   └── schema.sql              # 4-table relational schema + constraints + seed data
├── src/
│   ├── __init__.py
│   ├── data_layer.py           # Tier 3: DatabaseManager & atomic CRUD operations
│   ├── logic_layer.py          # Tier 2: RestaurantService & business rules (FR-1..FR-5)
│   └── presentation_layer.py   # Tier 1: Interactive console UI (Customer & Admin)
├── tests/
│   ├── __init__.py
│   └── test_mvp_crud.py        # 13 automated unit tests covering FR-1..FR-5 & NFRs
└── README.md                   # Project documentation, setup, and test instructions
```

---

## 3. How to Run the System & Execute Unit Tests
### Prerequisites
- Python 3.9+ (uses standard library `sqlite3` and `unittest` — zero external dependencies).

### Run the Application
```bash
python -m src.presentation_layer
```
**Default Seed Accounts:**
- **Admin:** `username: admin` | `password: admin123`
- **Customer:** `username: bilal` | `password: user123`

### Run Automated Unit Tests
```bash
python -m unittest discover -s tests -v
```

---

## 4. Team Members & Stage 3 Contributions (Section S1)
| # | Student Name | University ID | Stage 3 Contribution |
|---|---|---|---|
| 1 | Bilal Hani Rafiq Abu Khader | `2300902082` | Team Leader; GitHub repository setup (`dromali123-lang` access), project integration, and Stage 3 documentation compilation. |
| 2 | Mohammad Ziad Mohammad Al-Harahsheh | `2200902137` | Implemented Tier 2 Business Logic (`src/logic_layer.py`) covering `FR-1` to `FR-5` rules and validation guards. |
| 3 | Murad Yousef Hussein Al-Badahat | `2300901006` | Implemented Tier 1 Presentation Layer (`src/presentation_layer.py`) for Customer and Admin workflows (`NFR-1`). |
| 4 | Mohammad Ibrahim Jabr Abu Zir | `2300902071` | Built `database/schema.sql` (4 tables, PK/FK constraints) and Tier 3 Data Layer (`src/data_layer.py`). |
| 5 | Zaid Talal Abdulhameed Abu Sahyoun | `2300901138` | Authored unit test suite (`tests/test_mvp_crud.py`), executed verification cases, and documented `NFR-1`–`NFR-5` evidence. |