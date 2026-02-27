---
type: quest
description: Add smoke test support for two-phase accounting flows, starting with a payroll scenario (create accounts, upload CSV, assert clearing and distribution).
status: in-progress/partial
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
  - inbox
created_at: 2026-02-24
---

Add smoke test support for accounting modules that go beyond the simple ingest→transform→queue→assert pattern. Done when we can write a smoke test scenario that exercises a two-phase flow end-to-end and asserts the resulting accounting entries. Also include documentation for adding new sources into the smoke test framework.

## Progress

**Payroll (complete):** 8 scenarios covering single/multi-employee, multi-vendor with exact/prefix mapping priority, multi-currency, two-run accumulation, unmapped accounts, zero amounts, and minimal cases. New framework capabilities: `upload_csv` phase, `run_ntl` phase, per-tenant MinIO S3 buckets, `run_as_tenant` for SQLMesh blueprints, `custom:<name>` account refs.

**Next:** Invoicing and revenue recognition scenarios. These require more involved processing in the canonical queue layer — the invoice state machine has 8 transitions before `handleAccounting()` produces core_lines. External service stubs (SpacesClient for S3/PDF, Email) will need mocking. Prior art exists in `QuoteContractCommand` which calls the full flow synchronously.

## Target Scenario: Payroll

The concrete goal is a payroll smoke test that exercises the two-phase pattern (create then post):

1. Create 2 payroll accounts (e.g. Betterment, Rippling)
2. Create 3 payroll account mappings
3. Upload a valid CSV
4. Assert: Payroll Clearing balance goes to 0
5. Assert: the total is distributed between the Betterment and Rippling accounts

## Notes from Design Doc

The [[fdp-smoke-test-framework|smoke test design doc]] identifies four patterns that produce `core_lines`:

| Pattern | Description | Examples |
|---------|-------------|----------|
| **Canonical Sink** | Queue sink handler calls `Poster.post()` directly | Spend, bank, payment processor — already covered |
| **Two-Phase** | Record created first, then explicit post command | Payroll (create then post), fixed assets, deferred expense |
| **State Machine** | Multi-step status transitions before core_lines | Invoice processing (8 transitions from Created → handleAccounting) — only Inngest-gated flow |
| **Scheduled Recognition** | Timer-driven job posts entries due as of a date | Daily rev-rec, fixed asset depreciation, deferred expense amortization |

### Revenue/Billing Flow (Quote → core_lines)

The full state machine is callable synchronously (no Inngest dependency):

```
Quote created → Quote.onQuoteApproved() → RevenueContract.create()
  → Per invoice: 8 InvoiceProcessing transitions
    → handleAccounting() → RevenuePoster.postConsideration() → core_lines
```

External service stubs needed:
- **SpacesClient** (S3/PDF at `handleDocument`) — needs mock returning fake URL
- **Email** (at `handleSendToCustomer`) — needs stub or skip
- **Anrok** (sales tax) — auto-skipped for non-prod tenants
- **Stripe** (auto-charge) — auto-skipped when not configured

**Prior art:** `QuoteContractCommand` (`src/actions/commands/impl/rev-rec/quotes/quote-contract.ts`) already calls `Quote.create()` + `Quote.onQuoteApproved()` synchronously — proves the pattern works without Inngest.

### Implementation Approach

The design doc recommends adding new phase types (`walk_invoices`, `post_payroll`, `recognize_revenue`) as handlers in the runner's dispatch loop. No architectural changes needed — the phase model already supports this.

For revenue, the new phases would be:
1. A **`create_quote`** or **`run_ntl`** phase that calls NTL or domain functions to create the quote and approve it (producing contracts + invoices)
2. A **`walk_invoices`** phase that runs each invoice through the 8-step state machine
3. Standard **`assert`** phase to verify core_lines

### Deliverables

- [ ] New phase type(s) for non-canonical-sink flows (NTL action execution, CSV upload)
- [ ] Payroll smoke test scenario: create accounts → mappings → CSV upload → assert clearing + distribution
- [ ] New `payroll` module under `scenarios/`
- [ ] Documentation: guide for adding new data sources to the smoke test framework

## Implementation Plan

Full CSV upload pipeline: CSV → MinIO S3 → ClickHouse → SQLMesh → canonical queue → accounting → core_lines.

### Key files to modify

| File | Change |
|------|--------|
| `src/smoke-test/types.ts` | New phase schemas (`run_ntl`, `upload_csv`), expand `SetupContext`, add `named_account_balances` to expected JSON |
| `src/smoke-test/source-profiles.ts` | Add Payroll source profile + test Source/Sink subclasses |
| `src/smoke-test/provision.ts` | Add MinIO S3 secrets to tenant secrets, set S3 env vars |
| `src/smoke-test/serve.ts` | Register `s3ImportWorkflow` with the Inngest server |
| `src/smoke-test/main.ts` | Wire `run_ntl` and `upload_csv` phases into the runner loop |
| `src/smoke-test/phases/run-ntl.ts` | **New file** — execute NTL script, capture account variables |
| `src/smoke-test/phases/upload-csv.ts` | **New file** — upload CSV to MinIO, trigger S3 import via Inngest |
| `src/smoke-test/phases/setup.ts` | Accept multiple sources, pass `customAccounts` through |
| `src/smoke-test/phases/assert.ts` | Add `named_account_balances` assertion by account name |
| `src/accounting/payroll/payroll-canonical-sink.ts` | Export `PAYROLL_HANDLERS` (currently module-private) |

### 1. S3/MinIO secrets — `provision.ts`

Add MinIO credentials to `buildSecrets()`:

```typescript
const required = {
  // ... existing ...
  LAKEHOUSE_INBOX_S3_BUCKET: 'test-bucket',
  LAKEHOUSE_INBOX_S3_READER_ACCESS_KEY: 'admin',
  LAKEHOUSE_INBOX_S3_READER_SECRET_KEY: 'password',
  LAKEHOUSE_INBOX_S3_WRITER_ACCESS_KEY: 'admin',
  LAKEHOUSE_INBOX_S3_WRITER_SECRET_KEY: 'password',
}
```

In `initializeGlobalEnv()`, set S3 env vars before `GlobalEnv.initializeOffline()`:

```typescript
export function initializeGlobalEnv(): void {
  // MinIO S3 — write from host uses localhost:9999, ClickHouse reads via minio:9000 (hardcoded in buildS3BaseUrl)
  process.env.LAKEHOUSE_S3_URL = 'http://localhost:9999'
  process.env.LAKEHOUSE_S3_BUCKET = 'test-bucket'
  process.env.LAKEHOUSE_S3_REGION = 'us-east-1'
  process.env.LAKEHOUSE_WRITER_S3_ACCESS_KEY = 'admin'
  process.env.LAKEHOUSE_WRITER_S3_SECRET_KEY = 'password'
  GlobalEnv.initializeOffline({ ignoreRequiredSecrets: true })
}
```

The write URL (`localhost:9999`) is for `writeCSVToInbox` running on the host. The read URL (`minio:9000`) is hardcoded in `buildS3BaseUrl` for ClickHouse inside Docker — no change needed.

### 2. Register S3 import workflow — `serve.ts`

Import and register `s3ImportWorkflow`:

```typescript
import { s3ImportWorkflow } from '~/data-lake/data-ingestion/workflows/import'

// In startSmokeInngestServer:
const functions = [...lakehouseObjectExtractWorkflows, s3ImportWorkflow]
```

### 3. Payroll source profile — `source-profiles.ts`

Export `PAYROLL_HANDLERS` from `payroll-canonical-sink.ts` (change `const` to `export const`).

Add test subclasses and profile:

```typescript
class TestPayrollSource extends CanonicalQueueSource<PayrollObjectTypes> {
  constructor(log: Observability, tenantID: string) {
    super(log, tenantID, 'payroll', LakehouseClientID.PAYROLL_MODULE, { payroll_lines: true })
  }
  async runOnce(log: Observability) { return this.run(log) }
}

class TestPayrollSink extends CanonicalQueueSink<
  PayrollObjectTypes,
  ModuleConfigRecordFor<ConfigAccountingModuleKey.Payroll_v1>
> {
  constructor(log, tenantID, accounting, lakehouse) {
    super(log, tenantID, accounting, lakehouse, PAYROLL_HANDLERS)
  }
  async runOnce(log: Observability) { return this.run(log) }
}

[DataLakeSource.Payroll]: {
  syncInKey: SyncInKey.PayrollCSV_v1,
  startSyncIn: null,  // init acme already creates the payroll subledger
  moduleConfigKey: ConfigAccountingModuleKey.Payroll_v1,
  moduleConfigData: { auto_process_runs: true },
  extractSubledgerAccountIDs: null,
  lakehouseClientID: LakehouseClientID.PAYROLL_MODULE,
  createSource: (log, tenantID) => new TestPayrollSource(log, tenantID),
  createSink: (log, tenantID, accounting, lakehouse) => new TestPayrollSink(log, tenantID, accounting, lakehouse),
}
```

### 4. New phase schemas — `types.ts`

Add two new phase step schemas:

```typescript
const runNtlStepSchema = ak({ phase: "'run_ntl'", script: 'string' })
const uploadCsvStepSchema = ak({
  phase: "'upload_csv'",
  csv: 'string',
  run_date: 'string',
  currency: 'string',
})
```

Add them to `phaseStepSchema` union.

Expand `SetupContext`:

```typescript
export type SetupContext = {
  entityID: string
  subledgerAccountIDs: Record<string, string>
  customAccounts: Record<string, string>  // name → account ID (from run_ntl phase)
}
```

Add `named_account_balances` to expected JSON schema:

```typescript
const namedAccountBalanceSchema = ak({
  account_name: 'string',      // key into SetupContext.customAccounts
  expected_net_amount: 'number',
  description: 'string',
})

const expectedJSONSchema = ak({
  core_lines: {
    'line_count?': { expected: 'number', description: 'string' },
    'account_balances?': accountBalanceSchema.array(),
    'named_account_balances?': namedAccountBalanceSchema.array(),
  },
})
```

### 5. `run_ntl` phase — new file `phases/run-ntl.ts`

```typescript
export async function runNtlPhase(
  log: Observability,
  tenantID: string,
  scriptPath: string,
  context: SetupContext,
): Promise<void>
```

- Read NTL file from `scriptPath`
- Get DB stores: `DBClient(tenantID).accounting(log)`, `.billing(log)`, `.config(log)`
- Call `runNtlString(content, { db: { accounting, billing, config }, log })`
- Extract account variables from result: for each variable in `result.variables` that has an `.id` field, store in `context.customAccounts[varName] = id`

### 6. `upload_csv` phase — new file `phases/upload-csv.ts`

```typescript
export async function runUploadCsv(
  log: Observability,
  tenantID: string,
  csvPath: string,
  runDate: string,
  currency: string,
): Promise<void>
```

- Read CSV file from `csvPath`
- Get `DataLakeControlStore`: `DBClient(tenantID).dataLake(log)`
- Call `PayrollCSV.uploadCSV(dataLake, { tenantID, log, filename, csvContent, runDate: Temporal.PlainDate.from(runDate), currencyCode: currency as CurrencyCode, userID: 'smoke-test' })`
- The `uploadCSV` call writes to MinIO and sends the Inngest S3 import event
- Inngest server handles the event (since we registered `s3ImportWorkflow`), which runs the ClickHouse `s3()` import
- Wait/poll for data to appear in `s3_import__payroll` table (query ClickHouse HTTP API)

### 7. Wire phases into runner — `main.ts`

Add two new cases to the phase dispatch switch:

```typescript
case 'run_ntl': {
  const scriptPath = path.join(scenario.dir, step.script)
  status(scenario.name, 'run_ntl', '...')
  await runNtlPhase(log, scenario.tenantID, scriptPath, setupContext)
  status(scenario.name, 'run_ntl', 'OK')
  break
}

case 'upload_csv': {
  const csvPath = path.join(scenario.dir, step.csv)
  status(scenario.name, 'upload_csv', '...')
  await runUploadCsv(log, scenario.tenantID, csvPath, step.run_date, step.currency)
  status(scenario.name, 'upload_csv', 'OK')
  break
}
```

Initialize `setupContext.customAccounts = {}` in setup.

### 8. Assert named account balances — `assert.ts`

After the existing `account_balances` loop, add:

```typescript
if (expected.core_lines.named_account_balances) {
  for (const balance of expected.core_lines.named_account_balances) {
    const accountID = context.customAccounts[balance.account_name]
    if (!accountID) throw new Error(`Named account "${balance.account_name}" not found in customAccounts`)
    // Same balance check logic as account_balances
  }
}
```

### 9. Scenario files

Directory: `src/smoke-test/scenarios/payroll-csv-rippling-betterment/`

**`scenario.json`:**
```json
{
  "source": "payroll",
  "phases": [
    { "phase": "run_ntl", "script": "setup.ntl" },
    { "phase": "upload_csv", "csv": "seed/payroll.csv", "run_date": "2026-02-13", "currency": "USD" },
    { "phase": "transform" },
    { "phase": "process_queue" },
    { "phase": "assert", "expected": "expected/expected.json" }
  ]
}
```

**`setup.ntl`** — Create accounts and mappings:
```ntl
load entity -> acme_entity;

---
new account -> betterment;
name = "Betterment"
class = "liability"
subclass = "payroll_liability"
entities = [$acme_entity.entity]

---
new account -> rippling;
name = "Rippling"
class = "liability"
subclass = "payroll_liability"
entities = [$acme_entity.entity]

---
new payroll mappings;
mappings = csv```
account_number_pattern, match_type, account_id
'2330', 'exact', $betterment.id
'2', 'prefix', $rippling.id
'5', 'prefix', $rippling.id
```
```

Three mappings: 2330 → Betterment (401K), 2xxx → Rippling, 5xxx → Rippling.

**`seed/payroll.csv`** — 36-line CSV derived from `rippling-betterment.ntl` amounts. Debit lines use 6xxx GL accounts (expense), credit lines use 2xxx/2330 (liability). `PayrollCSV.uploadCSV` prepends Run ID, Currency Code, Run Date columns.

**`expected/expected.json`:**
```json
{
  "core_lines": {
    "account_balances": [
      { "account_ref": "payroll_transfer", "expected_net_amount": 0, "description": "Payroll Clearing nets to zero" },
      { "account_ref": "payroll_expense", "expected_net_amount": -2045057, "description": "Payroll Expense: total debits" }
    ],
    "named_account_balances": [
      { "account_name": "betterment", "expected_net_amount": 193333, "description": "Betterment: 401K credits" },
      { "account_name": "rippling", "expected_net_amount": 1851724, "description": "Rippling: all other credits" }
    ]
  }
}
```

Note: exact amounts and signs need calibration from a first run.

### Key design decisions

1. **S3 write from host, read from Docker**: `writeCSVToInbox` uses `LAKEHOUSE_S3_URL=http://localhost:9999` (host → MinIO). ClickHouse reads via `http://minio:9000` (Docker internal, hardcoded in `buildS3BaseUrl`). No code change needed for the read path.
2. **`run_ntl` mutates SetupContext**: The phase captures NTL output variables and populates `context.customAccounts`. This avoids needing AccountRef entries for every custom account.
3. **Reuse `PayrollCSV.uploadCSV`**: Rather than reimplementing the CSV prepend logic, call the production upload function directly. This tests the real code path.
4. **S3 import singleton concern**: The `s3ImportWorkflow` has `singleton: { key: 'event.data.data.tableName', mode: 'skip' }`. If multiple payroll scenarios ran in parallel, only the first would execute. Fine for now since there's one payroll scenario.

### Verification

```bash
# Typecheck
pnpm --filter fdp-backend typecheck

# Run just the payroll scenario
pnpm smoke-test run --scenario payroll-csv-rippling-betterment

# Run all scenarios (payroll + existing spend/stripe)
pnpm smoke-test
```

First run: use relaxed assertions to calibrate exact expected amounts, then tighten.

