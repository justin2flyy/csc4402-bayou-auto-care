# Bayou Auto Care – Shop Management Database
CSC 4402 Fall 2026 Project · Justin Mexil & Brandon Horvath

A SQLite database and command-line application for a fictional independent auto repair shop in Baton Rouge. The shop tracks customers, vehicles, appointments, repair work orders, mechanics, parts inventory, suppliers, invoices and payments.

## Requirements
- **Python 3.8 or newer.** Nothing else is required. The project uses only the Python standard library, including the built-in `sqlite3` module, so there is no `pip install` step.
- Optional: the `sqlite3` command-line shell, if you want to run the SQL files by hand.

Check your Python version with `python3 --version`. On Windows, use `python` or `py` wherever this file says `python3`.

## Files
| File | Purpose |
|---|---|
| `schema.sql` | All `CREATE TABLE` statements with keys and constraints (PK, FK, UNIQUE, CHECK, NOT NULL), plus indexes, triggers and the `invoice_balance` view |
| `bayou_auto.db` | The populated SQLite database, ready to use |
| `generate_data.py` | Script that rebuilds `bayou_auto.db` from `schema.sql` and fills it with synthetic data. It uses a fixed seed, so every run gives the same data |
| `test_queries.sql` | The 5 test queries |
| `run_tests.py` | Runs the 5 test queries and prints the results, then runs 8 constraint tests that confirm bad data is rejected |
| `test_output.txt` | Expected output of `run_tests.py`, for comparison |
| `app.py` | Command-line application with 5 user interfaces |

## Quick start
Open a terminal **in this folder** and run:

```bash
# 1. (Optional) rebuild the database from scratch. bayou_auto.db is already included.
python3 generate_data.py

# 2. Run the test queries and constraint tests
python3 run_tests.py            # add --save to rewrite test_output.txt

# 3. Start the application
python3 app.py
```

To run only the SQL test queries with the sqlite3 shell instead:
```bash
sqlite3 -header -column bayou_auto.db < test_queries.sql
```

> **Note:** `generate_data.py` deletes and recreates `bayou_auto.db`. To try the app without changing the submitted database, make a copy first and point the app at it: `cp bayou_auto.db scratch.db` then `python3 app.py --db scratch.db`.

## Using the application
`python3 app.py` opens a main menu that asks which kind of user you are. Each choice opens one of the five interfaces:

| # | Interface | User | What they can do |
|---|---|---|---|
| 1 | Customers & Vehicles | Front desk | Search, view a profile with visit history, add, update and delete customers; add, update, transfer ownership of and delete vehicles |
| 2 | Appointments | Front desk | View a day's schedule, book (at most 3 per time slot), reschedule or change status, cancel, delete |
| 3 | Work Orders | Service advisors & mechanics | List open orders, open an order (linked to today's appointment automatically), add services and assign a mechanic, add parts (stock goes down automatically), remove lines (stock goes back up), update status or close. Services and parts can only be changed while an order is Open or In Progress, and an invoiced order is locked |
| 4 | Invoices & Payments | Billing clerk | List completed orders not yet invoiced, generate an invoice (labor + parts + tax), view an invoice, record a payment, void a payment, list outstanding balances |
| 5 | Inventory, Suppliers & Staff | Manager | Inventory list with LOW flags, add, update and delete parts, receive stock, add, update and delete suppliers, add, update and deactivate employees, record certifications |

Navigation:
- Type the menu number and press Enter. `0` goes back.
- At any input prompt, type `b` to cancel and go back.
- Where a prompt shows a value in `[brackets]`, press Enter to keep it.
- When the database rejects an action, for example a duplicate VIN, a payment larger than the balance due, or a service assigned to someone who is not a mechanic, the app prints `✘ Rejected by database:` with the reason and keeps running.

### Example walkthrough (about 2 minutes)
1. `1` → `3` Add customer → `6` Add vehicle using the new customer ID → `0`
2. `2` → `2` Book an appointment for the new vehicle → `0`
3. `3` → `3` Open a work order for the vehicle (advisor ID `2`) → `4` add service `6` with mechanic `5` → `5` add a part (search `BP-F`) → `7` set the status to `Completed` → `0`
4. `4` → `2` Generate an invoice for that work order → `4` Record the payment → `3` View the invoice → `0`
5. `5` → `1` See the inventory. The brake pads you used now show one fewer in stock.

## Data summary
Generated with seed 4402, covering January 2025 through mid-December 2026, with today's date taken as 2026-11-29.

| Table | Rows | | Table | Rows |
|---|---|---|---|---|
| customer | 180 | | appointment | 1,710 |
| vehicle | 258 | | work_order | 2,042 |
| employee | 13 | | work_order_service | 3,716 |
| certification | 9 | | work_order_part | 3,830 |
| employee_certification | 35 | | invoice | 2,019 |
| service | 25 | | payment | 2,109 |
| supplier | 6 | | part | 29 |

All names, phone numbers, emails and VINs are fake.
