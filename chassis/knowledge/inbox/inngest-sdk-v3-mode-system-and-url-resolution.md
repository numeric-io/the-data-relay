---
type: draft
description: How the Inngest SDK v3 resolves dev server URLs — the mode system, priority chain, and the fix for ECONNREFUSED when ports don't match defaults.
tags:
  - inbox
  - data-platform
  - typescript
maps:
links:
  - https://www.inngest.com/docs/reference/client/create
  - https://github.com/inngest/inngest-js
created_at: 2026-02-20
---

# Inngest SDK v3 Mode System and URL Resolution

## Context

While building a smoke test framework for the FDP data lakehouse pipeline, we hit a chain of `ECONNREFUSED` errors when the Inngest SDK tried to send events. The root cause: a recent PR (#1540, worktree isolation) changed docker-compose port mappings from hardcoded `8288:8288` to `${INNGEST_PORT:-3004}:8288`. The SDK's hardcoded default dev server URL is `http://localhost:8288`, which no longer matched.

The fix was one line, but finding it required tracing through the SDK's mode system and URL resolution chain.

## The Mode System

The SDK uses a `Mode` object to determine whether it's running in dev or cloud mode. Mode has three key properties:

- **`type`**: `"dev"` or `"cloud"`
- **`isExplicit`**: whether mode was set by the user (constructor option or env var) vs inferred from the environment
- **`explicitDevUrl`**: an optional URL attached to explicit dev mode — only set when `INNGEST_DEV` contains a parseable URL

Mode is resolved by `getMode()` with this priority:

```
1. explicitMode param (from isDev constructor option)  →  explicit, no URL
2. client's existing mode (if already explicit)         →  short-circuits
3. INNGEST_DEV env var with URL value                   →  explicit, WITH URL
4. INNGEST_DEV env var with boolean value               →  explicit, no URL
5. Environment inference (prod checks)                  →  inferred
```

The critical insight: **`isDev: true` on the constructor hits priority 1**, creating an explicit mode *without* `explicitDevUrl`. This means `INNGEST_DEV` (priority 3) is never checked — it's short-circuited by the constructor's explicit mode.

## URL Resolution Chain

Both `_apiBaseUrl` and `_eventBaseUrl` are resolved in `loadModeEnvVars()` during construction:

```
this._eventBaseUrl =
  this.options.baseUrl                              // 1. Constructor option (highest priority)
  || this.mode.env[INNGEST_EVENT_API_BASE_URL]      // 2. Specific event URL env var
  || this.mode.env[INNGEST_BASE_URL]                // 3. General base URL env var
  || this.mode.getExplicitUrl(defaultEventBaseUrl)  // 4. Mode-derived default
```

When `isDev: true` is passed without `options.baseUrl`:
- Steps 1-3 return nothing (no constructor baseUrl, mode's env doesn't have the keys because it was created with `explicitMode` which doesn't read env vars)
- Step 4 calls `getExplicitUrl()` → mode is explicit dev without `explicitDevUrl` → returns `defaultDevServerHost` = `http://localhost:8288/`

Event sending in `_send()` then uses `this.sendEventUrl` (derived from `_eventBaseUrl`), which points at 8288 regardless of `INNGEST_DEV`.

## The Fix

The `ClientOptions` interface accepts `baseUrl` — priority 1 in the resolution chain, bypassing all mode logic:

```typescript
export const dataLakeInngest = new Inngest({
  id: DATA_LAKE_APP_NAME,
  isDev: process.env.ENVIRONMENT !== 'prod',
  baseUrl: process.env.INNGEST_DEV || undefined,  // <-- one line
  checkpointing: false,
})
```

With `INNGEST_DEV=http://localhost:3004` in `.env` (loaded by dotenv before module evaluation), the client sends events to the correct port. The `serve()` handler also accepts `baseUrl` for function registration, which follows the same pattern the normal dev flow uses with `INNGEST_BASE_URL` from Infisical.

## Key Takeaway

When the Inngest SDK's `isDev: true` is set on the constructor, env vars like `INNGEST_DEV` and `INNGEST_BASE_URL` are bypassed for mode detection. But `options.baseUrl` on the constructor always wins — it's checked before any mode logic. If you need to override the dev server URL while keeping `isDev: true`, use `baseUrl`, not env vars.

## Gotcha: `setEnvVars()` Doesn't Help Either

The SDK provides `client.setEnvVars()` which re-evaluates mode from the environment. But it passes `client: this` to `getMode()`, which short-circuits at priority 2 ("client's existing mode is already explicit"). So calling `setEnvVars()` after construction cannot override an `isDev: true` mode.
