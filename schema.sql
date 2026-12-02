-- =====================================================================
-- Bayou Auto Care - Shop Management Database
-- CSC 4402 Fall 2026 Project
-- RDBMS: SQLite 3
-- =====================================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS payment;
DROP TABLE IF EXISTS invoice;
DROP TABLE IF EXISTS work_order_part;
DROP TABLE IF EXISTS work_order_service;
DROP TABLE IF EXISTS work_order;
DROP TABLE IF EXISTS appointment;
DROP TABLE IF EXISTS part;
DROP TABLE IF EXISTS supplier;
DROP TABLE IF EXISTS service;
DROP TABLE IF EXISTS employee_certification;
DROP TABLE IF EXISTS certification;
DROP TABLE IF EXISTS employee;
DROP TABLE IF EXISTS vehicle;
DROP TABLE IF EXISTS customer;

-- ---------------------------------------------------------------------
-- People
-- ---------------------------------------------------------------------
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,
    phone         TEXT NOT NULL UNIQUE,
    email         TEXT UNIQUE,
    street        TEXT,
    city          TEXT,
    state         TEXT CHECK (length(state) = 2),
    zip           TEXT,
    created_date  TEXT NOT NULL DEFAULT (date('now'))
);

CREATE TABLE employee (
    employee_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('Mechanic','Service Advisor','Manager')),
    phone         TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL UNIQUE,
    hire_date     TEXT NOT NULL,
    hourly_wage   REAL NOT NULL CHECK (hourly_wage > 0),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

CREATE TABLE certification (
    certification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT NOT NULL UNIQUE,   -- e.g. ASE A1
    name             TEXT NOT NULL
);

-- M:N  employee <-> certification
CREATE TABLE employee_certification (
    employee_id      INTEGER NOT NULL REFERENCES employee(employee_id) ON DELETE CASCADE,
    certification_id INTEGER NOT NULL REFERENCES certification(certification_id) ON DELETE CASCADE,
    date_earned      TEXT NOT NULL,
    PRIMARY KEY (employee_id, certification_id)
);

-- ---------------------------------------------------------------------
-- Vehicles (each vehicle belongs to exactly one customer; 1:N)
-- ---------------------------------------------------------------------
CREATE TABLE vehicle (
    vehicle_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id   INTEGER NOT NULL REFERENCES customer(customer_id) ON DELETE CASCADE,
    vin           TEXT NOT NULL UNIQUE CHECK (length(vin) = 17),
    make          TEXT NOT NULL,
    model         TEXT NOT NULL,
    year          INTEGER NOT NULL CHECK (year BETWEEN 1980 AND 2027),
    license_plate TEXT,
    color         TEXT
);

-- ---------------------------------------------------------------------
-- Catalog: services offered and parts stocked
-- ---------------------------------------------------------------------
CREATE TABLE service (
    service_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    category        TEXT NOT NULL CHECK (category IN
                       ('Maintenance','Brakes','Engine','Electrical','Suspension','Tires','HVAC','Diagnostics')),
    standard_hours  REAL NOT NULL CHECK (standard_hours > 0),
    standard_price  REAL NOT NULL CHECK (standard_price >= 0)
);

CREATE TABLE supplier (
    supplier_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    phone         TEXT NOT NULL,
    email         TEXT
);

CREATE TABLE part (
    part_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    part_number        TEXT NOT NULL UNIQUE,
    name               TEXT NOT NULL,
    supplier_id        INTEGER NOT NULL REFERENCES supplier(supplier_id) ON DELETE RESTRICT,
    unit_cost          REAL NOT NULL CHECK (unit_cost >= 0),     -- what the shop pays
    unit_price         REAL NOT NULL CHECK (unit_price >= 0),    -- what the customer pays
    quantity_in_stock  INTEGER NOT NULL DEFAULT 0 CHECK (quantity_in_stock >= 0),
    reorder_level      INTEGER NOT NULL DEFAULT 5 CHECK (reorder_level >= 0)
);

-- ---------------------------------------------------------------------
-- Scheduling and repair work
-- ---------------------------------------------------------------------
CREATE TABLE appointment (
    appointment_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id         INTEGER NOT NULL REFERENCES vehicle(vehicle_id) ON DELETE CASCADE,
    scheduled_at       TEXT NOT NULL,              -- 'YYYY-MM-DD HH:MM'
    reason             TEXT,
    status             TEXT NOT NULL DEFAULT 'Scheduled'
                       CHECK (status IN ('Scheduled','Completed','Cancelled','No-Show'))
);

CREATE TABLE work_order (
    work_order_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_id      INTEGER NOT NULL REFERENCES vehicle(vehicle_id) ON DELETE RESTRICT,
    advisor_id      INTEGER NOT NULL REFERENCES employee(employee_id) ON DELETE RESTRICT,
    appointment_id  INTEGER UNIQUE REFERENCES appointment(appointment_id) ON DELETE SET NULL,  -- 0..1 : 0..1
    opened_date     TEXT NOT NULL,
    closed_date     TEXT,
    odometer        INTEGER CHECK (odometer >= 0),
    complaint       TEXT,
    status          TEXT NOT NULL DEFAULT 'Open'
                    CHECK (status IN ('Open','In Progress','Completed','Cancelled')),
    CHECK (closed_date IS NULL OR closed_date >= opened_date)
);

-- M:N work_order <-> service, with the mechanic who performed it (ternary)
CREATE TABLE work_order_service (
    work_order_id  INTEGER NOT NULL REFERENCES work_order(work_order_id) ON DELETE CASCADE,
    service_id     INTEGER NOT NULL REFERENCES service(service_id) ON DELETE RESTRICT,
    mechanic_id    INTEGER NOT NULL REFERENCES employee(employee_id) ON DELETE RESTRICT,
    labor_hours    REAL NOT NULL CHECK (labor_hours > 0),
    price_charged  REAL NOT NULL CHECK (price_charged >= 0),
    PRIMARY KEY (work_order_id, service_id)
);

-- M:N work_order <-> part
CREATE TABLE work_order_part (
    work_order_id  INTEGER NOT NULL REFERENCES work_order(work_order_id) ON DELETE CASCADE,
    part_id        INTEGER NOT NULL REFERENCES part(part_id) ON DELETE RESTRICT,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price     REAL NOT NULL CHECK (unit_price >= 0),   -- price at time of sale
    PRIMARY KEY (work_order_id, part_id)
);

-- ---------------------------------------------------------------------
-- Billing
-- ---------------------------------------------------------------------
CREATE TABLE invoice (
    invoice_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    work_order_id  INTEGER NOT NULL UNIQUE REFERENCES work_order(work_order_id) ON DELETE RESTRICT, -- 1:1
    issue_date     TEXT NOT NULL,
    labor_total    REAL NOT NULL CHECK (labor_total >= 0),
    parts_total    REAL NOT NULL CHECK (parts_total >= 0),
    tax            REAL NOT NULL CHECK (tax >= 0),
    total          REAL NOT NULL CHECK (total >= 0)
);

CREATE TABLE payment (
    payment_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id    INTEGER NOT NULL REFERENCES invoice(invoice_id) ON DELETE CASCADE,
    payment_date  TEXT NOT NULL,
    amount        REAL NOT NULL CHECK (amount > 0),
    method        TEXT NOT NULL CHECK (method IN ('Cash','Credit Card','Debit Card','Check'))
);

-- ---------------------------------------------------------------------
-- Indexes for common lookups
-- ---------------------------------------------------------------------
CREATE INDEX idx_vehicle_customer   ON vehicle(customer_id);
CREATE INDEX idx_appt_vehicle       ON appointment(vehicle_id);
CREATE INDEX idx_appt_time          ON appointment(scheduled_at);
CREATE INDEX idx_wo_vehicle         ON work_order(vehicle_id);
CREATE INDEX idx_wo_status          ON work_order(status);
CREATE INDEX idx_wos_mechanic       ON work_order_service(mechanic_id);
CREATE INDEX idx_payment_invoice    ON payment(invoice_id);
CREATE INDEX idx_customer_name      ON customer(last_name, first_name);

-- ---------------------------------------------------------------------
-- Triggers: business rules the CHECK constraints can't express
-- ---------------------------------------------------------------------
-- Only employees with role 'Mechanic' may be assigned to perform a service.
CREATE TRIGGER trg_wos_mechanic_role
BEFORE INSERT ON work_order_service
FOR EACH ROW
WHEN (SELECT role FROM employee WHERE employee_id = NEW.mechanic_id) <> 'Mechanic'
BEGIN
    SELECT RAISE(ABORT, 'Assigned employee is not a mechanic');
END;

-- Only Service Advisors or Managers may open work orders.
CREATE TRIGGER trg_wo_advisor_role
BEFORE INSERT ON work_order
FOR EACH ROW
WHEN (SELECT role FROM employee WHERE employee_id = NEW.advisor_id) NOT IN ('Service Advisor','Manager')
BEGIN
    SELECT RAISE(ABORT, 'Work orders must be opened by a Service Advisor or Manager');
END;

-- Using a part on a work order decrements inventory (CHECK >= 0 blocks overselling).
CREATE TRIGGER trg_wop_stock_out
AFTER INSERT ON work_order_part
FOR EACH ROW
BEGIN
    UPDATE part SET quantity_in_stock = quantity_in_stock - NEW.quantity
    WHERE part_id = NEW.part_id;
END;

-- Removing a part line returns it to stock.
CREATE TRIGGER trg_wop_stock_return
AFTER DELETE ON work_order_part
FOR EACH ROW
BEGIN
    UPDATE part SET quantity_in_stock = quantity_in_stock + OLD.quantity
    WHERE part_id = OLD.part_id;
END;

-- A payment may not push total paid above the invoice total.
CREATE TRIGGER trg_payment_no_overpay
BEFORE INSERT ON payment
FOR EACH ROW
WHEN (SELECT COALESCE(SUM(amount),0) FROM payment WHERE invoice_id = NEW.invoice_id) + NEW.amount
     > (SELECT total FROM invoice WHERE invoice_id = NEW.invoice_id) + 0.005
BEGIN
    SELECT RAISE(ABORT, 'Payment exceeds remaining invoice balance');
END;

-- ---------------------------------------------------------------------
-- Convenience view: invoice balance
-- ---------------------------------------------------------------------
CREATE VIEW invoice_balance AS
SELECT i.invoice_id,
       i.work_order_id,
       i.total,
       ROUND(COALESCE(SUM(p.amount), 0), 2)            AS amount_paid,
       ROUND(i.total - COALESCE(SUM(p.amount), 0), 2)  AS balance_due
FROM invoice i
LEFT JOIN payment p ON p.invoice_id = i.invoice_id
GROUP BY i.invoice_id;
