#!/usr/bin/env python3
"""
run_tests.py - executes the 5 test queries in test_queries.sql against
bayou_auto.db and prints the results as tables. It then runs a set of
constraint tests that confirm the database rejects invalid data.

    python3 run_tests.py                # prints to screen
    python3 run_tests.py --save         # also writes test_output.txt

Constraint tests run inside a transaction that is rolled back, so the
database is never modified.
"""
import argparse
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "bayou_auto.db")


def fmt_table(cols, rows):
    data = [[("" if v is None else str(v)) for v in r] for r in rows]
    widths = [max(len(c), *(len(r[i]) for r in data)) if data else len(c) for i, c in enumerate(cols)]
    line = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    out = [line, "| " + " | ".join(c.ljust(w) for c, w in zip(cols, widths)) + " |", line]
    for r in data:
        out.append("| " + " | ".join(v.rjust(w) if re.fullmatch(r"-?[\d.]+", v) else v.ljust(w)
                                     for v, w in zip(r, widths)) + " |")
    out.append(line)
    return "\n".join(out)


def load_queries(path):
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"^-- (Q\d+): (.*)$", text, flags=re.M)
    # parts = [header, 'Q1', title, sql, 'Q2', title, sql, ...]
    qs = []
    for i in range(1, len(parts), 3):
        qs.append((parts[i], parts[i + 1].strip(), parts[i + 2].strip()))
    return qs


CONSTRAINT_TESTS = [
    ("Reject a vehicle whose owner does not exist (FOREIGN KEY)",
     "INSERT INTO vehicle(customer_id,vin,make,model,year) VALUES (99999,'1HGCM82633A004352','Honda','Civic',2015)"),
    ("Reject a duplicate VIN (UNIQUE)",
     "INSERT INTO vehicle(customer_id,vin,make,model,year) "
     "SELECT 1, vin, 'Ford','F-150',2020 FROM vehicle LIMIT 1"),
    ("Reject an invalid employee role (CHECK)",
     "INSERT INTO employee(first_name,last_name,role,phone,email,hire_date,hourly_wage) "
     "VALUES ('Test','User','Janitor','000-000-0000','t@x.example','2026-01-01',15)"),
    ("Reject assigning a Service Advisor to perform a repair (TRIGGER)",
     "INSERT INTO work_order_service(work_order_id,service_id,mechanic_id,labor_hours,price_charged) "
     "VALUES ((SELECT MAX(work_order_id) FROM work_order), 25, "
     "(SELECT employee_id FROM employee WHERE role='Service Advisor' LIMIT 1), 1, 10)"),
    ("Reject using more parts than are in stock (TRIGGER + CHECK)",
     "INSERT INTO work_order_part(work_order_id,part_id,quantity,unit_price) "
     "VALUES ((SELECT MAX(work_order_id) FROM work_order), 1, 100000, 8.99)"),
    ("Reject a payment larger than the balance due (TRIGGER)",
     "INSERT INTO payment(invoice_id,payment_date,amount,method) "
     "VALUES (1,'2026-11-29',99999,'Cash')"),
    ("Reject a second invoice for the same work order (UNIQUE / 1:1)",
     "INSERT INTO invoice(work_order_id,issue_date,labor_total,parts_total,tax,total) "
     "SELECT work_order_id,'2026-11-29',0,0,0,0 FROM invoice LIMIT 1"),
    ("Reject deleting a supplier that still supplies parts (ON DELETE RESTRICT)",
     "DELETE FROM supplier WHERE supplier_id = 1"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true", help="also write results to test_output.txt")
    args = ap.parse_args()
    if not os.path.exists(DB):
        sys.exit("bayou_auto.db not found - run: python3 generate_data.py")

    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    out = []

    out.append("=" * 70)
    out.append("PART A - TEST QUERIES")
    out.append("=" * 70)
    for qid, title, sql in load_queries(os.path.join(HERE, "test_queries.sql")):
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        out.append(f"\n{qid}: {title}\n({len(rows)} rows)")
        out.append(fmt_table(cols, rows))

    out.append("\n" + "=" * 70)
    out.append("PART B - CONSTRAINT TESTS (each statement SHOULD be rejected)")
    out.append("=" * 70)
    passed = 0
    for title, sql in CONSTRAINT_TESTS:
        con.execute("SAVEPOINT t")
        try:
            con.execute(sql)
            result = "FAIL - statement was accepted"
        except sqlite3.DatabaseError as e:
            result = f"PASS - rejected: {e}"
            passed += 1
        con.execute("ROLLBACK TO t")
        con.execute("RELEASE t")
        out.append(f"[{'OK' if result.startswith('PASS') else '!!'}] {title}\n     {result}")
    out.append(f"\n{passed}/{len(CONSTRAINT_TESTS)} constraint tests passed.")
    con.close()

    text = "\n".join(out)
    print(text)
    if args.save:
        with open(os.path.join(HERE, "test_output.txt"), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("\nSaved to test_output.txt")


if __name__ == "__main__":
    main()
