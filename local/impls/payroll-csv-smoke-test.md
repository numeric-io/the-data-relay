---
type: impl
description: Implementation plan for adding payroll CSV smoke test support — new phases, source profile, S3 provisioning, and custom account assertions.
tags:
  - inbox
  - numeric
  - data-platform
spec:
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
created_at: 2026-02-25
---

## Payroll CSV Smoke Test — Implementation Plan

### Goal

Add smoke test support for the payroll CSV ingestion pipeline, exercising the full path: CSV → MinIO S3 → ClickHouse S3 import → SQLMesh → canonical queue → PayrollLinesHandler → core_lines. This is the first non-"canonical sink" flow in the smoke test framework, requiring two new phase types (`run_ntl`, `upload_csv`), a payroll source profile, S3/MinIO provisioning, and a `custom:` prefix convention for asserting dynamically-created accounts.

### Context

The smoke test framework (`workspaces/backend/src/smoke-test/`) is a phase-based scenario orchestrator. Today it supports four phases (`ingest`, `transform`, `process_queue`, `assert`) and four source profiles (Ramp, Brex, Stripe, InternalBank) — all using the "canonical sink" pattern where seed JSON is injected via Inngest extract workflows.

Payroll ingestion follows a different path. A CSV is uploaded to S3, an Inngest `s3ImportWorkflow` imports it into ClickHouse, SQLMesh transforms it through `int__payroll__lines` → `canonical__payroll_lines`, and the canonical queue pipeline processes it through `PayrollLinesHandler`, which classifies lines as `expense_to_clearing` or `clearing_to_liability`, evaluates payroll mappings, and posts to accounting.

The target scenario mirrors the existing NTL test `scenarios/payroll/rippling-betterment.ntl`: two employees, realistic salary/tax/benefit/deduction lines, with credits routing to Betterment (401K) and Rippling (all other liabilities) via payroll mappings.

### Deliverables

#### 1. S3/MinIO provisioning

**File:** `src/smoke-test/provision.ts`

`initializeGlobalEnv()` sets S3 env vars before `GlobalEnv.initializeOffline()`:

```typescript
process.env.LAKEHOUSE_S3_URL = 'http://localhost:9999'
process.env.LAKEHOUSE_S3_BUCKET = 'test-bucket'
process.env.LAKEHOUSE_S3_REGION = 'us-east-1'
process.env.LAKEHOUSE_WRITER_S3_ACCESS_KEY = 'admin'
process.env.LAKEHOUSE_WRITER_S3_SECRET_KEY = 'password'
```

`buildSecrets()` adds inbox S3 tenant secrets: `LAKEHOUSE_INBOX_S3_BUCKET`, `LAKEHOUSE_INBOX_S3_READER_ACCESS_KEY/SECRET_KEY`, `LAKEHOUSE_INBOX_S3_WRITER_ACCESS_KEY/SECRET_KEY` — all pointing to MinIO `admin/password` + `test-bucket`.

**Design decisions:**
- Host writes to MinIO at `localhost:9999`. ClickHouse reads via `http://minio:9000/{bucket}` (hardcoded in `buildS3BaseUrl()` when `isLocal=true`). No code change needed for the read path.

#### 2. Inngest S3 import registration

**File:** `src/smoke-test/serve.ts`

Register `s3ImportWorkflow` alongside existing extract workflows:

```typescript
import { s3ImportWorkflow } from '~/data-lake/data-ingestion/workflows/import'
const functions = [...lakehouseObjectExtractWorkflows, s3ImportWorkflow]
```

**Design decisions:**
- `s3ImportWorkflow` sends a follow-up `sqlmesh/run_tenant` event. No handler registered — silently ignored. Smoke test runs SQLMesh via subprocess.

#### 3. Export `PAYROLL_HANDLERS`

**File:** `src/accounting/payroll/payroll-canonical-dequeue.ts`

Change `const PAYROLL_HANDLERS` → `export const PAYROLL_HANDLERS` (line 13).

#### 4. Payroll source profile

**File:** `src/smoke-test/source-profiles.ts`

New test subclasses:

```typescript
class TestPayrollEnqueue extends CanonicalQueueEnqueue<PayrollObjectTypes> {
  constructor(log: Observability, tenantID: string) {
    super(log, tenantID, 'payroll', LakehouseClientID.PAYROLL_MODULE, { payroll_lines: true })
  }
  async runOnce(log: Observability) { return this.run(log) }
}

class TestPayrollDequeue extends CanonicalQueueDequeue<
  PayrollObjectTypes,
  ModuleConfigRecordFor<ConfigAccountingModuleKey.Payroll_v1>
> {
  constructor(log, tenantID, accounting, lakehouse) {
    super(log, tenantID, accounting, lakehouse, PAYROLL_HANDLERS)
  }
  async runOnce(log: Observability) { return this.run(log) }
}
```

Profile: `syncInKey: PayrollCSV_v1`, `moduleConfigKey: Payroll_v1`, `moduleConfigData: { auto_process_runs: true }`, `startSyncIn: null`, `extractSubledgerAccountIDs: null`.

#### 5. Phase schemas + SetupContext + account_ref widening

**File:** `src/smoke-test/types.ts`

New phase step schemas:

```typescript
const runNtlStepSchema = ak({ phase: "'run_ntl'", script: 'string' })
const uploadCsvStepSchema = ak({ phase: "'upload_csv'", csv: 'string', run_date: 'string', currency: 'string' })
```

`SetupContext` gains `customAccounts: Record<string, string>` — name → account ID, populated by `run_ntl` phases.

`accountBalanceSchema.account_ref` widened from `ak.enumerated(...)` to `'string'` to accept both `AccountRef` enum values and `custom:<name>` strings.

#### 6. `run_ntl` phase

**File:** `src/smoke-test/phases/run-ntl.ts` (new)

```typescript
export async function runNtlPhase(
  log: Observability, tenantID: string, scriptPath: string, context: SetupContext
): Promise<void>
```

- Reads NTL file, builds stores: `{ accounting, billing, config, dataLake }`.
- Calls `runNtlString(content, { db, log })` (`src/sim/script-runner.ts`).
- Extracts variables with `.id` field into `context.customAccounts`.

**Design decisions:**
- `dataLake` store is required — `new payroll mappings` command needs `DataLakeControlStore`. The `Stores` type (`src/sim/simulator.ts:23`) already supports `dataLake?` as optional.

#### 7. `upload_csv` phase

**File:** `src/smoke-test/phases/upload-csv.ts` (new)

```typescript
export async function runUploadCsv(
  log: Observability, tenantID: string, csvPath: string,
  runDate: string, currency: string, onProgress?: (msg: string) => void
): Promise<void>
```

- Calls `PayrollCSV.uploadCSV(dataLake, { ... })` (`src/accounting/payroll/csv.ts`) — writes to S3, fires Inngest event.
- Polls ClickHouse: `SELECT count() FROM {tenantID}_source.s3_import__payroll` until count > 0.
- Timeout: 5 minutes (150 attempts × 2s).

**Design decisions:**
- Reuses production `PayrollCSV.uploadCSV` to test the real code path.
- Polls ClickHouse instead of Inngest API because `uploadCSV` doesn't return event IDs.

#### 8. Phase dispatch wiring

**File:** `src/smoke-test/main.ts`

New `case 'run_ntl'` and `case 'upload_csv'` in the phase switch, following the existing error-handling pattern (`status()` + `PhaseError`).

#### 9. Custom account assertion resolution

**File:** `src/smoke-test/phases/assert.ts`

`resolveAccountRef` gains a `custom:` prefix check before existing logic:

```typescript
if (ref.startsWith('custom:')) {
  const name = ref.slice('custom:'.length)
  const id = context.customAccounts[name]
  if (!id) throw new Error(`Custom account "${name}" not found in customAccounts`)
  return id
}
```

Function signature changes from `(ref: AccountRef, ...)` to `(ref: string, ...)`.

#### 10. Setup context initialization

**File:** `src/smoke-test/phases/setup.ts`

Add `customAccounts: {}` to the `SetupContext` return.

#### 11. Scenario files

**Directory:** `src/smoke-test/scenarios/payroll/csv-rippling-betterment/`

- `scenario.json` — sources: `["payroll"]`, phases: `run_ntl` → `upload_csv` → `transform` → `process_queue` → `assert`
- `setup.ntl` — Creates Betterment + Rippling liability accounts, creates payroll mappings (2330→Betterment, 2*→Rippling, 5*→Rippling)
- `seed/payroll.csv` — 36-line CSV with columns: Entry Number, Account, Debit, Credit, Memo, Department, Employee, Location. Amounts match `rippling-betterment.ntl`.
- `expected/expected.json` — Asserts: `payroll_transfer` = 0, `payroll_expense` = -2045057, `custom:betterment` = 193333, `custom:rippling` = 1851724

### Files Changed

| File | Change |
|------|--------|
| `src/smoke-test/provision.ts` | Modified. Add S3 env vars to `initializeGlobalEnv()`, add inbox S3 tenant secrets to `buildSecrets()`. |
| `src/smoke-test/serve.ts` | Modified. Register `s3ImportWorkflow` in Inngest function list. |
| `src/accounting/payroll/payroll-canonical-dequeue.ts` | Modified. Export `PAYROLL_HANDLERS`. |
| `src/smoke-test/source-profiles.ts` | Modified. Add `TestPayrollEnqueue`, `TestPayrollDequeue`, payroll source profile. |
| `src/smoke-test/types.ts` | Modified. Add `run_ntl`/`upload_csv` phase schemas, extend `SetupContext`, widen `account_ref` to string. |
| `src/smoke-test/phases/run-ntl.ts` | **New.** Execute NTL script, capture variables into `customAccounts`. |
| `src/smoke-test/phases/upload-csv.ts` | **New.** Upload CSV via `PayrollCSV.uploadCSV`, poll ClickHouse for import completion. |
| `src/smoke-test/main.ts` | Modified. Wire `run_ntl` and `upload_csv` into phase dispatch switch. |
| `src/smoke-test/phases/assert.ts` | Modified. Handle `custom:` prefix in `resolveAccountRef`. |
| `src/smoke-test/phases/setup.ts` | Modified. Initialize `customAccounts: {}` in return. |
| `src/smoke-test/scenarios/payroll/csv-rippling-betterment/scenario.json` | **New.** Scenario manifest. |
| `src/smoke-test/scenarios/payroll/csv-rippling-betterment/setup.ntl` | **New.** Account + mapping setup. |
| `src/smoke-test/scenarios/payroll/csv-rippling-betterment/seed/payroll.csv` | **New.** 36-line payroll CSV. |
| `src/smoke-test/scenarios/payroll/csv-rippling-betterment/expected/expected.json` | **New.** Assertion expectations. |

### Architecture Notes

```mermaid
flowchart LR
  subgraph "Smoke Test Phases"
    A["run_ntl<br>(setup.ntl)"] --> B["upload_csv<br>(payroll.csv)"]
    B --> C[transform<br>SQLMesh]
    C --> D[process_queue<br>enqueue + dequeue]
    D --> E[assert<br>expected.json]
  end

  subgraph "Infrastructure"
    B -- "PayrollCSV.uploadCSV" --> S3[MinIO S3]
    S3 -- "s3ImportWorkflow" --> CH[ClickHouse<br>s3_import__payroll]
    C -- "sqlmesh plan + run" --> CH2[ClickHouse<br>canonical__payroll_lines]
    D -- "enqueue: CH → PG" --> PG[PG canonical queue]
    PG -- "dequeue: PayrollLinesHandler" --> CL[core_lines]
  end
```
