---
type: presentation
description: Internal presentation on the EID to NID migration in the FDP.
tags:
  - inbox
  - data-platform
audience: internal
project:
created_at: 2026-02-27
presented_at:
---

# Operation What Was He Thinking
## Correcting Bihl's Mistakes

---

## AKA the eid is dead; long live the nid

---

## What Was an EID?

A source-prefixed string: `ramp:txn_123`, `hubspot:deal_abc`

Core problem it solved: uniquely identifying a data object from a particular data source. We ingest from many integrations — Ramp, Brex, HubSpot, Stripe — and need a single identifier that says "this object, from this source."

---

## EID's Assumptions

**External IDs are truly unique within a data source.**

This may not always hold. Consider HubSpot: a contact and a company can both have ID `123`. The EID `hubspot:123` is ambiguous — is it the contact or the company?

EID had no concept of object type. It assumed one ID namespace per source.

---

## Why It Had to Go: Uniqueness

IDs aren't unique across a source's object types.

A HubSpot contact and a HubSpot company can share the same external ID. EID couldn't distinguish them.

---

## Why It Had to Go: First-Party Objects

Internal objects that don't come from external integrations had no natural EID.

---

## Why It Had to Go: Lineage

Tracing what table an ID links to meant parsing the string prefix — incomplete and brittle.

---

## Why It Had to Go: Consistency

EIDs were constructed and used differently across the codebase — no single convention had held.

---

## Why It Had to Go: Developer Experience

EID existed alongside plain `id` on the same objects. Which do you join on?

Nick found out the hard way building built reports — joined on EID when he should've used plain ID. Bug opportunities everywhere.

---

## The Decision

Replace EID with a **Numeric ID** — a **NID** — a first-party UUID assigned to every object, internal or external.

```
<REDACTED_NAMESPACE_UUID>
```

And do it **now**, while we can still nuke prod and start fresh — not a week from now when the migration gets exponentially harder.

---

## How: Deterministic UUID5

```
NID = UUID5(namespace, "{source}|{object_type}|{external_id}")
```

| Input | Example | Why |
|-------|---------|-----|
| **source** | `ramp` | Ramp's `txn_123` ≠ Brex's `txn_123` |
| **object_type** | `transactions` | HubSpot `products:123` ≠ `line_items:123` |
| **external_id** | `txn_123` | The source's own identifier |

Same input → same UUID. Deterministic, idempotent, no coordination needed.

---

## TypeScript

NID generation at ingestion time:

```typescript
NidUUID5.make(source, objectType, externalId)
// → "f47ac10b-58cc-4372-a567-0e02b2c3d479"
```

---

## SQLMesh

The `@nid` macro wraps the ClickHouse UDF for use in SQLMesh models:

```sql
@nid('hubspot', 'products', product_id) AS product_nid
@nullable_nid('hubspot', 'deals', deal_id) AS deal_nid
```

Both compute UUID5 identically to the TypeScript layer. Cross-references are deterministic.

---

## ClickHouse

The UDF that powers `@nid` — a pure-SQL UUID5 implementation:

```sql
CREATE OR REPLACE FUNCTION _uuid5_from_sha1 AS (h) ->
  toUUID(UUIDNumToString(toFixedString(concat(
    substring(h, 1, 6),
    char(bitOr(bitAnd(
      reinterpretAsUInt8(substring(h, 7, 1)), 0x0F), 0x50)),
    substring(h, 8, 1),
    char(bitOr(bitAnd(
      reinterpretAsUInt8(substring(h, 9, 1)), 0x3F), 0x80)),
    substring(h, 10, 7)
  ), 16)));

CREATE OR REPLACE FUNCTION nid
  AS (source, object_type, external_id) ->
  _uuid5_from_sha1(SHA1(concat(
    UUIDStringToNum('<REDACTED_NAMESPACE_UUID>'),
    source, ':', object_type, ':', external_id)));
```

Applies RFC 9562 version/variant bits to a SHA1 hash of the namespace + input tuple.

---

## The Registry

Every NID is recorded at ingestion in `nids__registry`:

| source | object_type | external_id | nid | __ingested_at |
|--------|-------------|-------------|-----|---------------|
| ramp | transactions | txn_123 | `019c9c43...` | 2026-02-27 |

Single source of truth for identity. Reverse lookups. Audit trail.

---

## Flow Through the Lakehouse

```mermaid
graph LR
    A[Source] --> B[Ingest]
    B --> C[Registry]
    B --> D[Source]
    D --> E[Int]
    E --> F[Canonical]
    F --> G[Consumers]
```

NID is born at ingestion and flows unchanged through every layer.

---

## Ingestion → Source Tables

The `DataLakeObjectSyncer` generates the NID and writes two things in a single batch:

1. **Registry entry** — `(source, object_type, external_id, nid)`
2. **Source table row** — `(nid, external_id, data...)`

The original `external_id` is preserved — nothing is lost.

---

## SQLMesh: Int → Canonical

**Int models** — normalize source data, carry the NID through:
- Self-NID: read directly from source table
- Cross-references: computed via `@nid` macro

**Canonical models** — unified schemas, ordered by NID:
- Consistent physical layout
- Every canonical table speaks the same identity language

**Because UUID5 is deterministic, we can assign NIDs to referenced objects _even if we haven't ingested them yet._** A HubSpot quote references a product by `product_id` — but quotes and products are ingested separately. Doesn't matter. We compute `@nid('hubspot', 'products', product_id)` in the quote's int model, and it produces the exact same UUID that the product will get when it's ingested. No ordering dependency between pipelines.

---

## Downstream: The Harbor

The Lakehouse Client reads canonical tables and tracks progress per NID:

- **Watermark ordering:** `(__transformed_at, __ingested_at, nid)`
- **Snapshots:** keyed by `(nid, version)`
- **Commits:** `(nid, version, client_id)`

NID is the primary key of the entire consumption layer.

---

## Ledgers Side

All internally-created objects that participate in the accounting graph get a single `nid` identifying column — `UUID` type in Postgres.

These NIDs are **UUIDv7**, not UUIDv5:
- Better first-class handling in Postgres (sortable, time-ordered)
- No need for deterministic generation — we create these objects directly, no external-to-internal mapping required

The need for an external ID → NID mapping is now isolated entirely as a **team FDP concern**.

---

## In Flight

---

![[assets/nids-101/03-nick-houston-we-have-problems.png]]

---

![[assets/nids-101/04-nick-gods.png]]

---

![[assets/nids-101/05-bihl-bruh-fix-commits.png]]

---

![[assets/nids-101/07-cory-stale-locks.png]]

---

![[assets/nids-101/06-nick-thought-we-were-fucked.png]]


---


![[assets/nids-101/01-bihl-uuidv5-crazy-win.png]]

---

## Aftermath

---

![[assets/nids-101/08-bihl-michael-damn-hero.png]]

---

![[assets/nids-101/09-michael-breakfast-then-sleep.png]]

---

![[assets/nids-101/10-bihl-so-tired.png]]
