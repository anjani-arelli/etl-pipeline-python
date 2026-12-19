# Reviewing the quarantine file without guessing

The quarantine file is where this pipeline keeps rows it refused to load,
each with a `_dq_reason` explaining why. Writing bad rows aside is only half
the job. The other half is deciding, calmly and in the right order, whether
the problem is a few dirty records or a source that has changed underneath
the pipeline.

This is the order I work through it. The project data is synthetic, but the
habits are the ones I use with SSIS error outputs and ADF rejected-row
handling.

## 1. Count by reason before reading individual rows

One strange row is a data problem. Five hundred rows with the same reason
usually mean something upstream changed: a renamed field arriving blank, a
new status value, a date format that quietly switched, or a discount now
sent as a percentage instead of a fraction.

Grouping by `_dq_reason` first stops me from fixing the most interesting
row instead of the most important pattern. It also gives me the sentence I
need if I have to go back to the source team: not "some rows failed," but
"this check rejected this many rows, starting with this extract."

## 2. Compare the quarantine rate with the last good run

A small, stable percentage of rejected rows can be normal for a messy
operational source. A sudden jump is not something to load around. If the
rate moves sharply, I treat the run as suspect even if the good rows look
fine, because the rows that passed may have been transformed by the same
upstream change in a way the checks did not catch.

That is also why a production version of this pipeline needs a threshold
that can fail the run. Quarantine is a safety net, not permission to load
whatever survived.

## 3. Separate "fix the data" from "fix the rule"

Every rejected row lands in one of three buckets:

- **The source is wrong.** A negative quantity or a missing customer ID
  goes back to the source owner. I do not invent a replacement value in
  the ETL just to make the row load.
- **The rule is wrong.** If the business legitimately starts allowing a
  value the check rejects, the check changes deliberately, with the reason
  recorded — not by quietly widening a range until the failures stop.
- **The mapping is wrong.** The value is valid but arriving in a shape the
  pipeline does not expect. That fix belongs in extract or transform, and
  it needs a test row that proves the new shape loads correctly.

Keeping those three apart matters. Treating every failure as a source
error creates friction; treating every failure as a rule to relax creates
a warehouse nobody can trust.

## 4. Re-run safely after the fix

The load in this project is keyed on `order_line_id` with
`INSERT OR REPLACE`, so re-running after a correction does not duplicate
the rows that already loaded. That idempotence is what makes quarantine
review practical: fix the cause, re-run the same extract, and confirm the
quarantine count falls for the reason you expected — not merely that it
falls.

Before I call it done, I check three numbers: rows read, rows loaded, and
rows quarantined. They should reconcile. If they do not, something was
dropped between steps, and finding that gap is more important than the
original bad rows.
