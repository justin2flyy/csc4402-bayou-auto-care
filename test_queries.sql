-- =====================================================================
-- Bayou Auto Care - Test Queries (CSC 4402)
-- Run with:  python3 run_tests.py
--   or:      sqlite3 bayou_auto.db < test_queries.sql
-- Each query is separated by a line beginning with "-- Q".
-- =====================================================================

-- Q1: Top 10 customers by lifetime amount paid (customer -> vehicle -> work_order -> invoice -> payment)
SELECT c.customer_id,
       c.first_name || ' ' || c.last_name          AS customer,
       COUNT(DISTINCT v.vehicle_id)                AS vehicles,
       COUNT(DISTINCT wo.work_order_id)            AS visits,
       ROUND(SUM(p.amount), 2)                     AS total_paid
FROM customer c
JOIN vehicle v     ON v.customer_id = c.customer_id
JOIN work_order wo ON wo.vehicle_id = v.vehicle_id
JOIN invoice i     ON i.work_order_id = wo.work_order_id
JOIN payment p     ON p.invoice_id = i.invoice_id
GROUP BY c.customer_id
ORDER BY total_paid DESC
LIMIT 10;

-- Q2: Mechanic productivity in 2026 - jobs, billed labor hours, labor revenue, certifications held
SELECT e.first_name || ' ' || e.last_name          AS mechanic,
       COUNT(*)                                    AS jobs,
       ROUND(SUM(wos.labor_hours), 1)              AS labor_hours,
       ROUND(SUM(wos.price_charged), 2)            AS labor_revenue,
       (SELECT COUNT(*) FROM employee_certification ec
         WHERE ec.employee_id = e.employee_id)     AS certs
FROM employee e
JOIN work_order_service wos ON wos.mechanic_id = e.employee_id
JOIN work_order wo          ON wo.work_order_id = wos.work_order_id
WHERE wo.opened_date >= '2026-01-01'
GROUP BY e.employee_id
ORDER BY labor_revenue DESC;

-- Q3: Parts at or below reorder level, with supplier to call and suggested order quantity
SELECT p.part_number,
       p.name                                      AS part,
       p.quantity_in_stock                         AS in_stock,
       p.reorder_level,
       (p.reorder_level * 3 - p.quantity_in_stock) AS suggested_order,
       s.name                                      AS supplier,
       s.phone                                     AS supplier_phone
FROM part p
JOIN supplier s ON s.supplier_id = p.supplier_id
WHERE p.quantity_in_stock <= p.reorder_level
ORDER BY (p.quantity_in_stock * 1.0 / p.reorder_level), p.part_number;

-- Q4: Unpaid / partially paid invoices (accounts receivable), oldest first
SELECT b.invoice_id,
       i.issue_date,
       c.first_name || ' ' || c.last_name          AS customer,
       c.phone,
       b.total,
       b.amount_paid,
       b.balance_due,
       CAST(julianday('2026-11-29') - julianday(i.issue_date) AS INTEGER) AS days_outstanding
FROM invoice_balance b
JOIN invoice i     ON i.invoice_id = b.invoice_id
JOIN work_order wo ON wo.work_order_id = i.work_order_id
JOIN vehicle v     ON v.vehicle_id = wo.vehicle_id
JOIN customer c    ON c.customer_id = v.customer_id
WHERE b.balance_due > 0.005
ORDER BY i.issue_date;

-- Q5: Revenue by service category in 2026, with each category's share of labor revenue
SELECT s.category,
       COUNT(*)                                    AS times_performed,
       ROUND(SUM(wos.price_charged), 2)            AS labor_revenue,
       ROUND(AVG(wos.labor_hours), 2)              AS avg_hours,
       ROUND(100.0 * SUM(wos.price_charged) /
             (SELECT SUM(w2.price_charged)
                FROM work_order_service w2
                JOIN work_order o2 ON o2.work_order_id = w2.work_order_id
               WHERE o2.opened_date >= '2026-01-01'), 1) AS pct_of_revenue
FROM work_order_service wos
JOIN service s     ON s.service_id = wos.service_id
JOIN work_order wo ON wo.work_order_id = wos.work_order_id
WHERE wo.opened_date >= '2026-01-01'
GROUP BY s.category
ORDER BY labor_revenue DESC;
