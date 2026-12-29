-- analysis.sql: SQL analysis of daily USD/CAD exchange rates stored in canpulse.db
--
-- The queries work on ALL the data in the rates table, whatever date range it covers:
--   source = 'valet'  -> current Bank of Canada data (2017 onward)
--   source = 'legacy' -> older Bank of Canada data (before 2017)
-- As more data is loaded, every query automatically includes it, no changes needed.
--
-- Table: rates(date TEXT PRIMARY KEY, rate REAL, source TEXT)
-- rate = Canadian dollars needed to buy 1 US dollar
--   higher rate = WEAKER Canadian dollar, lower rate = STRONGER Canadian dollar
--
-- Run these in any SQLite tool (e.g. DB Browser for SQLite)


-- ============================================================================
-- 1. YEARLY SUMMARY
-- ============================================================================
-- What it does:
--   For each year: the average rate, the lowest and highest rate, the "swing"
--   (highest minus lowest, i.e. how much the rate moved) and the number of trading days.
--
-- Real-world uses:
--   - A Canadian business that buys from US suppliers can budget for next year
--     using past averages and see how much its costs could swing.
--   - A student paying US tuition or a family sending money abroad can see
--     which years the CAD was strong (cheaper) or weak (more expensive).
--   - Economists compare calm years with volatile ones: a big swing points to
--     a turbulent year, e.g. 2020 during COVID.
-- ============================================================================
SELECT substr(date, 1, 4)              AS year,
       ROUND(AVG(rate), 4)             AS avg_rate,
       MIN(rate)                       AS low,
       MAX(rate)                       AS high,
       ROUND(MAX(rate) - MIN(rate), 4) AS swing,
       COUNT(*)                        AS trading_days
FROM rates
GROUP BY year
ORDER BY year;


-- ============================================================================
-- 2. MONTHLY AVERAGES FOR ONE YEAR
-- ============================================================================
-- What it does:
--   For a chosen year, the average, lowest and highest rate in each month.
--   Change '2025' to any year.
--
-- Real-world uses:
--   - Planning a trip to the US: see which months the CAD tends to be stronger.
--   - A company converting US sales back into CAD each month can report
--     monthly exchange-rate effects to its finance team.
--   - Zooming into a crisis: run it for 2020 and look at March, when COVID hit.
-- ============================================================================
SELECT substr(date, 1, 7)  AS month,
       ROUND(AVG(rate), 4) AS avg_rate,
       MIN(rate)           AS low,
       MAX(rate)           AS high
FROM rates
WHERE substr(date, 1, 4) = '2025'
GROUP BY month
ORDER BY month;


-- ============================================================================
-- 3. ALL-TIME EXTREMES
-- ============================================================================
-- What it does:
--   The single day the CAD was weakest (highest rate) and the single day
--   it was strongest (lowest rate), with dates.
--
-- Real-world uses:
--   - News and finance articles: "the Canadian dollar hit its lowest level since..."
--   - Gives context for today's rate: is it close to a record high or low?
--   - Risk planning: the worst rate on record shows how bad things can get
--     for anyone who has to pay in US dollars.
-- ============================================================================
SELECT 'CAD weakest'   AS label, date, rate FROM (SELECT date, rate FROM rates ORDER BY rate DESC LIMIT 1)
UNION ALL
SELECT 'CAD strongest' AS label, date, rate FROM (SELECT date, rate FROM rates ORDER BY rate ASC LIMIT 1);


-- ============================================================================
-- 4. BIGGEST ONE-DAY MOVES (window function: LAG)
-- ============================================================================
-- What it does:
--   Compares each day's rate with the day before, then lists the 10 days with
--   the biggest jumps or drops (as an amount and as a %).
--   LAG(rate) looks at the PREVIOUS row's rate.
--
-- Real-world uses:
--   - Big one-day moves usually line up with real events: the COVID panic in
--     March 2020, interest-rate announcements, or tariff news. Matching dates to
--     news turns raw numbers into a story.
--   - Traders and banks use the size of past daily moves to measure risk:
--     "how much could we lose in one bad day?"
--   - Alerting: a pipeline can flag any day that moves more than usual.
-- ============================================================================
WITH daily AS (
    SELECT date,
           rate,
           LAG(rate) OVER (ORDER BY date) AS prev_rate
    FROM rates
)
SELECT date,
       prev_rate,
       rate,
       ROUND(rate - prev_rate, 4)                       AS change,
       ROUND(100.0 * (rate - prev_rate) / prev_rate, 2) AS pct_change
FROM daily
WHERE prev_rate IS NOT NULL
ORDER BY ABS(rate - prev_rate) DESC
LIMIT 10;


-- ============================================================================
-- 5. YEAR-OVER-YEAR CHANGE (CTE + window functions: FIRST_VALUE / LAST_VALUE)
-- ============================================================================
-- What it does:
--   For each year, the rate on the first trading day and the last trading day,
--   and the % change between them. Answers "did the CAD win or lose this year?"
--   Positive % = the CAD got WEAKER during the year. Negative % = STRONGER.
--
-- Real-world uses:
--   - Investors holding US stocks see how much of their return came from the
--     exchange rate alone.
--   - Year-end reports: "the CAD weakened X% against the USD this year."
--   - Different from query 1: query 1 shows the average and range, this one shows
--     the DIRECTION (where the year started vs where it ended).
-- ============================================================================
WITH yearly AS (
    SELECT substr(date, 1, 4) AS year,
           FIRST_VALUE(rate) OVER (PARTITION BY substr(date, 1, 4) ORDER BY date
               ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS first_rate,
           LAST_VALUE(rate)  OVER (PARTITION BY substr(date, 1, 4) ORDER BY date
               ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_rate
    FROM rates
)
SELECT DISTINCT year,
       first_rate,
       last_rate,
       ROUND(100.0 * (last_rate - first_rate) / first_rate, 2) AS pct_change
FROM yearly
ORDER BY year;


-- ============================================================================
-- 6. 30-DAY ROLLING AVERAGE (window function with a frame)
-- ============================================================================
-- What it does:
--   For each of the most recent 30 days, the average of that day and the
--   29 trading days before it. This smooths out daily noise so the trend is clear.
--   - Today's rate ABOVE the 30-day average -> the CAD has been weakening recently
--   - Today's rate BELOW the 30-day average -> the CAD has been strengthening
--
-- Real-world uses:
--   - The same idea as the "moving average" line on stock and currency charts
--     that traders and analysts watch every day.
--   - Deciding when to exchange money: if the rate is well above its recent
--     average, waiting might get a better rate (no guarantees!).
--   - Dashboards: a smooth trend line is easier to read than jumpy daily values.
-- ============================================================================
SELECT date,
       rate,
       ROUND(AVG(rate) OVER (ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW), 4) AS rolling_30d_avg
FROM rates
ORDER BY date DESC
LIMIT 30;


-- ============================================================================
-- 7. DAY-OF-WEEK PATTERN
-- ============================================================================
-- What it does:
--   The average rate for each weekday (Monday to Friday).
--   strftime('%w', date) gives 1 = Monday ... 5 = Friday (there are no weekend rates).
--
-- Real-world uses:
--   - Tests a common belief: "is it cheaper to exchange money on a certain day?"
--   - The averages are usually almost identical, which is a real finding too:
--     there is no meaningful day-of-week effect, so the day you exchange doesn't matter.
--   - This kind of hypothesis test is everyday work for data analysts:
--     "no pattern" is a valid, useful answer.
-- ============================================================================
SELECT CASE strftime('%w', date)
           WHEN '1' THEN 'Monday'
           WHEN '2' THEN 'Tuesday'
           WHEN '3' THEN 'Wednesday'
           WHEN '4' THEN 'Thursday'
           WHEN '5' THEN 'Friday'
       END                 AS weekday,
       ROUND(AVG(rate), 4) AS avg_rate,
       COUNT(*)            AS days
FROM rates
GROUP BY strftime('%w', date)
ORDER BY strftime('%w', date);