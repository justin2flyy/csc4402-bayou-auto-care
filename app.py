#!/usr/bin/env python3
"""
app.py - command-line application for the Bayou Auto Care database.

Five user interfaces, one for each kind of shop user:
  1. Front Desk     - customers & vehicles      (insert / update / delete / search)
  2. Front Desk     - appointments              (schedule / reschedule / cancel / delete)
  3. Service Bay    - work orders               (open, add/remove services & parts, update status)
  4. Billing        - invoices & payments       (generate invoice, take payment, void payment)
  5. Manager        - inventory, suppliers, staff (parts, restock, suppliers, employees)

Run:  python3 app.py            (uses bayou_auto.db in this folder)
      python3 app.py --db other.db
Standard library only.
"""
import argparse
import os
import re
import sqlite3
import sys
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
TAX_RATE = 0.0945
con = None


# ===================================================================== helpers
class Back(Exception):
    """Raised when the user types 'b' at a prompt to go back."""


def ask(label, default=None, required=True, cast=str, choices=None, pattern=None):
    """Prompt until a valid value is entered. Enter keeps the default; 'b' goes back."""
    while True:
        hint = f" [{default}]" if default not in (None, "") else ""
        if choices:
            hint = f" ({'/'.join(choices)})" + hint
        try:
            raw = input(f"  {label}{hint}: ").strip()
        except EOFError:
            print()
            sys.exit(0)
        if raw.lower() == "b":
            raise Back()
        if raw == "":
            if default not in (None, ""):
                return default
            if not required:
                return None
            print("    ! required")
            continue
        if choices:
            match = [c for c in choices if c.lower() == raw.lower()]
            if not match:
                print(f"    ! choose one of: {', '.join(choices)}")
                continue
            raw = match[0]
        if pattern and not re.fullmatch(pattern, raw):
            print("    ! invalid format")
            continue
        try:
            return cast(raw)
        except ValueError:
            print(f"    ! expected {cast.__name__}")


def ask_date(label, default=None, required=True):
    return ask(label, default, required, pattern=r"\d{4}-\d{2}-\d{2}")


def confirm(msg):
    try:
        return input(f"  {msg} (y/n): ").strip().lower() == "y"
    except EOFError:
        sys.exit(0)


def table(sql, params=(), empty="  (no rows)"):
    cur = con.execute(sql, params)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    if not rows:
        print(empty)
        return rows
    data = [["" if v is None else str(v) for v in r] for r in rows]
    w = [max(len(c), *(len(r[i]) for r in data)) for i, c in enumerate(cols)]
    sep = "  +-" + "-+-".join("-" * x for x in w) + "-+"
    print(sep)
    print("  | " + " | ".join(c.ljust(x) for c, x in zip(cols, w)) + " |")
    print(sep)
    for r in data:
        print("  | " + " | ".join(v.ljust(x) for v, x in zip(r, w)) + " |")
    print(sep)
    return rows


def run(sql, params=(), ok="Done."):
    """Execute a write statement; report constraint errors instead of crashing."""
    try:
        cur = con.execute(sql, params)
        con.commit()
        print(f"  ✔ {ok}")
        return cur
    except sqlite3.DatabaseError as e:
        con.rollback()
        print(f"  ✘ Rejected by database: {e}")
        return None


def one(sql, params=()):
    return con.execute(sql, params).fetchone()


def menu(title, options):
    """options: list of (label, function). Loops until user picks 0."""
    while True:
        print("\n" + "=" * 60 + f"\n  {title}\n" + "=" * 60)
        for i, (label, _) in enumerate(options, 1):
            print(f"  {i}. {label}")
        print("  0. Back")
        try:
            choice = input("  Select: ").strip()
        except EOFError:
            print()
            sys.exit(0)
        if choice == "0":
            return
        if choice.isdigit() and 1 <= int(choice) <= len(options):
            print("-" * 60 + f"\n  {options[int(choice) - 1][0]}   (type 'b' at any prompt to go back)\n" + "-" * 60)
            try:
                options[int(choice) - 1][1]()
            except Back:
                print("  (cancelled)")
        else:
            print("  ! invalid choice")


# ============================================ UI 1: customers & vehicles
def find_customer():
    term = ask("Search by last name, phone, or customer ID")
    table("""SELECT customer_id AS id, first_name||' '||last_name AS name, phone, email, city,
                    (SELECT COUNT(*) FROM vehicle v WHERE v.customer_id=c.customer_id) AS vehicles
             FROM customer c
             WHERE last_name LIKE ? OR phone LIKE ? OR customer_id = ?
             ORDER BY last_name, first_name LIMIT 25""", (f"%{term}%", f"%{term}%", term))


def view_customer():
    cid = ask("Customer ID", cast=int)
    if not one("SELECT 1 FROM customer WHERE customer_id=?", (cid,)):
        print("  ! no such customer"); return
    table("SELECT customer_id AS id, first_name, last_name, phone, email, street, city, state, zip, created_date "
          "FROM customer WHERE customer_id=?", (cid,))
    print("  Vehicles:")
    table("SELECT vehicle_id AS id, year, make, model, color, license_plate AS plate, vin "
          "FROM vehicle WHERE customer_id=?", (cid,))
    print("  Last 5 visits:")
    table("""SELECT wo.work_order_id AS wo, wo.opened_date, v.make||' '||v.model AS vehicle, wo.status,
                    i.total, ib.balance_due
             FROM work_order wo JOIN vehicle v ON v.vehicle_id=wo.vehicle_id
             LEFT JOIN invoice i ON i.work_order_id=wo.work_order_id
             LEFT JOIN invoice_balance ib ON ib.invoice_id=i.invoice_id
             WHERE v.customer_id=? ORDER BY wo.opened_date DESC LIMIT 5""", (cid,))


def add_customer():
    vals = (ask("First name"), ask("Last name"), ask("Phone (###-###-####)", pattern=r"\d{3}-\d{3}-\d{4}"),
            ask("Email", required=False), ask("Street", required=False), ask("City", "Baton Rouge"),
            ask("State", "LA", pattern=r"[A-Za-z]{2}").upper(), ask("ZIP", required=False, pattern=r"\d{5}"))
    cur = run("INSERT INTO customer(first_name,last_name,phone,email,street,city,state,zip) VALUES (?,?,?,?,?,?,?,?)",
              vals, "Customer added.")
    if cur:
        print(f"  New customer ID: {cur.lastrowid}")


def update_customer():
    cid = ask("Customer ID", cast=int)
    r = one("SELECT first_name,last_name,phone,email,street,city,state,zip FROM customer WHERE customer_id=?", (cid,))
    if not r:
        print("  ! no such customer"); return
    print("  Press Enter to keep the current value.")
    vals = (ask("First name", r[0]), ask("Last name", r[1]), ask("Phone", r[2], pattern=r"\d{3}-\d{3}-\d{4}"),
            ask("Email", r[3], required=False), ask("Street", r[4], required=False), ask("City", r[5], required=False),
            ask("State", r[6], required=False), ask("ZIP", r[7], required=False))
    run("UPDATE customer SET first_name=?,last_name=?,phone=?,email=?,street=?,city=?,state=?,zip=? WHERE customer_id=?",
        vals + (cid,), "Customer updated.")


def delete_customer():
    cid = ask("Customer ID", cast=int)
    r = one("SELECT first_name||' '||last_name FROM customer WHERE customer_id=?", (cid,))
    if not r:
        print("  ! no such customer"); return
    if confirm(f"Delete {r[0]} and their vehicles/appointments?"):
        # vehicles with service history are protected by ON DELETE RESTRICT on work_order
        run("DELETE FROM customer WHERE customer_id=?", (cid,), "Customer deleted.")


def add_vehicle():
    cid = ask("Owner customer ID", cast=int)
    vals = (cid, ask("VIN (17 chars)", pattern=r"[A-HJ-NPR-Za-hj-npr-z0-9]{17}").upper(), ask("Make"), ask("Model"),
            ask("Year", cast=int), ask("License plate", required=False), ask("Color", required=False))
    cur = run("INSERT INTO vehicle(customer_id,vin,make,model,year,license_plate,color) VALUES (?,?,?,?,?,?,?)",
              vals, "Vehicle added.")
    if cur:
        print(f"  New vehicle ID: {cur.lastrowid}")


def update_vehicle():
    vid = ask("Vehicle ID", cast=int)
    r = one("SELECT customer_id,make,model,year,license_plate,color FROM vehicle WHERE vehicle_id=?", (vid,))
    if not r:
        print("  ! no such vehicle"); return
    vals = (ask("Owner customer ID (transfer ownership)", r[0], cast=int), ask("Make", r[1]), ask("Model", r[2]),
            ask("Year", r[3], cast=int), ask("License plate", r[4], required=False), ask("Color", r[5], required=False))
    run("UPDATE vehicle SET customer_id=?,make=?,model=?,year=?,license_plate=?,color=? WHERE vehicle_id=?",
        vals + (vid,), "Vehicle updated.")


def delete_vehicle():
    vid = ask("Vehicle ID", cast=int)
    if confirm("Delete this vehicle?"):
        run("DELETE FROM vehicle WHERE vehicle_id=?", (vid,), "Vehicle deleted.")


def ui_customers():
    menu("FRONT DESK - Customers & Vehicles", [
        ("Search customers", find_customer), ("View customer profile", view_customer),
        ("Add customer", add_customer), ("Update customer", update_customer), ("Delete customer", delete_customer),
        ("Add vehicle", add_vehicle), ("Update vehicle / transfer owner", update_vehicle),
        ("Delete vehicle", delete_vehicle)])


# ============================================ UI 2: appointments
def list_appts():
    d = ask_date("Date (YYYY-MM-DD)", date.today().isoformat())
    table("""SELECT a.appointment_id AS id, substr(a.scheduled_at,12) AS time,
                    c.first_name||' '||c.last_name AS customer, c.phone,
                    v.year||' '||v.make||' '||v.model AS vehicle, a.reason, a.status
             FROM appointment a JOIN vehicle v ON v.vehicle_id=a.vehicle_id
             JOIN customer c ON c.customer_id=v.customer_id
             WHERE date(a.scheduled_at)=? ORDER BY a.scheduled_at""", (d,), "  (no appointments that day)")


def add_appt():
    vid = ask("Vehicle ID", cast=int)
    v = one("SELECT v.year||' '||v.make||' '||v.model, c.first_name||' '||c.last_name FROM vehicle v "
            "JOIN customer c ON c.customer_id=v.customer_id WHERE vehicle_id=?", (vid,))
    if not v:
        print("  ! no such vehicle"); return
    print(f"  Vehicle: {v[0]} (owner {v[1]})")
    d = ask_date("Date (YYYY-MM-DD)")
    t = ask("Time (HH:MM, 07:00-17:00)", pattern=r"(0[7-9]|1[0-6]):[0-5]\d")
    n = one("SELECT COUNT(*) FROM appointment WHERE scheduled_at=? AND status='Scheduled'", (f"{d} {t}",))[0]
    if n >= 3:
        print("  ! that slot is full (3 bays). Pick another time."); return
    cur = run("INSERT INTO appointment(vehicle_id,scheduled_at,reason) VALUES (?,?,?)",
              (vid, f"{d} {t}", ask("Reason for visit", required=False)), "Appointment booked.")
    if cur:
        print(f"  Appointment ID: {cur.lastrowid}")


def update_appt():
    aid = ask("Appointment ID", cast=int)
    r = one("SELECT scheduled_at, reason, status FROM appointment WHERE appointment_id=?", (aid,))
    if not r:
        print("  ! no such appointment"); return
    d = ask_date("New date", r[0][:10])
    t = ask("New time", r[0][11:], pattern=r"\d{2}:\d{2}")
    st = ask("Status", r[2], choices=["Scheduled", "Completed", "Cancelled", "No-Show"])
    run("UPDATE appointment SET scheduled_at=?, reason=?, status=? WHERE appointment_id=?",
        (f"{d} {t}", ask("Reason", r[1], required=False), st, aid), "Appointment updated.")


def cancel_appt():
    aid = ask("Appointment ID", cast=int)
    run("UPDATE appointment SET status='Cancelled' WHERE appointment_id=? AND status='Scheduled'", (aid,),
        "Appointment cancelled (if it was scheduled).")


def delete_appt():
    aid = ask("Appointment ID", cast=int)
    if confirm("Permanently delete this appointment record?"):
        run("DELETE FROM appointment WHERE appointment_id=?", (aid,), "Appointment deleted.")


def ui_appointments():
    menu("FRONT DESK - Appointments", [
        ("View schedule for a day", list_appts), ("Book appointment", add_appt),
        ("Reschedule / change status", update_appt), ("Cancel appointment", cancel_appt),
        ("Delete appointment record", delete_appt)])


# ============================================ UI 3: work orders
def editable(wid):
    """Services/parts may only be changed while a work order is Open or In Progress."""
    r = one("SELECT status FROM work_order WHERE work_order_id=?", (wid,))
    if not r:
        print("  ! no such work order"); return False
    if r[0] not in ("Open", "In Progress"):
        print(f"  ! work order is {r[0]} - reopen it before changing services or parts"); return False
    return True


def show_wo(wid):
    r = one("""SELECT wo.work_order_id, wo.status, wo.opened_date, wo.closed_date, wo.odometer, wo.complaint,
                      v.year||' '||v.make||' '||v.model, c.first_name||' '||c.last_name,
                      e.first_name||' '||e.last_name
               FROM work_order wo JOIN vehicle v ON v.vehicle_id=wo.vehicle_id
               JOIN customer c ON c.customer_id=v.customer_id JOIN employee e ON e.employee_id=wo.advisor_id
               WHERE work_order_id=?""", (wid,))
    if not r:
        print("  ! no such work order"); return False
    print(f"  WO #{r[0]}  [{r[1]}]  opened {r[2]}  closed {r[3] or '-'}  odometer {r[4]}")
    print(f"  {r[6]}  owner: {r[7]}  advisor: {r[8]}\n  Complaint: {r[5]}")
    print("  Services:")
    table("""SELECT s.service_id AS id, s.name AS service, e.first_name||' '||e.last_name AS mechanic,
                    wos.labor_hours AS hrs, wos.price_charged AS price
             FROM work_order_service wos JOIN service s ON s.service_id=wos.service_id
             JOIN employee e ON e.employee_id=wos.mechanic_id WHERE wos.work_order_id=?""", (wid,))
    print("  Parts:")
    table("""SELECT p.part_id AS id, p.part_number, p.name, wop.quantity AS qty, wop.unit_price,
                    ROUND(wop.quantity*wop.unit_price,2) AS line_total
             FROM work_order_part wop JOIN part p ON p.part_id=wop.part_id WHERE wop.work_order_id=?""", (wid,))
    return True


def list_open_wo():
    table("""SELECT wo.work_order_id AS wo, wo.opened_date, wo.status, v.year||' '||v.make||' '||v.model AS vehicle,
                    c.last_name AS owner, wo.complaint
             FROM work_order wo JOIN vehicle v ON v.vehicle_id=wo.vehicle_id
             JOIN customer c ON c.customer_id=v.customer_id
             WHERE wo.status IN ('Open','In Progress') ORDER BY wo.opened_date""")


def view_wo():
    show_wo(ask("Work order ID", cast=int))


def open_wo():
    vid = ask("Vehicle ID", cast=int)
    appt = one("SELECT appointment_id FROM appointment WHERE vehicle_id=? AND status='Scheduled' "
               "AND date(scheduled_at)=date('now') ", (vid,))
    print("  Service advisors / managers:")
    table("SELECT employee_id AS id, first_name||' '||last_name AS name, role FROM employee "
          "WHERE role IN ('Service Advisor','Manager') AND is_active=1")
    vals = (vid, ask("Advisor employee ID", cast=int), appt[0] if appt else None, date.today().isoformat(),
            ask("Odometer", cast=int), ask("Customer complaint"))
    cur = run("INSERT INTO work_order(vehicle_id,advisor_id,appointment_id,opened_date,odometer,complaint) "
              "VALUES (?,?,?,?,?,?)", vals, "Work order opened.")
    if cur:
        print(f"  Work order ID: {cur.lastrowid}" + (f" (linked to appointment {appt[0]})" if appt else ""))
        if appt:
            run("UPDATE appointment SET status='Completed' WHERE appointment_id=?", (appt[0],), "Appointment checked in.")


def add_service_line():
    wid = ask("Work order ID", cast=int)
    if not editable(wid) or not show_wo(wid):
        return
    table("SELECT service_id AS id, name, category, standard_hours AS hrs, standard_price AS price FROM service")
    sid = ask("Service ID", cast=int)
    std = one("SELECT standard_hours, standard_price FROM service WHERE service_id=?", (sid,))
    if not std:
        print("  ! no such service"); return
    table("SELECT employee_id AS id, first_name||' '||last_name AS mechanic FROM employee "
          "WHERE role='Mechanic' AND is_active=1")
    ok = run("INSERT INTO work_order_service VALUES (?,?,?,?,?)",
             (wid, sid, ask("Mechanic ID", cast=int), ask("Labor hours", std[0], cast=float),
              ask("Price charged", std[1], cast=float)), "Service added.")
    if ok and one("SELECT 1 FROM work_order WHERE work_order_id=? AND status='Open'", (wid,)):
        run("UPDATE work_order SET status='In Progress' WHERE work_order_id=? AND status='Open'", (wid,), "Work order status is now In Progress.")


def add_part_line():
    wid = ask("Work order ID", cast=int)
    if not editable(wid):
        return
    term = ask("Search part (number or name)")
    table("SELECT part_id AS id, part_number, name, unit_price, quantity_in_stock AS stock FROM part "
          "WHERE part_number LIKE ? OR name LIKE ?", (f"%{term}%", f"%{term}%"))
    pid = ask("Part ID", cast=int)
    p = one("SELECT unit_price FROM part WHERE part_id=?", (pid,))
    if not p:
        print("  ! no such part"); return
    run("INSERT INTO work_order_part VALUES (?,?,?,?)", (wid, pid, ask("Quantity", 1, cast=int), p[0]),
        "Part added and inventory decremented.")


def remove_line():
    wid = ask("Work order ID", cast=int)
    if not editable(wid) or not show_wo(wid):
        return
    kind = ask("Remove a service or a part?", choices=["service", "part"])
    lid = ask(f"{kind.title()} ID", cast=int)
    if kind == "service":
        run("DELETE FROM work_order_service WHERE work_order_id=? AND service_id=?", (wid, lid), "Service removed.")
    else:
        run("DELETE FROM work_order_part WHERE work_order_id=? AND part_id=?", (wid, lid),
            "Part removed and returned to stock.")


def update_wo_status():
    wid = ask("Work order ID", cast=int)
    r = one("SELECT status FROM work_order WHERE work_order_id=?", (wid,))
    if not r:
        print("  ! no such work order"); return
    if one("SELECT 1 FROM invoice WHERE work_order_id=?", (wid,)):
        print("  ! this work order has already been invoiced; its status can no longer change"); return
    st = ask("New status", r[0], choices=["Open", "In Progress", "Completed", "Cancelled"])
    closed = date.today().isoformat() if st in ("Completed", "Cancelled") else None
    if st == "Completed" and not one("SELECT 1 FROM work_order_service WHERE work_order_id=?", (wid,)):
        print("  ! add at least one service before completing"); return
    run("UPDATE work_order SET status=?, closed_date=? WHERE work_order_id=?", (st, closed, wid), "Status updated.")


def ui_work_orders():
    menu("SERVICE BAY - Work Orders (advisors & mechanics)", [
        ("List open work orders", list_open_wo), ("View work order", view_wo), ("Open new work order", open_wo),
        ("Add service + assign mechanic", add_service_line), ("Add part used", add_part_line),
        ("Remove service or part line", remove_line), ("Update status / close", update_wo_status)])


# ============================================ UI 4: billing
def uninvoiced():
    table("""SELECT wo.work_order_id AS wo, wo.closed_date, c.first_name||' '||c.last_name AS customer
             FROM work_order wo JOIN vehicle v ON v.vehicle_id=wo.vehicle_id
             JOIN customer c ON c.customer_id=v.customer_id
             WHERE wo.status='Completed'
               AND NOT EXISTS (SELECT 1 FROM invoice i WHERE i.work_order_id=wo.work_order_id)""",
          empty="  (every completed work order has been invoiced)")


def create_invoice():
    wid = ask("Completed work order ID", cast=int)
    r = one("SELECT status FROM work_order WHERE work_order_id=?", (wid,))
    if not r or r[0] != "Completed":
        print("  ! work order must exist and be Completed"); return
    labor = one("SELECT COALESCE(SUM(price_charged),0) FROM work_order_service WHERE work_order_id=?", (wid,))[0]
    parts = one("SELECT COALESCE(SUM(quantity*unit_price),0) FROM work_order_part WHERE work_order_id=?", (wid,))[0]
    labor, parts = round(labor, 2), round(parts, 2)
    tax = round(parts * TAX_RATE, 2)
    total = round(labor + parts + tax, 2)
    print(f"  Labor ${labor:.2f} + Parts ${parts:.2f} + Tax ${tax:.2f} = TOTAL ${total:.2f}")
    if confirm("Create invoice?"):
        cur = run("INSERT INTO invoice(work_order_id,issue_date,labor_total,parts_total,tax,total) VALUES (?,?,?,?,?,?)",
                  (wid, date.today().isoformat(), labor, parts, tax, total), "Invoice created.")
        if cur:
            print(f"  Invoice ID: {cur.lastrowid}")


def view_invoice():
    iid = ask("Invoice ID", cast=int)
    table("""SELECT i.invoice_id AS invoice, i.work_order_id AS wo, i.issue_date, c.first_name||' '||c.last_name AS customer,
                    i.labor_total AS labor, i.parts_total AS parts, i.tax, i.total, b.amount_paid AS paid, b.balance_due AS due
             FROM invoice i JOIN invoice_balance b ON b.invoice_id=i.invoice_id
             JOIN work_order wo ON wo.work_order_id=i.work_order_id JOIN vehicle v ON v.vehicle_id=wo.vehicle_id
             JOIN customer c ON c.customer_id=v.customer_id WHERE i.invoice_id=?""", (iid,))
    print("  Payments:")
    table("SELECT payment_id AS id, payment_date, amount, method FROM payment WHERE invoice_id=?", (iid,))


def take_payment():
    iid = ask("Invoice ID", cast=int)
    b = one("SELECT balance_due FROM invoice_balance WHERE invoice_id=?", (iid,))
    if not b:
        print("  ! no such invoice"); return
    print(f"  Balance due: ${b[0]:.2f}")
    if b[0] <= 0:
        print("  Invoice is already paid in full."); return
    run("INSERT INTO payment(invoice_id,payment_date,amount,method) VALUES (?,?,?,?)",
        (iid, date.today().isoformat(), ask("Amount", b[0], cast=float),
         ask("Method", "Credit Card", choices=["Cash", "Credit Card", "Debit Card", "Check"])), "Payment recorded.")


def void_payment():
    pid = ask("Payment ID", cast=int)
    if confirm("Void (delete) this payment?"):
        run("DELETE FROM payment WHERE payment_id=?", (pid,), "Payment voided.")


def receivables():
    table("""SELECT b.invoice_id AS invoice, i.issue_date, c.first_name||' '||c.last_name AS customer, c.phone,
                    b.total, b.balance_due FROM invoice_balance b JOIN invoice i ON i.invoice_id=b.invoice_id
             JOIN work_order wo ON wo.work_order_id=i.work_order_id JOIN vehicle v ON v.vehicle_id=wo.vehicle_id
             JOIN customer c ON c.customer_id=v.customer_id WHERE b.balance_due>0.005 ORDER BY i.issue_date""")


def ui_billing():
    menu("BILLING - Invoices & Payments", [
        ("Completed work orders not yet invoiced", uninvoiced), ("Generate invoice", create_invoice),
        ("View invoice", view_invoice), ("Record payment", take_payment), ("Void payment", void_payment),
        ("Outstanding balances", receivables)])


# ============================================ UI 5: manager
def list_parts():
    table("""SELECT p.part_id AS id, p.part_number, p.name, s.name AS supplier, p.unit_cost, p.unit_price,
                    p.quantity_in_stock AS stock, p.reorder_level AS reorder,
                    CASE WHEN p.quantity_in_stock<=p.reorder_level THEN 'LOW' ELSE '' END AS flag
             FROM part p JOIN supplier s ON s.supplier_id=p.supplier_id ORDER BY p.part_number""")


def add_part():
    table("SELECT supplier_id AS id, name FROM supplier")
    run("INSERT INTO part(part_number,name,supplier_id,unit_cost,unit_price,quantity_in_stock,reorder_level) "
        "VALUES (?,?,?,?,?,?,?)",
        (ask("Part number").upper(), ask("Name"), ask("Supplier ID", cast=int), ask("Unit cost", cast=float),
         ask("Unit price", cast=float), ask("Quantity in stock", 0, cast=int), ask("Reorder level", 5, cast=int)),
        "Part added.")


def update_part():
    pid = ask("Part ID", cast=int)
    r = one("SELECT name,supplier_id,unit_cost,unit_price,reorder_level FROM part WHERE part_id=?", (pid,))
    if not r:
        print("  ! no such part"); return
    run("UPDATE part SET name=?,supplier_id=?,unit_cost=?,unit_price=?,reorder_level=? WHERE part_id=?",
        (ask("Name", r[0]), ask("Supplier ID", r[1], cast=int), ask("Unit cost", r[2], cast=float),
         ask("Unit price", r[3], cast=float), ask("Reorder level", r[4], cast=int), pid), "Part updated.")


def restock():
    pid = ask("Part ID", cast=int)
    run("UPDATE part SET quantity_in_stock = quantity_in_stock + ? WHERE part_id=?",
        (ask("Quantity received", cast=int), pid), "Stock updated.")


def delete_part():
    pid = ask("Part ID", cast=int)
    if confirm("Delete this part? (blocked if it was ever used on a work order)"):
        run("DELETE FROM part WHERE part_id=?", (pid,), "Part deleted.")


def manage_suppliers():
    table("SELECT supplier_id AS id, name, phone, email, (SELECT COUNT(*) FROM part p WHERE p.supplier_id=s.supplier_id) "
          "AS parts FROM supplier s")
    act = ask("Action", choices=["add", "update", "delete"])
    if act == "add":
        run("INSERT INTO supplier(name,phone,email) VALUES (?,?,?)",
            (ask("Name"), ask("Phone"), ask("Email", required=False)), "Supplier added.")
    elif act == "update":
        sid = ask("Supplier ID", cast=int)
        r = one("SELECT name,phone,email FROM supplier WHERE supplier_id=?", (sid,))
        if r:
            run("UPDATE supplier SET name=?,phone=?,email=? WHERE supplier_id=?",
                (ask("Name", r[0]), ask("Phone", r[1]), ask("Email", r[2], required=False), sid), "Supplier updated.")
    else:
        sid = ask("Supplier ID", cast=int)
        if confirm("Delete supplier?"):
            run("DELETE FROM supplier WHERE supplier_id=?", (sid,), "Supplier deleted.")


def manage_employees():
    table("SELECT employee_id AS id, first_name||' '||last_name AS name, role, phone, hire_date, hourly_wage AS wage, "
          "CASE is_active WHEN 1 THEN 'active' ELSE 'inactive' END AS status FROM employee")
    act = ask("Action", choices=["add", "update", "deactivate", "certify"])
    if act == "add":
        run("INSERT INTO employee(first_name,last_name,role,phone,email,hire_date,hourly_wage) VALUES (?,?,?,?,?,?,?)",
            (ask("First name"), ask("Last name"), ask("Role", choices=["Mechanic", "Service Advisor", "Manager"]),
             ask("Phone"), ask("Email"), ask_date("Hire date", date.today().isoformat()), ask("Hourly wage", cast=float)),
            "Employee added.")
    elif act == "update":
        eid = ask("Employee ID", cast=int)
        r = one("SELECT role,phone,email,hourly_wage FROM employee WHERE employee_id=?", (eid,))
        if r:
            run("UPDATE employee SET role=?,phone=?,email=?,hourly_wage=? WHERE employee_id=?",
                (ask("Role", r[0], choices=["Mechanic", "Service Advisor", "Manager"]), ask("Phone", r[1]),
                 ask("Email", r[2]), ask("Hourly wage", r[3], cast=float), eid), "Employee updated.")
    elif act == "deactivate":
        # employees are deactivated, not deleted, so historical work orders keep their references
        run("UPDATE employee SET is_active=0 WHERE employee_id=?", (ask("Employee ID", cast=int),), "Employee deactivated.")
    else:
        eid = ask("Employee ID", cast=int)
        table("SELECT certification_id AS id, code, name FROM certification")
        run("INSERT INTO employee_certification VALUES (?,?,?)",
            (eid, ask("Certification ID", cast=int), ask_date("Date earned", date.today().isoformat())),
            "Certification recorded.")


def ui_manager():
    menu("MANAGER - Inventory, Suppliers & Staff", [
        ("Inventory list (LOW = reorder)", list_parts), ("Add part", add_part), ("Update part", update_part),
        ("Receive stock (restock)", restock), ("Delete part", delete_part),
        ("Suppliers: add / update / delete", manage_suppliers),
        ("Employees: add / update / deactivate / certify", manage_employees)])


# ============================================ main
def main():
    global con
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.path.join(HERE, "bayou_auto.db"))
    args = ap.parse_args()
    if not os.path.exists(args.db):
        sys.exit(f"{args.db} not found - run: python3 generate_data.py")
    try:  # keep the check-mark symbols from crashing on consoles without UTF-8
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    con = sqlite3.connect(args.db)
    con.execute("PRAGMA foreign_keys = ON")
    print("\n  BAYOU AUTO CARE - Shop Management System")
    menu("MAIN MENU - who is using the system?", [
        ("Front Desk: Customers & Vehicles", ui_customers),
        ("Front Desk: Appointments", ui_appointments),
        ("Service Bay: Work Orders", ui_work_orders),
        ("Billing: Invoices & Payments", ui_billing),
        ("Manager: Inventory, Suppliers & Staff", ui_manager)])
    con.close()
    print("  Goodbye.")


if __name__ == "__main__":
    main()
