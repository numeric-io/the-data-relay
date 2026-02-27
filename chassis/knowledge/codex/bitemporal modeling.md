---
type: codex
description: Tracking data across two time dimensions — when a fact was true and when the system knew it — for auditability, restatements, and regulatory compliance.
tags:
  - codex
  - inbox
  - data-engineering
sources:
  - "[Martin Fowler — Bitemporal History](https://martinfowler.com/articles/bitemporal-history.html)"
  - "[Richard Snodgrass — Developing Time-Oriented Database Applications in SQL](https://www2.cs.arizona.edu/~rts/tdbbook.pdf)"
  - "[XTDB — Bitemporality](https://v1-docs.xtdb.com/concepts/bitemporality/)"
  - "[TDAN — The Case Against Slowly Changing Dimensions](https://tdan.com/the-case-against-slowly-changing-dimensions-part-one/18505)"
  - "[Abhinav Omprakash — Understanding Bitemporal Data](https://www.abhinavomprakash.com/posts/understanding-bitemporal-data/)"
  - "[Kulakowski — Bi-Temporal Tables: A Quick Guide for the Financial Industry](https://mkulakowski2-73849.medium.com/bi-temporal-tables-a-quick-guide-for-the-financial-industry-9c443ba343ad)"
related:
created_at: 2026-02-08
---

# Bitemporal Modeling

Bitemporal modeling tracks data along two independent temporal axes. Every fact is recorded with both *when it was true* and *when the system learned it*. This makes it possible to answer questions that regular temporal tables cannot — most critically, "what did we believe on date X about date Y?"

## The Two Time Dimensions

**Valid time** (a.k.a. effective time, business time, application time) is when a fact is true *in the real world*. This axis is domain-controlled — it can be set to the past (retroactive corrections), the present, or the future (scheduled changes). Example: "This employee's salary was $6,500 effective February 15th."

**Transaction time** (a.k.a. system time, assertion time, record time) is when a fact was recorded *in the database*. This axis is system-controlled and immutable — it only moves forward. It answers "when did we know this?" Example: "We recorded this salary change on March 15th."

The combination enables point-in-time queries across both dimensions:

```sql
-- What did we believe about account acc_123's balance on March 31,
-- as known on April 15?
SELECT *
FROM account_balance
WHERE account_id  = 'acc_123'
  AND valid_from <= '2025-03-31' AND valid_to  > '2025-03-31'
  AND tx_from    <= '2025-04-15' AND tx_to     > '2025-04-15';
```

## How It Differs from SCD Type 2

[SCD Type 2](https://en.wikipedia.org/wiki/Slowly_changing_dimension#Type_2:_add_new_row) tracks one time axis: valid time. When an attribute changes, a new row is inserted with `effective_from`/`effective_to` dates, and the old row is closed. This captures what was true and when, but has critical blind spots:

| Capability | SCD Type 2 | Bitemporal |
|---|---|---|
| "What was true on date X?" | Yes | Yes |
| "What did we believe on date X?" | No | Yes |
| "What did we believe about date X, as of date Y?" | No | Yes |
| Correction without data loss | No (overwrites) | Yes (new assertion period) |
| Immutable audit trail | No | Yes |

The fundamental gap: if an SCD Type 2 record is corrected, the correction overwrites the previous version. You lose the ability to answer "what did we think was true before the correction?" Bitemporal modeling preserves every version of every fact.

## Implementation Patterns

### Four-Column Pattern

The standard approach adds four timestamp columns to each table:

```sql
CREATE TABLE account_balance (
    account_id  TEXT,
    balance     DECIMAL(18,2),
    currency    TEXT,
    valid_from  TIMESTAMP NOT NULL,
    valid_to    TIMESTAMP NOT NULL DEFAULT 'infinity',
    tx_from     TIMESTAMP NOT NULL DEFAULT now(),
    tx_to       TIMESTAMP NOT NULL DEFAULT 'infinity'
);
```

Mutation semantics:
- **Insert**: One row with both intervals open-ended (`valid_to = infinity, tx_to = infinity`).
- **Update (correction)**: Close `tx_to` on the old row, insert new row with corrected valid range and fresh `tx_from`.
- **Delete (logical)**: Close `valid_to` on the current assertion, preserving the historical record.

A current, uncorrected fact has `valid_to = infinity` and `tx_to = infinity`.

### PostgreSQL Range Types

PostgreSQL's `tstzrange` type collapses four columns into two, with database-level consistency enforcement:

```sql
CREATE TABLE account_balance (
    account_id    TEXT,
    balance       DECIMAL(18,2),
    valid_period  tstzrange NOT NULL,
    system_period tstzrange NOT NULL,
    EXCLUDE USING GIST (
        account_id WITH =,
        valid_period WITH &&,
        system_period WITH &&
    )
);
```

The exclusion constraint prevents overlapping bitemporal ranges for the same entity — consistency enforced by the database, not application code.

### Event Sourcing Approach

Rather than mutable rows with closed intervals, store immutable events carrying both timestamps:

```
Event { entity_id, payload, valid_at, recorded_at }
```

State is reconstructed by replaying events up to the desired point in both dimensions. This pairs naturally with systems already using event sourcing or CDC pipelines.

### SQL:2011 Standard

The [SQL:2011 standard](https://en.wikipedia.org/wiki/SQL:2011) formally defines application-time period tables (valid time), system-versioned tables (transaction time), and the combination (bitemporal). Native support varies widely — DB2 has the most complete implementation; SQL Server 2016+ supports system-versioned temporal tables; PostgreSQL does not natively support SQL:2011 temporal but has [community extensions](https://github.com/arkhipov/temporal_tables).

## Why It Matters for Financial Reporting

Financial reporting has properties that make bitemporality particularly valuable:

**Audit trails.** Regulators and auditors require proof of how, when, and why data changed. A bitemporal system preserves every version of every fact, making it possible to reconstruct the exact data state that produced any historical report. This is a compliance requirement under SOX, Basel III, MiFID II, and IFRS.

**Restatements.** When a company restates earnings, the bitemporal model captures both the original (incorrect) figures and the corrected figures, along with exactly when each was known. Without bitemporality, restatements destroy the historical record.

**As-of queries.** "Show me the balance sheet as it was reported on March 31st" versus "Show me the balance sheet as it should have been on March 31st, given everything we know now" are two different queries requiring two different time axes. The first filters on transaction time; the second on valid time.

**Late-arriving data.** Financial transactions frequently arrive out of order — invoices dated to the previous month, trade confirmations arriving after end-of-day calculations, corrections from external providers. Bitemporal models handle this naturally: insert with the correct valid time and the current transaction time.

**Retroactive adjustments.** Salary adjustments backdated to a prior period, insurance premium corrections, tax recalculations — all require modifying valid time while preserving the transaction time record of when the adjustment was made.

**Decision traceability.** Organizations can verify whether a decision was correct given the information available at that moment, distinct from whether it was correct given what is known now.

## Tradeoffs

**Storage growth.** Every correction creates additional rows rather than modifying in place. Data volume grows significantly for frequently-corrected entities.

**Query complexity.** Every query must filter on both time dimensions. Temporal joins between bitemporal tables — joining on overlapping valid-time and transaction-time intervals simultaneously — are particularly complex.

**Cognitive load.** Developers must reason about two independent time dimensions for every operation. Bugs in temporal logic are subtle and hard to detect.

**Limited native support.** No major database fully implements the SQL:2011 bitemporal standard. Most implementations rely on application-level logic.

**Mitigation strategies:**
- Partition by transaction time to keep hot data small.
- Archive old assertion periods no longer queried.
- Use database-level constraints (exclusion constraints in PostgreSQL) to enforce consistency.
- Build materialized views that flatten to "current truth" for common queries.
- Consider event sourcing as an alternative that avoids mutable-row complexity.

## The Off-by-One Problem

The usual suspects apply with extra force in bitemporal systems. Intervals can be closed-closed `[start, end]`, closed-open `[start, end)`, or mixed. Pick one convention and enforce it everywhere. Closed-open (`[valid_from, valid_to)`) is the most common and avoids the "midnight boundary" problem where a fact ends at 23:59:59.999 and another starts at 00:00:00.000. Assert the convention at every read and write boundary.
