---
type: quest
description: Build a system that assigns unique numeric IDs (nids) to source objects during lakehouse ingestion, maintaining a mapping of external identifiers (eids) to assigned nids.
status: done
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
tags:
  - quest
  - inbox
created_at: 2026-02-26
---

Build a system that assigns unique numeric IDs (nids) to source objects during lakehouse ingestion, maintaining an eid→nid mapping store. This is a key step in migrating the FDP codebase from eid-based references to nid-based references. Done when: nids are assigned at ingestion time, the mapping store is queryable, and nids propagate through canonical tables.

**Impl plan:** [[assign-nids-to-ingested-lakehouse-objects]]

IMPLEMENTATION PLAN:

1. when ingesting new source data, we will use UUID5 to generate NIDs on objects. this gives us a stable, deterministic NID assignment given the same object encountered multiple times. The invocation is:
	1. uuid4(NUMERIC_UUID, {
		1. source: DataLakeSource enum (ramp, brex)...
		2. object_type: string (derived from data source object fetcher enum)
		3. external_id: string (external id from the data object)
	2. })
2. we then insert this into a clickhouse table in the tenant_source database: the tenant_source.nids__registry table. it has schema
	1. source | object_type | external_id | nid
	2. replacing merge tree resolved on nid so that we can handle duplicates
3. if the nid insert succeeds, we then insert into the source data with the assigned nid (replacing eid)
4. finally, all downstream usages of eid in SQLMesh must be updated to use nid instead. in SQLMesh this is a pure find and replace of `eid` with `nid`
	1. we should ignore the reporting models for now, which are all disabled anyway
5. We also need to update attribute tagging, data lineage, and vcoa queries to use nids
6. the ultimate end goal is to finish with the system producing canonical objects with `nids` rather than `eids`, complete with a registry table mapping external identifiers to the assigned nids
