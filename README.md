# ETL Pipeline in Python — with data quality done properly

Most of my ETL experience is SSIS and Azure Data Factory, but the ideas are
the same everywhere: extract, validate, transform, load — and never let a bad
row through quietly. This project rebuilds that pattern in plain Python so the
whole thing is readable in one sitting. **Demo project; the source data is
synthetic**, with realistic dirt baked in on purpose.

## The pipeline

```
raw_sales.csv → extract → validate → transform → SQLite (fact_sales)
                                  ↘ quarantine.csv (bad rows + reasons)
```

1. **Extract** — reads the raw CSV, fails fast if expected columns are missing.
2. **Validate** — five row-level checks in `src/data_quality.py`: required
   fields present, positive integer quantity, sane unit price, discount in
   [0, 0.9], plausible order date. Failures land in `quarantine.csv` **with the
   reason attached** — nothing is dropped silently.
3. **Transform** — type coercion, derived `line_total`, `loaded_at` audit stamp.
4. **Load** — `INSERT OR REPLACE` keyed on `order_line_id`, so re-running the
   pipeline is idempotent. Run it twice, get the same table.

## Try it

```bash
pip install -r requirements.txt
cd data && python generate_source.py && cd ..   # builds the dirty extract
python -m src.etl --config config.yaml
```

Then check `output/quarantine.csv` — around 6% of rows should be there, each
with a `_dq_reason` explaining what was wrong with it — and query
`output/sales.db`:

```sql
SELECT COUNT(*), ROUND(SUM(line_total), 2) FROM fact_sales;
```

## What this maps to in my day job

- Quarantine-with-reason ≈ SSIS error outputs redirected to an error table
- Idempotent loads ≈ the "rerun the package safely" requirement every ETL
  developer has been burned by at least once
- Config-driven paths ≈ SSIS package configurations / ADF parameters —
  environments change, code shouldn't have to

## Design notes

I deliberately kept dependencies to pandas + PyYAML and the stdlib. No
framework, no magic — if you can't explain your pipeline's behavior from
reading it, you don't actually control it.
