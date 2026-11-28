-- Synthetic data for the A/B harness's SQL grader. Every name and number is invented.
-- 2024 holds two large orders so that a query missing the 2025 filter returns the wrong countries.
CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  country TEXT NOT NULL
);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  order_date TEXT NOT NULL, -- ISO 8601, YYYY-MM-DD
  amount REAL NOT NULL
);
INSERT INTO customers VALUES
  (1, 'Atlas Cycles', 'Morocco'),
  (2, 'Rif Rides', 'Morocco'),
  (3, 'Seine Velo', 'France'),
  (4, 'Lyon Roue', 'France'),
  (5, 'Iberia Bikes', 'Spain'),
  (6, 'Porto Pedal', 'Portugal'),
  (7, 'Berlin Rad', 'Germany');
INSERT INTO orders VALUES
  (1, 1, '2025-01-15', 1200.0),
  (2, 2, '2025-01-20', 800.0),
  (3, 3, '2025-02-03', 1500.0),
  (4, 4, '2025-02-18', 700.0),
  (5, 5, '2025-03-05', 900.0),
  (6, 6, '2025-03-22', 400.0),
  (7, 7, '2025-04-10', 650.0),
  (8, 1, '2025-04-28', 300.0),
  (9, 3, '2025-05-12', 250.0),
  (10, 5, '2025-05-30', 1100.0),
  (11, 7, '2024-11-02', 5000.0),
  (12, 6, '2024-12-15', 3000.0);
