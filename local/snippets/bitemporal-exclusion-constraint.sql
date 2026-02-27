-- Bitemporal Exclusion Constraint
--
-- PostgreSQL exclusion constraint that enforces bitemporal invariants at the
-- database level — no overlapping valid-time and transaction-time ranges for
-- the same entity.
--
-- source: original
-- created: 2026-02-08
-- tags: data-engineering
--
-- PostgreSQL's exclusion constraints can enforce bitemporal invariants entirely
-- at the database level. Instead of writing application code to check for
-- overlapping time ranges before every insert, the database rejects violations
-- automatically. This is [[the boundary rule]] applied to schema design — push
-- the invariant as close to the data as possible.
--
-- The key insight: for a given entity, no two rows should ever claim to be true
-- over the same valid-time period *and* the same transaction-time period
-- simultaneously. If they do, you have contradictory facts.
--
-- References:
-- - https://www.postgresql.org/docs/current/sql-createtable.html#SQL-CREATETABLE-EXCLUDE
-- - [[bitemporal modeling]]

-- Requires the btree_gist extension for combining equality (=) with range (&&) operators.
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE account_balance (
    account_id    text          NOT NULL,
    balance       decimal(18,2) NOT NULL,
    currency      text          NOT NULL,
    valid_period  tstzrange     NOT NULL,
    system_period tstzrange     NOT NULL DEFAULT tstzrange(now(), 'infinity', '[)'),

    -- The invariant: for any given account, no two rows may have
    -- overlapping valid_period AND overlapping system_period.
    -- This prevents contradictory bitemporal facts at the storage level.
    EXCLUDE USING GIST (
        account_id   WITH =,
        valid_period  WITH &&,
        system_period WITH &&
    )
);

-- Notes:
-- - Without the constraint, bitemporal correctness depends entirely on
--   application code getting every insert right. With it, a buggy writer
--   that accidentally creates overlapping assertions gets a hard database
--   error instead of silently corrupting the timeline. The constraint is a
--   paired assertion — it checks the same invariant your application code
--   should be checking, from a completely independent code path.
-- - tstzrange uses closed-open intervals [start, end) by default, which
--   avoids the midnight boundary problem. Stick with this convention.
-- - The btree_gist extension is required because exclusion constraints need
--   a GiST index, and combining = (equality on account_id) with && (overlap
--   on ranges) requires GiST-compatible operators for both.
-- - Performance: the GiST index adds write overhead. For high-throughput CDC
--   ingestion, benchmark the impact. For reporting tables with moderate write
--   rates, it's well worth the safety.
