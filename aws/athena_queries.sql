-- Athena queries from Module 2 / Module 3 (database: expense_db, table: expense_tableexpenses)

-- Monthly expense calculation
SELECT month, SUM(amount) AS total_expense FROM expenses GROUP BY month;

-- Category-wise spending
SELECT category, SUM(amount) AS total FROM expenses GROUP BY category;

-- Top spending categories
SELECT category, SUM(amount) AS total FROM expenses
GROUP BY category ORDER BY total DESC LIMIT 5;

-- Maximum / total / minimum / record count (Figures 3.1 - 3.4)
SELECT MAX(amount) AS max_expense FROM expense_tableexpenses;
SELECT SUM(amount) AS total_expense FROM expense_tableexpenses;
SELECT MIN(amount) AS min_expense FROM expense_tableexpenses;
SELECT COUNT(*) AS total_records FROM expense_tableexpenses;

-- Advanced query (Figure 3.5)
WITH base AS (
  SELECT expense_id, date, category, amount, payment_method, city, note,
         SUM(amount) OVER () AS grand_total,
         COUNT(*) OVER () AS total_records,
         SUM(amount) OVER (PARTITION BY category) AS category_total,
         SUM(amount) OVER (PARTITION BY city) AS city_total,
         AVG(amount) OVER () AS average_expense,
         MAX(amount) OVER () AS highest_expense,
         MIN(amount) OVER () AS lowest_expense,
         COUNT(*) OVER (PARTITION BY payment_method) AS payment_method_usage_count
  FROM expense_tableexpenses
),
most_used AS (
  SELECT payment_method FROM expense_tableexpenses
  GROUP BY payment_method ORDER BY COUNT(*) DESC LIMIT 1
)
SELECT b.*, m.payment_method AS most_used_payment_method
FROM base b CROSS JOIN most_used m;
