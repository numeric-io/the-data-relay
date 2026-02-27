---
type: codex
description: The Inngest REST API reports "Completed" for runs that are still sleeping — ended_at is the only reliable completion signal.
tags:
  - codex
  - inbox
  - data-engineering
sources:
  - "https://www.inngest.com/docs/examples/fetch-run-status-and-output"
  - "https://www.inngest.com/docs/reference/functions/step-invoke"
  - "https://www.inngest.com/docs/learn/inngest-steps"
related:
  - "[[tigerstyle]]"
created_at: 2026-02-10
---

# Inngest REST API — Status Quirks

## The problem

The Inngest REST API reports `status: "Completed"` for function runs that are **not actually finished**. Specifically, when a multi-step function is sleeping between steps — e.g., waiting for a `step.invoke()` to return, or paused via `step.sleep()` — the REST API still reports the run as `"Completed"`.

This is deeply misleading. A dashboard or monitoring system that checks `status === "Completed"` to determine whether a run has finished will show in-progress runs as done.

## The workaround

The only reliable signal for true completion is the `ended_at` field:

```typescript
// WRONG: status alone is not reliable.
const isDone = run.status === 'Completed'

// CORRECT: a truly completed run has both status and ended_at set.
const isDone = run.status === 'Completed' && run.ended_at !== null

// For dashboard display, correct the misleading status:
const displayStatus =
  run.status === 'Completed' && !run.ended_at
    ? 'Running'   // Still sleeping between steps.
    : run.status
```

When `status` is `"Completed"` but `ended_at` is `null`, the run is sleeping between steps and will resume later. When both `status` is `"Completed"` and `ended_at` is set to an ISO timestamp, the run is genuinely finished.

## Run status values

The Inngest REST API uses these status values (not comprehensively documented):

| Status      | Meaning                                         | Terminal? |
| ----------- | ----------------------------------------------- | --------- |
| `Running`   | Actively executing a step                       | No        |
| `Completed` | Finished **or** sleeping between steps (!)      | Maybe     |
| `Failed`    | All retries exhausted, run failed                | Yes       |
| `Cancelled` | Manually or programmatically cancelled           | Yes       |

The ambiguity of `"Completed"` is the core issue. It conflates "the current step execution completed" with "the entire function run completed."

## Why this happens

Inngest's durable execution model works by replaying function steps. Each step execution is an independent HTTP request to your function endpoint. Between steps, the run is "sleeping" — the function is not executing, and the Inngest server holds the state. From the API's perspective, the most recent step execution *did* complete successfully, so it reports `"Completed"`. But the overall function orchestration is still in progress.

This is an implementation detail leaking through the API. The `status` field reflects step-level completion, while `ended_at` reflects function-level completion.

## Where we hit this

Discovered while building the FDP dashboard's "Latest Source Runs" panel (`fdp-subsystem.ts`). The Data Inngestion subsystem fetches recent `SourceExtractTriggered` events and their run statuses from the Inngest dev server. Without the `ended_at` check, all runs appeared as "Completed" in the dashboard even while actively processing — because the source-extract function uses `step.invoke()` to call child functions, and between those invocations the run sleeps.

## Defensive pattern

When consuming Inngest run status from the REST API, always pair the status check with `ended_at`:

```typescript
function isRunTerminal(run: { status: string; ended_at: string | null }): boolean {
  if (run.status === 'Failed' || run.status === 'Cancelled') return true
  if (run.status === 'Completed' && run.ended_at) return true
  return false
}
```

This follows the [[tigerstyle]] principle of paired assertions — check both the status *and* the timestamp to confirm completion, because neither alone tells the full story.
