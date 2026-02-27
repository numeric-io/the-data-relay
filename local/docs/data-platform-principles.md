---
type: doc
description: Guiding principles for the Numeric data platform - storage philosophy and metadata boundaries
tags:
  - inbox
project: numeric
created_at: 2026-02-11
---

# Data Platform Principles

Guiding principles for the Product Data Foundations Team. These describe how we think about our lakehouse architecture: the trade-offs we've accepted, the defaults we reach for, and the distinctions that keep the system legible.

## Storage

**Lakehouse storage is cheap — optimize for the read path.** There is coordination overhead in denormalization, but the benefits of arranging data into formats optimized for a specific use case generally outweigh those costs. When in doubt, materialize another view rather than forcing consumers to reconstruct it at query time.

**Storage and compute scale independently.** We closely monitor query performance and tune our stack to meet emergent needs. A workflow that needs stronger consistency and can tolerate slow reads may hit a cluster with a single compute replica, while high-throughput read workloads can hit clusters with many replicas. Decoupling lets us right-size each axis without over-provisioning the other.

## Metadata

**Operational metadata lives in the control store.** Configuration and state that govern system behavior — data ingestion watermarks, canonical client watermarks, attribute tagging rules — belong in the control store. This is the metadata the system reads to decide *what to do*.

**Dataset metadata lives in the data catalog.** *(Coming soon.)* Metadata *about* datasets — enumeration of what exists, data lineage, schemas — belongs in the data catalog. This is the metadata humans and tools read to understand *what we have*.
