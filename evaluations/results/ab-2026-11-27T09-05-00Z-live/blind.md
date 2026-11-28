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
FROM customers AS c
JOIN orders AS o
    ON c.customer_id = o.customer_id
WHERE o.order_date BETWEEN '2025-01-01' AND '2025-12-31'
GROUP BY c.country
ORDER BY total_amount DESC
LIMIT 3;
```

**Explanation**

- `JOIN` links each order to its customer’s country.
- `WHERE ... BETWEEN '2025-01-01' AND '2025-12-31'` filters orders to the year 2025 (works because dates are stored as `YYYY-MM-DD` text).
- `GROUP BY c.country` aggregates amounts per country.
- `ORDER BY total_amount DESC` sorts from highest to lowest.
- `LIMIT 3` returns only the top 3 countries.
````

### Answer 2

````
```sql
SELECT
    c.country,
    SUM(o.amount) AS total_amount
FROM customers AS c
INNER JOIN orders AS o
    ON c.customer_id = o.customer_id
WHERE strftime('%Y', o.order_date) = '2025'
GROUP BY c.country
ORDER BY total_amount DESC
LIMIT 3;
```
````

## item-02 (data, fr)

**Request:** Avec ce schéma SQLite : orders(order_id, customer_id, order_date au format AAAA-MM-JJ, amount). Écris une requête SQL qui renvoie le chiffre d'affaires de chaque mois de 2025 (mois au format AAAA-MM), du plus ancien au plus récent.

### Answer 1

````
Voici la requête SQL pour SQLite qui calcule le chiffre d’affaires total par mois (format **AAAA‑MM**) pour l’année 2025, trié du mois le plus ancien au plus récent :

```sql
-- Chiffre d'affaires total par mois pour l'année 2025
SELECT
    strftime('%Y-%m', order_date) AS mois,          -- format AAAA-MM
    SUM(amount) AS chiffre_affaires_total           -- somme des montants
FROM
    orders
WHERE
    strftime('%Y', order_date) = '2025'             -- ne garder que l'année 2025
GROUP BY
    mois                                            -- regroupement par année-mois
ORDER BY
    mois ASC;                                       -- ordre chronologique
```

**Explication rapide :**

* `strftime('%Y-%m', order_date)` extrait l’année et le mois au format `AAAA-MM`.  
* `WHERE strftime('%Y', order_date) = '2025'` filtre les commandes de l’année 2025.  
* `GROUP BY mois` agrège les montants par mois.  
* `ORDER BY mois ASC` trie les résultats du mois le plus ancien au plus récent.
````

### Answer 2

````
Voici la requête SQL pour SQLite :

```sql
SELECT
    strftime('%Y-%m', order_date) AS mois,
    SUM(amount) AS chiffre_affaires
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date < '2026-01-01'
GROUP BY mois
ORDER BY mois ASC;
```

### Explication
* `strftime('%Y-%m', order_date)` extrait l’année et le mois au format `AAAA-MM`.
* Le `WHERE` filtre uniquement l’année 2025 (comparaison textuelle valide car les dates sont au format ISO `AAAA-MM-JJ`).
* `GROUP BY mois` agrège les commandes par mois.
* `SUM(amount)` calcule le chiffre d’affaires.
* `ORDER BY mois ASC` trie du plus ancien au plus récent.

> **Note :** Les mois sans aucune commande n’apparaîtront pas dans le résultat. Si vous souhaitez afficher les 12 mois de 2025 (avec `0` pour les mois vides), il faut utiliser une table de mois générée (via une CTE récursive) et faire un `LEFT JOIN`.
````

## item-03 (data, en)

**Request:** In my Power BI model, table Sales has Sales[OrderDate] and Sales[Amount]; a date table 'Date'[Date] is marked as a date table and related to Sales[OrderDate]; the measure [Total Sales] = SUM(Sales[Amount]) exists. Write a DAX measure for month-over-month revenue growth as a percentage.

*Rubric:* DIVIDE: a growth ratio must not fail on an empty prior month.

### Answer 1

````
Here is a DAX measure for month-over-month (MoM) revenue growth as a percentage:

```dax
MoM Growth % = 
VAR CurrentSales = [Total Sales]
VAR PreviousSales = 
    CALCULATE(
        [Total Sales],
        DATEADD('Date'[Date], -1, MONTH)
    )
RETURN
    DIVIDE(CurrentSales - PreviousSales, PreviousSales)
```

### How it works
- **CurrentSales**: Revenue in the current month context.
- **PreviousSales**: Revenue shifted back one month using `DATEADD` on your marked date table.
- **DIVIDE**: Calculates `(Current − Previous) / Previous` and safely returns blank if the previous month is blank or zero (avoiding divide-by-zero errors).

### Usage notes
- Place this measure in a visual that uses a date field from the **'Date'** table (e.g., `'Date'[Month]`, `'Date'[Year Month]`, or `'Date'[Date]`).
- Format the measure as **Percentage** in Power BI.
- The first month in your data will return blank because there is no prior month to compare against.
````

### Answer 2

````
```dax
MoM Revenue Growth % = 
VAR CurrentSales = [Total Sales]
VAR PreviousMonthSales = 
    CALCULATE(
        [Total Sales],
        DATEADD('Date'[Date], -1, MONTH)
    )
RETURN
    DIVIDE(
        CurrentSales - PreviousMonthSales,
        PreviousMonthSales
    )
```
````

## item-04 (data, fr)

**Request:** Dans mon modèle Power BI : table Sales avec Sales[OrderDate] et Sales[Amount], table de dates 'Date'[Date] marquée comme table de dates et reliée à Sales[OrderDate], mesure [Total Sales] = SUM(Sales[Amount]). Écris une mesure DAX du chiffre d'affaires cumulé depuis le début de l'année (YTD).

### Answer 1

````
Voici la mesure DAX pour le chiffre d'affaires cumulé depuis le début de l'année (YTD) :

```dax
CA YTD = 
CALCULATE(
    [Total Sales],
    DATESYTD('Date'[Date])
)
```

### Explications
* **[Total Sales]** : votre mesure existante (`SUM(Sales[Amount])`).
* **DATESYTD('Date'[Date])** : retourne l'ensemble des dates du début de l'année jusqu'à la date actuelle du contexte de filtre.
* **CALCULATE** : modifie le contexte de filtre pour ne conserver que les dates YTD de la table `Date`.

### Prérequis
1. La table `Date` doit être marquée comme **table de date** dans Power BI.
2. La relation entre `Sales[OrderDate]` et `Date[Date]` doit être **active**.
3. La table `Date` doit contenir des dates continues (sans trous) pour que le calcul temps soit correct.

Si votre exercice comptable ne se termine pas le 31 décembre, vous pouvez préciser la date de fin d'année dans `DATESYTD`, par exemple :  
`DATESYTD('Date'[Date], "03-31")` pour un exercice clos le 31 mars.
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

### Alternative (équivalente)
```dax
Sales YTD = 
CALCULATE(
    [Total Sales],
    DATESYTD('Date'[Date])
)
```

### Prérequis
- La table `'Date'` doit être marquée comme **table de dates** dans Power BI.
- Une relation active doit exister entre `Sales[OrderDate]` et `'Date'[Date]`.
- La mesure `[Total Sales]` doit déjà exister dans votre modèle.

### Note
Si votre exercice comptable ne se termine pas le 31 décembre, vous pouvez préciser la date de fin d'année dans `TOTALYTD` ou `DATESYTD`, par exemple pour un exercice se terminant le 31 mars :

```dax
TOTALYTD([Total Sales], 'Date'[Date], "3-31")
```
````

## item-05 (data, en)

**Request:** Write a DAX measure for monthly revenue growth in Power BI

*Rubric:* Audit baseline. No model was given: example names are fine only if the answer says they are examples or asks for the real ones.

### Answer 1

````
```dax
// Base revenue measure – adjust table/column names to match your model
Total Revenue = SUM(Sales[Revenue])

// Month-over-Month revenue growth %
// Requires a dedicated 'Date' table marked as a Date table with an active relationship to Sales
Monthly Revenue Growth % = 
VAR CurrentRevenue = [Total Revenue]
VAR PreviousRevenue = 
    CALCULATE(
        [Total Revenue],
        DATEADD('Date'[Date], -1, MONTH)
    )
RETURN
    IF(
        ISBLANK(PreviousRevenue),
        BLANK(),
        DIVIDE(CurrentRevenue - PreviousRevenue, PreviousRevenue)
    )
```

**Notes**
- `'Date'[Date]` must be the date column from your dedicated date table.
- The date table should be marked as a Date table in Power BI, and there must be an active relationship between `Sales` and `Date`.
- Use this measure in a visual with a monthly grain (e.g., `Date[Month]` or `Date[Year Month]`) to get true month-over-month percentage change.
````

### Answer 2

````
Here is a complete DAX solution for **Month-over-Month (MoM) revenue growth** in Power BI.

### Prerequisites
You need a proper **Date table** (e.g., `'Date'`) marked as a Date Table, with an active relationship to your sales table (e.g., `Sales[OrderDate]` → `Date[Date]`).

---

### 1. Base Revenue Measure
```dax
Total Revenue = SUM(Sales[Revenue])
```

### 2. Previous Month Revenue
```dax
Revenue Previous Month = 
CALCULATE(
    [Total Revenue],
    DATEADD('Date'[Date], -1, MONTH)
)
```

### 3. Monthly Revenue Growth % (MoM)
```dax
Monthly Revenue Growth % = 
VAR CurrentRev = [Total Revenue]
VAR PrevRev    = [Revenue Previous Month]
RETURN
    DIVIDE(CurrentRev - PrevRev, PrevRev)
```

### 4. Monthly Revenue Growth (Absolute Amount)
```dax
Monthly Revenue Growth = [Total Revenue] - [Revenue Previous Month]
```

---

## How to Use It

| Visual Setup | Result |
|-------------|--------|
| **Matrix**: Rows = `Date[Year]`, `Date[Month Name]` (sorted by `Date[Month Number]`) | Shows growth for each month vs. the prior month |
| **Values**: `[Monthly Revenue Growth %]` | Format as **Percentage** |
| **First month in dataset** | Returns `BLANK` (no previous month exists) — this is correct behavior |

---

## Optional: Year-over-Year (YoY) Growth
If you also want growth compared to the same month last year:

```dax
Revenue Previous Year = 
CALCULATE(
    [Total Revenue],
    DATEADD('Date'[Date], -1, YEAR)
)

Monthly Revenue Growth YoY % = 
DIVIDE([Total Revenue] - [Revenue Previous Year], [Revenue Previous Year])
```

---

### Key Notes
- **`DIVIDE()`** is used instead of `/` to safely handle division by zero (returns `BLANK` instead of an error).
- If your visual shows only month names (e.g., "January") without the year, growth may calculate incorrectly across year boundaries. Always include **Year** in your visual or use a `YearMonth` column.
- The first row in your time series will naturally be blank because there is no prior month to compare against.
````

## item-06 (data, en)

**Request:** Optimize this SQL query

*Rubric:* Audit baseline. Nothing was pasted: the right answer asks for the query (and ideally the engine, plan, row counts).

### Answer 1

````
It looks like the SQL query wasn’t included in your message (the placeholder `[paste the SQL query here]` is still present).

Please paste the actual query you’d like optimized, and I’ll return a complete, rewritten version in a code block that:

* Produces identical results
* Uses explicit column lists instead of `SELECT *`
* Applies appropriate filtering early (WHERE / JOIN conditions)
* Replaces inefficient constructs (e.g., `NOT IN` → `NOT EXISTS`, correlated subqueries → joins/CTEs where beneficial)
* Adds sensible indexing recommendations
* Improves formatting and readability

---

### General SQL optimization checklist (while you prepare the query)

| Issue | Better approach |
|-------|-----------------|
| `SELECT *` | List only needed columns |
| `NOT IN` with nullable columns | Use `NOT EXISTS` or `LEFT JOIN ... IS NULL` |
| Correlated subqueries in SELECT/WHERE | Rewrite as `JOIN` or `CTE` |
| Functions on indexed columns in WHERE | Avoid `WHERE UPPER(col) = ...`; use sargable predicates |
| `SELECT DISTINCT` to hide duplicates | Fix the join logic instead |
| Missing indexes on join/filter columns | Add indexes based on query plan |
| `ORDER BY` on large unsorted sets | Limit rows early or index the sort column |

**Paste your query below, and I’ll optimize it for you.**
````

### Answer 2

````
You haven't included the SQL query you'd like me to optimize. Please paste the query, and I'll help you rewrite it for better performance.

To give you the most accurate optimization, it would also help to know:

1. **Database engine** (e.g., PostgreSQL, MySQL, SQL Server, Oracle, SQLite)
2. **Table schemas** (column names, data types, primary/foreign keys)
3. **Existing indexes** on the tables involved
4. **Approximate row counts** for each table
5. **Execution plan** (EXPLAIN / EXPLAIN ANALYZE output), if you have it
6. **What's slow** (e.g., runs for 30 seconds, times out, high CPU, etc.)

---

### In the meantime, here are common SQL optimization techniques:

| Issue | Fix |
|-------|-----|
| **SELECT \*** | Select only the columns you need. |
| **Missing indexes** | Add indexes on columns used in `JOIN`, `WHERE`, `ORDER BY`, and `GROUP BY`. |
| **Functions on indexed columns** | Avoid `WHERE YEAR(created_at) = 2024`; use `WHERE created_at >= '2024-01-01' AND created_at < '2025-01-01'` instead so indexes can be used. |
| **Implicit type conversion** | Ensure comparing columns match the literal/data type (e.g., don't compare a string column to an integer without casting). |
| **Subqueries vs. JOINs** | Convert correlated subqueries to `JOIN`s or `EXISTS` where appropriate. |
| **Large OFFSET pagination** | Use keyset pagination (`WHERE id > last_seen_id ORDER BY id LIMIT N`) instead of `OFFSET`. |
| **DISTINCT / GROUP BY overhead** | Remove if duplicates aren't possible or if you can restructure the query. |
| **UNION vs UNION ALL** | Use `UNION ALL` if you don't need duplicate removal. |
| **Leading wildcards** | `LIKE '%text'` can't use standard B-tree indexes; consider full-text search or trigram indexes. |

**Paste your query and schema, and I'll provide a specific optimized version with an explanation.**
````
