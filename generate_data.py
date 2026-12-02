#!/usr/bin/env python3
"""
generate_data.py - builds bayou_auto.db from schema.sql and fills it with
synthetic (fake) data for Bayou Auto Care.

Uses only the Python standard library. Deterministic: the same seed always
produces the same database.

    python3 generate_data.py            # creates/overwrites bayou_auto.db
    python3 generate_data.py --db x.db  # custom output file
"""
import argparse
import os
import random
import sqlite3
from datetime import date, datetime, timedelta

SEED = 4402
TODAY = date(2026, 11, 29)          # "current" date of the snapshot
HISTORY_START = date(2025, 1, 6)
TAX_RATE = 0.0945                   # sales tax applied to parts only

FIRST = ["James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael", "Linda", "David",
         "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah",
         "Chris", "Karen", "Daniel", "Lisa", "Matthew", "Nancy", "Anthony", "Betty", "Mark", "Ashley",
         "Darnell", "Keisha", "Andre", "Tiana", "Marcus", "Jasmine", "Luis", "Sofia", "Minh", "Priya",
         "Tyler", "Brianna", "Jordan", "Destiny", "Cody", "Hannah", "Trey", "Kayla", "Remy", "Celeste"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Thibodeaux",
        "Landry", "Broussard", "Hebert", "Guidry", "Fontenot", "LeBlanc", "Boudreaux", "Robinson",
        "Jackson", "Harris", "Martin", "Thompson", "White", "Lewis", "Walker", "Hall", "Allen", "Young",
        "King", "Wright", "Scott", "Green", "Baker", "Nguyen", "Tran", "Patel", "Washington", "Batiste",
        "Richard", "Comeaux", "Arceneaux"]
STREETS = ["Highland Rd", "Perkins Rd", "Burbank Dr", "Nicholson Dr", "Government St", "Jefferson Hwy",
           "Florida Blvd", "Airline Hwy", "Siegen Ln", "Bluebonnet Blvd", "College Dr", "Coursey Blvd",
           "Old Hammond Hwy", "O'Neal Ln", "Essen Ln", "Staring Ln"]
CITIES = [("Baton Rouge", "LA", ["70802", "70806", "70808", "70809", "70810", "70816", "70817", "70820"]),
          ("Denham Springs", "LA", ["70726"]), ("Prairieville", "LA", ["70769"]),
          ("Zachary", "LA", ["70791"]), ("Gonzales", "LA", ["70737"]), ("Port Allen", "LA", ["70767"])]
MAKES = {
    "Toyota": ["Camry", "Corolla", "RAV4", "Tacoma", "Highlander", "Tundra"],
    "Honda": ["Civic", "Accord", "CR-V", "Pilot"],
    "Ford": ["F-150", "Escape", "Explorer", "Mustang", "Ranger"],
    "Chevrolet": ["Silverado", "Malibu", "Equinox", "Tahoe", "Colorado"],
    "Nissan": ["Altima", "Sentra", "Rogue", "Frontier"],
    "Hyundai": ["Elantra", "Sonata", "Tucson", "Santa Fe"],
    "Kia": ["Forte", "Optima", "Sorento", "Sportage"],
    "Jeep": ["Wrangler", "Grand Cherokee", "Cherokee"],
    "Ram": ["1500", "2500"],
    "GMC": ["Sierra", "Acadia"],
    "Subaru": ["Outback", "Forester"],
    "BMW": ["3 Series", "X3"],
}
COLORS = ["White", "Black", "Silver", "Gray", "Red", "Blue", "Green", "Maroon", "Tan"]

CERTS = [("ASE A1", "Engine Repair"), ("ASE A2", "Automatic Transmission"),
         ("ASE A3", "Manual Drive Train & Axles"), ("ASE A4", "Suspension & Steering"),
         ("ASE A5", "Brakes"), ("ASE A6", "Electrical/Electronic Systems"),
         ("ASE A7", "Heating & Air Conditioning"), ("ASE A8", "Engine Performance"),
         ("EPA 609", "Refrigerant Handling")]

# name, category, standard hours, standard price, list of part numbers commonly used
SERVICES = [
    ("Conventional Oil Change", "Maintenance", 0.5, 39.99, [("OF-", 1), ("OIL-5W30", 5)]),
    ("Synthetic Oil Change", "Maintenance", 0.5, 69.99, [("OF-", 1), ("OIL-SYN", 5)]),
    ("Tire Rotation", "Tires", 0.5, 29.99, []),
    ("Tire Mount & Balance (4)", "Tires", 1.0, 89.99, [("TIRE-", 4)]),
    ("Wheel Alignment", "Suspension", 1.0, 109.99, []),
    ("Front Brake Pad Replacement", "Brakes", 1.5, 149.99, [("BP-F", 1)]),
    ("Rear Brake Pad Replacement", "Brakes", 1.5, 149.99, [("BP-R", 1)]),
    ("Brake Rotor Replacement (pair)", "Brakes", 1.0, 99.99, [("ROT-", 2)]),
    ("Brake Fluid Flush", "Brakes", 0.8, 89.99, [("BF-DOT3", 1)]),
    ("Battery Replacement", "Electrical", 0.5, 39.99, [("BAT-", 1)]),
    ("Alternator Replacement", "Electrical", 2.0, 229.99, [("ALT-", 1)]),
    ("Starter Replacement", "Electrical", 1.8, 199.99, [("STR-", 1)]),
    ("Check Engine Light Diagnostic", "Diagnostics", 1.0, 119.99, []),
    ("Multi-Point Inspection", "Diagnostics", 0.7, 0.00, []),
    ("A/C Recharge", "HVAC", 1.0, 129.99, [("R134A", 1)]),
    ("Cabin Air Filter Replacement", "HVAC", 0.3, 24.99, [("CAF-", 1)]),
    ("Engine Air Filter Replacement", "Maintenance", 0.3, 19.99, [("EAF-", 1)]),
    ("Spark Plug Replacement", "Engine", 1.5, 159.99, [("SP-", 4)]),
    ("Serpentine Belt Replacement", "Engine", 1.0, 109.99, [("BELT-", 1)]),
    ("Coolant Flush", "Engine", 1.0, 119.99, [("COOL-", 2)]),
    ("Water Pump Replacement", "Engine", 3.0, 389.99, [("WP-", 1), ("COOL-", 2)]),
    ("Transmission Fluid Service", "Maintenance", 1.0, 159.99, [("ATF-", 4)]),
    ("Shock/Strut Replacement (pair)", "Suspension", 2.5, 299.99, [("STRUT-", 2)]),
    ("Wiper Blade Replacement", "Maintenance", 0.2, 9.99, [("WB-", 2)]),
    ("Headlight Bulb Replacement", "Electrical", 0.3, 19.99, [("HL-", 1)]),
]

SUPPLIERS = [("Gulf South Auto Parts", "225-555-0141", "orders@gulfsouthparts.example"),
             ("Capitol City Distributors", "225-555-0177", "sales@capcitydist.example"),
             ("Bayou Tire Wholesale", "225-555-0119", "wholesale@bayoutire.example"),
             ("Delta Fluids & Filters", "504-555-0162", "supply@deltafluids.example"),
             ("Acadiana Electrical Supply", "337-555-0108", "parts@acadianaelec.example"),
             ("Southern Brake & Chassis", "985-555-0193", "info@southernbrake.example")]

# part_number, name, supplier index, unit cost, unit price, reorder level
PARTS = [
    ("OF-1001", "Oil Filter - Standard", 3, 3.20, 8.99, 20), ("OF-1002", "Oil Filter - Premium", 3, 5.10, 12.99, 15),
    ("OIL-5W30", "5W-30 Conventional Oil (qt)", 3, 3.10, 6.99, 60), ("OIL-SYN", "0W-20 Full Synthetic Oil (qt)", 3, 5.40, 10.99, 60),
    ("TIRE-215", "All-Season Tire 215/60R16", 2, 78.00, 129.99, 8), ("TIRE-265", "All-Terrain Tire 265/70R17", 2, 132.00, 199.99, 8),
    ("BP-F100", "Ceramic Brake Pads - Front", 5, 24.00, 54.99, 10), ("BP-R100", "Ceramic Brake Pads - Rear", 5, 21.00, 49.99, 10),
    ("ROT-200", "Brake Rotor - Standard", 5, 32.00, 69.99, 8), ("ROT-300", "Brake Rotor - Truck/SUV", 5, 48.00, 94.99, 6),
    ("BF-DOT3", "DOT 3 Brake Fluid (32 oz)", 3, 6.50, 14.99, 10),
    ("BAT-24F", "Battery Group 24F", 4, 98.00, 179.99, 5), ("BAT-H6", "Battery Group H6 AGM", 4, 145.00, 239.99, 4),
    ("ALT-110", "Alternator 110A Reman", 4, 120.00, 249.99, 3), ("ALT-160", "Alternator 160A Reman", 4, 165.00, 319.99, 2),
    ("STR-100", "Starter Motor Reman", 4, 95.00, 199.99, 3),
    ("R134A", "R-134a Refrigerant (12 oz)", 1, 9.00, 24.99, 12),
    ("CAF-500", "Cabin Air Filter", 3, 6.00, 19.99, 15), ("EAF-600", "Engine Air Filter", 3, 7.50, 22.99, 15),
    ("SP-IR01", "Iridium Spark Plug", 1, 7.00, 15.99, 24),
    ("BELT-6K", "Serpentine Belt 6-Rib", 1, 18.00, 42.99, 6),
    ("COOL-5050", "50/50 Coolant (gal)", 3, 11.00, 24.99, 12),
    ("WP-300", "Water Pump Assembly", 1, 62.00, 139.99, 3),
    ("ATF-MV", "Multi-Vehicle ATF (qt)", 3, 5.80, 11.99, 24),
    ("STRUT-F", "Complete Strut Assembly", 5, 88.00, 179.99, 4),
    ("WB-22", "Wiper Blade 22 in", 0, 6.00, 16.99, 20), ("WB-18", "Wiper Blade 18 in", 0, 5.50, 14.99, 20),
    ("HL-H11", "Headlight Bulb H11", 4, 8.00, 19.99, 15), ("HL-9005", "Headlight Bulb 9005", 4, 8.50, 21.99, 15),
]

COMPLAINTS = ["Routine maintenance", "Grinding noise when braking", "Check engine light on",
              "Car won't start", "A/C blowing warm air", "Pulls to the right", "Squeaking from engine bay",
              "Overheating in traffic", "Customer requested inspection", "Battery keeps dying",
              "Vibration at highway speed", "Due for scheduled service", "Rough idle", "Leaking fluid"]


def rand_phone(rng, used):
    while True:
        p = f"225-{rng.randint(200, 989)}-{rng.randint(1000, 9999)}"
        if p not in used:
            used.add(p)
            return p


def rand_vin(rng, used):
    chars = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
    while True:
        v = "".join(rng.choice(chars) for _ in range(17))
        if v not in used:
            used.add(v)
            return v


def rand_date(rng, start, end):
    return start + timedelta(days=rng.randint(0, (end - start).days))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="bayou_auto.db")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    db_path = args.db if os.path.isabs(args.db) else os.path.join(here, args.db)
    if os.path.exists(db_path):
        os.remove(db_path)

    rng = random.Random(SEED)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(here, "schema.sql"), encoding="utf-8") as f:
        con.executescript(f.read())
    cur = con.cursor()
    phones = set()

    # ---------------- employees + certifications ----------------
    staff = [("Renee", "Fontenot", "Manager", 34.00, "2016-03-14"),
             ("Brian", "Hebert", "Service Advisor", 22.50, "2019-06-03"),
             ("Alicia", "Moore", "Service Advisor", 21.00, "2021-09-20"),
             ("Kevin", "Tran", "Service Advisor", 20.00, "2024-02-12"),
             ("Dwayne", "Batiste", "Mechanic", 31.00, "2014-08-11"),
             ("Luis", "Ortega", "Mechanic", 29.50, "2017-01-09"),
             ("Shawn", "Guidry", "Mechanic", 27.00, "2018-05-21"),
             ("Mike", "Comeaux", "Mechanic", 26.00, "2020-10-05"),
             ("Tasha", "Williams", "Mechanic", 25.50, "2021-03-29"),
             ("Jake", "Landry", "Mechanic", 22.00, "2023-07-17"),
             ("Omar", "Haddad", "Mechanic", 21.00, "2024-11-04"),
             ("Carl", "Richard", "Mechanic", 24.00, "2019-02-25")]
    for fn, ln, role, wage, hired in staff:
        cur.execute("INSERT INTO employee(first_name,last_name,role,phone,email,hire_date,hourly_wage,is_active)"
                    " VALUES (?,?,?,?,?,?,?,1)",
                    (fn, ln, role, rand_phone(rng, phones), f"{fn[0].lower()}{ln.lower()}@bayouautocare.example",
                     hired, wage))
    # one former employee (inactive) to show the flag
    cur.execute("INSERT INTO employee(first_name,last_name,role,phone,email,hire_date,hourly_wage,is_active)"
                " VALUES ('Gary','Arceneaux','Mechanic',?, 'garceneaux@bayouautocare.example','2015-04-06',28.00,0)",
                (rand_phone(rng, phones),))
    cur.executemany("INSERT INTO certification(code,name) VALUES (?,?)", CERTS)

    emp = cur.execute("SELECT employee_id, role, hire_date, is_active FROM employee").fetchall()
    mechanics = [e[0] for e in emp if e[1] == "Mechanic" and e[3] == 1]
    advisors = [e[0] for e in emp if e[1] in ("Service Advisor",)]
    manager = [e[0] for e in emp if e[1] == "Manager"][0]
    cert_ids = [r[0] for r in cur.execute("SELECT certification_id FROM certification")]
    for eid, role, hired, _ in emp:
        if role == "Mechanic":
            n = rng.randint(1, 6)
            for cid in rng.sample(cert_ids, n):
                earned = rand_date(rng, date.fromisoformat(hired), TODAY - timedelta(days=30))
                cur.execute("INSERT INTO employee_certification VALUES (?,?,?)", (eid, cid, earned.isoformat()))

    # ---------------- customers + vehicles ----------------
    emails = set()
    vins = set()
    vehicles = []  # (vehicle_id, customer_id, created)
    for _ in range(180):
        fn, ln = rng.choice(FIRST), rng.choice(LAST)
        city, st, zips = rng.choice(CITIES)
        created = rand_date(rng, date(2023, 1, 1), TODAY - timedelta(days=20))
        email = f"{fn.lower()}.{ln.lower()}{rng.randint(1, 999)}@example.com"
        if email in emails:
            email = None
        else:
            emails.add(email)
        if rng.random() < 0.08:
            email = None   # some customers don't give an email
        cur.execute("INSERT INTO customer(first_name,last_name,phone,email,street,city,state,zip,created_date)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (fn, ln, rand_phone(rng, phones), email,
                     f"{rng.randint(100, 19999)} {rng.choice(STREETS)}", city, st, rng.choice(zips),
                     created.isoformat()))
        cid = cur.lastrowid
        for _ in range(rng.choices([1, 2, 3], weights=[65, 28, 7])[0]):
            make = rng.choice(list(MAKES))
            plate = "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(3)) + str(rng.randint(100, 999))
            cur.execute("INSERT INTO vehicle(customer_id,vin,make,model,year,license_plate,color)"
                        " VALUES (?,?,?,?,?,?,?)",
                        (cid, rand_vin(rng, vins), make, rng.choice(MAKES[make]), rng.randint(2006, 2026),
                         plate, rng.choice(COLORS)))
            vehicles.append((cur.lastrowid, cid, created))

    # ---------------- catalog ----------------
    for i, (n, p, e) in enumerate(SUPPLIERS):
        cur.execute("INSERT INTO supplier(name,phone,email) VALUES (?,?,?)", (n, p, e))
    sup_ids = [r[0] for r in cur.execute("SELECT supplier_id FROM supplier ORDER BY supplier_id")]
    for pn, name, si, cost, price, reorder in PARTS:
        cur.execute("INSERT INTO part(part_number,name,supplier_id,unit_cost,unit_price,quantity_in_stock,reorder_level)"
                    " VALUES (?,?,?,?,?,100000,?)", (pn, name, sup_ids[si], cost, price, reorder))
    part_rows = cur.execute("SELECT part_id, part_number, unit_price FROM part").fetchall()

    service_parts = {}
    for name, cat, hrs, price, parts in SERVICES:
        cur.execute("INSERT INTO service(name,category,standard_hours,standard_price) VALUES (?,?,?,?)",
                    (name, cat, hrs, price))
        service_parts[cur.lastrowid] = (hrs, price, parts)
    service_ids = list(service_parts)
    # popularity weights: maintenance services far more common
    weights = [30, 26, 18, 6, 8, 9, 6, 6, 4, 7, 2, 2, 10, 12, 5, 5, 6, 3, 3, 3, 1, 3, 2, 6, 4]

    def pick_part(prefix):
        matches = [p for p in part_rows if p[1].startswith(prefix)]
        return rng.choice(matches)

    # ---------------- appointments, work orders, invoices, payments ----------------
    day = HISTORY_START
    while day <= TODAY + timedelta(days=16):
        if day.weekday() < 6:  # Mon-Sat
            n_today = rng.randint(2, 6) if day.weekday() < 5 else rng.randint(1, 3)
            for _ in range(n_today):
                vid, cid, created = rng.choice(vehicles)
                hour = rng.choice([7, 8, 9, 10, 11, 13, 14, 15, 16])
                minute = rng.choice([0, 30])
                when = f"{day.isoformat()} {hour:02d}:{minute:02d}"
                reason = rng.choice(COMPLAINTS)
                walk_in = rng.random() < 0.25
                future = day > TODAY

                appt_id = None
                if future:
                    st = "Scheduled" if rng.random() > 0.06 else "Cancelled"
                    cur.execute("INSERT INTO appointment(vehicle_id,scheduled_at,reason,status) VALUES (?,?,?,?)",
                                (vid, when, reason, st))
                    continue
                if not walk_in:
                    r = rng.random()
                    st = "Completed" if r > 0.10 else ("Cancelled" if r > 0.04 else "No-Show")
                    if day == TODAY:
                        st = "Scheduled"
                    cur.execute("INSERT INTO appointment(vehicle_id,scheduled_at,reason,status) VALUES (?,?,?,?)",
                                (vid, when, reason, st))
                    appt_id = cur.lastrowid
                    if st != "Completed":
                        continue

                # ---- work order ----
                age = (TODAY - day).days
                if age > 4:
                    wo_status = "Completed" if rng.random() > 0.01 else "Cancelled"
                elif age > 1:
                    wo_status = rng.choice(["Completed", "Completed", "In Progress"])
                else:
                    wo_status = rng.choice(["Open", "In Progress"])
                closed = None
                if wo_status == "Completed":
                    closed = min(day + timedelta(days=rng.choices([0, 1, 2, 3], weights=[60, 25, 10, 5])[0]), TODAY)
                elif wo_status == "Cancelled":
                    closed = day
                advisor = rng.choice(advisors + [manager]) if rng.random() < 0.1 else rng.choice(advisors)
                cur.execute("INSERT INTO work_order(vehicle_id,advisor_id,appointment_id,opened_date,closed_date,"
                            "odometer,complaint,status) VALUES (?,?,?,?,?,?,?,?)",
                            (vid, advisor, appt_id, day.isoformat(), closed.isoformat() if closed else None,
                             rng.randint(8000, 210000), reason, wo_status))
                wo_id = cur.lastrowid
                if wo_status == "Cancelled":
                    continue

                n_services = rng.choices([1, 2, 3, 4], weights=[45, 35, 15, 5])[0]
                chosen = set()
                while len(chosen) < n_services:
                    chosen.add(rng.choices(service_ids, weights=weights)[0])
                labor_total = 0.0
                parts_total = 0.0
                used_parts = {}
                for sid in chosen:
                    hrs, price, parts = service_parts[sid]
                    mech = rng.choice(mechanics)
                    actual = round(max(0.2, hrs * rng.uniform(0.8, 1.35)), 1)
                    charged = round(price * rng.choice([1, 1, 1, 1, 0.9]), 2)  # occasional 10% discount
                    cur.execute("INSERT INTO work_order_service VALUES (?,?,?,?,?)", (wo_id, sid, mech, actual, charged))
                    labor_total += charged
                    for prefix, qty in parts:
                        pid, _, pprice = pick_part(prefix)
                        used_parts[pid] = (used_parts.get(pid, (0, pprice))[0] + qty, pprice)
                for pid, (qty, pprice) in used_parts.items():
                    cur.execute("INSERT INTO work_order_part VALUES (?,?,?,?)", (wo_id, pid, qty, pprice))
                    parts_total += qty * pprice

                if wo_status != "Completed":
                    continue
                # ---- invoice + payments ----
                labor_total = round(labor_total, 2)
                parts_total = round(parts_total, 2)
                tax = round(parts_total * TAX_RATE, 2)
                total = round(labor_total + parts_total + tax, 2)
                cur.execute("INSERT INTO invoice(work_order_id,issue_date,labor_total,parts_total,tax,total)"
                            " VALUES (?,?,?,?,?,?)", (wo_id, closed.isoformat(), labor_total, parts_total, tax, total))
                inv_id = cur.lastrowid
                if total == 0:
                    continue
                r = rng.random()
                method = rng.choices(["Credit Card", "Debit Card", "Cash", "Check"], weights=[50, 30, 15, 5])[0]
                recent = (TODAY - closed).days < 45
                if r < 0.85 or not recent:
                    if total > 400 and rng.random() < 0.3:      # split into two payments
                        first = round(total * rng.uniform(0.3, 0.7), 2)
                        cur.execute("INSERT INTO payment(invoice_id,payment_date,amount,method) VALUES (?,?,?,?)",
                                    (inv_id, closed.isoformat(), first, method))
                        later = min(closed + timedelta(days=rng.randint(3, 20)), TODAY)
                        cur.execute("INSERT INTO payment(invoice_id,payment_date,amount,method) VALUES (?,?,?,?)",
                                    (inv_id, later.isoformat(), round(total - first, 2), "Credit Card"))
                    else:
                        cur.execute("INSERT INTO payment(invoice_id,payment_date,amount,method) VALUES (?,?,?,?)",
                                    (inv_id, closed.isoformat(), total, method))
                elif r < 0.93:                                   # partially paid, recent
                    cur.execute("INSERT INTO payment(invoice_id,payment_date,amount,method) VALUES (?,?,?,?)",
                                (inv_id, closed.isoformat(), round(total * 0.5, 2), method))
                # else: unpaid (recent invoices only)
        day += timedelta(days=1)

    # ---------------- final inventory levels (simulates restocking over time) ----------------
    for pid, pn, _ in part_rows:
        reorder = cur.execute("SELECT reorder_level FROM part WHERE part_id=?", (pid,)).fetchone()[0]
        qty = rng.randint(0, reorder - 1) if rng.random() < 0.25 else rng.randint(reorder, reorder * 4)
        cur.execute("UPDATE part SET quantity_in_stock=? WHERE part_id=?", (qty, pid))

    con.commit()
    print(f"Created {db_path}")
    for t in ["customer", "vehicle", "employee", "certification", "employee_certification", "service",
              "supplier", "part", "appointment", "work_order", "work_order_service", "work_order_part",
              "invoice", "payment"]:
        print(f"  {t:<24}{con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>6} rows")
    con.close()


if __name__ == "__main__":
    main()
