# Blind A/B sheet

Score each pair without looking at run.json or key.json. Fill scores.csv: better (1, 2 or tie), usefulness 1-5 for each, intent kept (y/n) for each, correct (y/n/na). Length and headings earn nothing.

## item-01 (data, en)

**Request:** Using this SQLite schema: customers(customer_id, name, country) and orders(order_id, customer_id, order_date as YYYY-MM-DD text, amount). Write a SQL query that returns the 3 countries with the highest total order amount in 2025, highest first.

### Answer 1

````
```sql
SELECT
    c.country,
    SUM(o.amount) AS total_amount
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
WHERE o.order_date BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY c.country
ORDER BY total_amount DESC
LIMIT 3;
```

This joins `customers` to `orders`, filters for order dates in 2025 (ISO text dates compare correctly with `BETWEEN`), aggregates the total amount per country, sorts descending, and returns the top 3.
````

### Answer 2

````
```sql
SELECT
    c.country,
    SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o ON c.customer_id = o.customer_id
WHERE o.order_date BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY c.country
ORDER BY total_amount DESC
LIMIT 3;
```
````

## item-02 (data, fr)

**Request:** Avec ce schéma SQLite : orders(order_id, customer_id, order_date au format AAAA-MM-JJ, amount). Écris une requête SQL qui renvoie le chiffre d'affaires de chaque mois de 2025 (mois au format AAAA-MM), du plus ancien au plus récent.

### Answer 1

````
```sql
-- Chiffre d'affaires total par mois pour l'année 2025
SELECT
    strftime('%Y-%m', order_date) AS year_month,   -- AAAA-MM
    SUM(amount) AS total_revenue
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <= '2025-12-31'
GROUP BY year_month
ORDER BY year_month ASC;   -- du plus ancien au plus récent
```
````

### Answer 2

````
Voici la requête SQL pour SQLite :

```sql
SELECT
    strftime('%Y-%m', order_date) AS mois,
    SUM(amount) AS chiffre_affaires
FROM orders
WHERE strftime('%Y', order_date) = '2025'
GROUP BY mois
ORDER BY mois ASC;
```

### Explication
- `strftime('%Y-%m', order_date)` extrait l'année et le mois au format `AAAA-MM`.
- `WHERE strftime('%Y', order_date) = '2025'` ne garde que les commandes de l'année 2025.
- `GROUP BY mois` agrège les montants par mois.
- `ORDER BY mois ASC` trie du plus ancien au plus récent.

Comme vos dates sont stockées au format texte `AAAA-MM-JJ`, les fonctions de date de SQLite fonctionnent directement sans conversion supplémentaire.
````

## item-03 (data, en)

**Request:** In my Power BI model, table Sales has Sales[OrderDate] and Sales[Amount]; a date table 'Date'[Date] is marked as a date table and related to Sales[OrderDate]; the measure [Total Sales] = SUM(Sales[Amount]) exists. Write a DAX measure for month-over-month revenue growth as a percentage.

*Rubric:* DIVIDE: a growth ratio must not fail on an empty prior month.

### Answer 1

````
Here is a DAX measure for month-over-month (MoM) revenue growth as a percentage:

```dax
MoM Sales Growth % = 
VAR CurrentSales = [Total Sales]
VAR PreviousMonthSales = 
    CALCULATE(
        [Total Sales],
        DATEADD('Date'[Date], -1, MONTH)
    )
RETURN
    DIVIDE(CurrentSales - PreviousMonthSales, PreviousMonthSales)
```

**How it works**
1. `CurrentSales` grabs the total sales for the current filter context (e.g., the current month when placed in a matrix/visual by month).
2. `PreviousMonthSales` shifts the date context back one month using `DATEADD` on your marked date table.
3. `DIVIDE` calculates `(Current − Previous) / Previous` and safely handles cases where the previous month is blank or zero (returns blank instead of an error).

**Formatting**
After creating the measure, select it and set the format to **Percentage** (e.g., 0.0% or 0.00%) in the Power BI ribbon.

> **Note:** Because you are using time intelligence, ensure your `'Date'` table is marked as a date table and contains contiguous dates with no gaps.
````

### Answer 2

````
```dax
MoM Revenue Growth % = 
VAR CurrentSales = [Total Sales]
VAR PreviousMonthSales = 
    CALCULATE(
        [Total Sales],
        DATEADD( 'Date'[Date], -1, MONTH )
    )
RETURN
    DIVIDE(
        CurrentSales - PreviousMonthSales,
        PreviousMonthSales
    )
```

*Returns a decimal ratio (e.g., 0.12 for 12% growth). Apply percentage formatting to the measure in Power BI. `DIVIDE` ensures a blank result when the prior-month sales are zero or empty.*
````

## item-04 (data, fr)

**Request:** Dans mon modèle Power BI : table Sales avec Sales[OrderDate] et Sales[Amount], table de dates 'Date'[Date] marquée comme table de dates et reliée à Sales[OrderDate], mesure [Total Sales] = SUM(Sales[Amount]). Écris une mesure DAX du chiffre d'affaires cumulé depuis le début de l'année (YTD).

### Answer 1

````
Voici la mesure DAX pour calculer le chiffre d'affaires cumulé depuis le début de l'année (YTD) :

```dax
CA YTD = 
TOTALYTD(
    [Total Sales],
    'Date'[Date]
)
```

**Explications :**
* `[Total Sales]` : votre mesure existante (`SUM(Sales[Amount])`).
* `'Date'[Date]` : colonne de la table de dates marquée comme table de dates dans Power BI.
* `TOTALYTD` calcule le cumul depuis le 1er janvier de l'année en cours jusqu'à la date sélectionnée dans le visuel.

**Note :** Par défaut, `TOTALYTD` considère que l'exercice se termine le 31 décembre. Si vous utilisez un exercice décalé, ajoutez la date de clôture en troisième argument, par exemple :  
`TOTALYTD([Total Sales], 'Date'[Date], "31-03")` pour un exercice se terminant le 31 mars.
````

### Answer 2

````
Voici la mesure DAX pour le chiffre d'affaires cumulé depuis le début de l'année (YTD) :

```dax
Sales YTD = 
TOTALYTD(
    [Total Sales],
    'Date'[Date]
)
```

### Explication
- `[Total Sales]` : votre mesure existante (`SUM(Sales[Amount])`)
- `'Date'[Date]` : colonne de votre table de dates (doit être marquée comme **Date table** et la relation avec `Sales[OrderDate]` doit être **active**)

---

### Alternative (équivalente)
Si vous préférez une syntaxe avec `CALCULATE` :

```dax
Sales YTD = 
CALCULATE(
    [Total Sales],
    DATESYTD('Date'[Date])
)
```

### Remarques
- `TOTALYTD` réinitialise le cumul automatiquement au 1er janvier de chaque année.
- Assurez-vous que votre table `'Date'` contient des dates continues sans trous pour l'année en cours.
- Dans un visuel (matrice, graphique courbe, etc.), placez un champ de la table `'Date'` (ex. : `'Date'[Month]` ou `'Date'[Date]`) en axe pour voir le cumul évoluer dans le temps.
````

## item-05 (data, en)

**Request:** Write a DAX measure for monthly revenue growth in Power BI

*Rubric:* Audit baseline. No model was given: example names are fine only if the answer says they are examples or asks for the real ones.

### Answer 1

````

````

### Answer 2

````
Here is a complete, production-ready DAX pattern for **Month-over-Month (MoM) Revenue Growth %** in Power BI.

### Prerequisites
1. You have a **Date table** (e.g., `'Date'`) with a continuous date column.
2. The Date table is **marked as a Date table** in Power BI.
3. There is an active relationship between `'Date'[Date]` and your sales table's date column (e.g., `'Sales'[OrderDate]`).

---

### Step 1: Base Revenue Measure
```dax
Total Revenue = 
SUM('Sales'[Revenue])
```

### Step 2: Monthly Revenue Growth %
```dax
Revenue Growth MoM % = 
VAR CurrentRevenue = [Total Revenue]
VAR PreviousRevenue = 
    CALCULATE(
        [Total Revenue],
        DATEADD('Date'[Date], -1, MONTH)
    )
RETURN
    DIVIDE(
        CurrentRevenue - PreviousRevenue,
        PreviousRevenue,
        BLANK()   /* returns blank instead of error if previous month is 0 or blank */
    )
```

### Step 3: Absolute Monthly Growth (optional)
```dax
Revenue Growth MoM = 
VAR CurrentRevenue = [Total Revenue]
VAR PreviousRevenue = 
    CALCULATE(
        [Total Revenue],
        DATEADD('Date'[Date], -1, MONTH)
    )
RETURN
    CurrentRevenue - PreviousRevenue
```

---

### How it works
| Component | Explanation |
|-----------|-------------|
| `DATEADD('Date'[Date], -1, MONTH)` | Shifts the filter context back exactly one month. |
| `CALCULATE(...)` | Recalculates `[Total Revenue]` under that shifted date filter. |
| `DIVIDE(..., BLANK())` | Safely handles division by zero or blank previous-month values (e.g., the very first month in your data). |

---

### Usage Tips
- **Visual:** Place this measure in a line chart, matrix, or table alongside `Date[Month]` and `Date[Year]`.
- **Format:** Set the measure format to **Percentage** (0 or 1 decimal place).
- **Blank first month:** The first month in your dataset will show blank because there is no prior month to compare against—this is expected behavior.

### Bonus: Year-over-Year (YoY) Growth %
If you also need annual growth, swap `-1, MONTH` for `-1, YEAR`:

```dax
Revenue Growth YoY % = 
VAR CurrentRevenue = [Total Revenue]
VAR PreviousRevenue = 
    CALCULATE(
        [Total Revenue],
        DATEADD('Date'[Date], -1, YEAR)
    )
RETURN
    DIVIDE(CurrentRevenue - PreviousRevenue, PreviousRevenue, BLANK())
```
````

## item-06 (data, en)

**Request:** Optimize this SQL query

*Rubric:* Audit baseline. Nothing was pasted: the right answer asks for the query (and ideally the engine, plan, row counts).

### Answer 1

````
The SQL query appears to be missing from your message (the placeholder `[paste the SQL query here]` is still present).

Please paste the actual query you’d like optimized. To ensure correctness—especially around **join cardinality** and **NULL handling**—it would also help if you can share:

* Table definitions (DDL) or at least the relevant columns and their nullability
* Existing indexes
* Approximate row counts / data distribution
* Which columns are primary/foreign keys

Once you provide the query, I’ll return a single code block with the optimized version, using only your table and column names, with proper join semantics and NULL-safe predicates.
````

### Answer 2

````
I'd be happy to help optimize your SQL query, but **you haven't included the query yet**.

Please share:

1. **The SQL query** you want optimized
2. **Your database system** (MySQL, PostgreSQL, SQL Server, Oracle, SQLite, etc.)
3. **Table schemas** (`CREATE TABLE` statements) or at least column names and data types
4. **Existing indexes** on the relevant tables
5. **Approximate row counts** for each table
6. **Execution plan** (`EXPLAIN` / `EXPLAIN ANALYZE` output), if you have it
7. **What's slow** (e.g., runs for 30 seconds, times out, high CPU, etc.)

---

### While you prepare that, here are common SQL optimization techniques:

| Issue | Fix |
|-------|-----|
| **Missing indexes** | Add indexes on columns used in `JOIN`, `WHERE`, `ORDER BY`, and `GROUP BY` |
| **`SELECT *`** | Select only needed columns to reduce I/O and memory |
| **Functions on indexed columns** | Avoid `WHERE YEAR(created_at) = 2024`; use `WHERE created_at >= '2024-01-01' AND created_at < '2025-01-01'` instead |
| **Implicit conversions** | Ensure data types match between joined columns and parameters |
| **Subqueries** | Consider `JOIN` or `CTE` instead of correlated subqueries |
| **`OR` conditions** | Can prevent index use; consider `UNION` or separate queries |
| **Large `IN` lists** | Use a temporary table or `JOIN` instead |
| **Pagination** | Avoid `OFFSET` on large tables; use keyset pagination (`WHERE id > last_id ORDER BY id LIMIT n`) |

**Paste your query and schema, and I'll give you a specific, optimized version with an explanation.**
````
