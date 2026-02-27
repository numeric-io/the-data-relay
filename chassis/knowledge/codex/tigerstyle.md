---
type: codex
description: TigerBeetle's coding philosophy — fail-fast, bounded everything, paired assertions, explicit control flow. The foundation of March's coding style.
tags:
  - codex
  - code-design
sources:
  - https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md
  - https://tigerbeetle.com/blog/2023-12-27-it-takes-two-to-contract
  - https://www.usenix.org/system/files/conference/osdi14/osdi14-paper-yuan.pdf
  - https://matklad.github.io/2023/11/15/push-ifs-up-and-fors-down.html
related:
  - "[[the boundary rule]]"
created_at: 2026-02-08
---

# TigerStyle

[TigerStyle](https://github.com/tigerbeetle/tigerbeetle/blob/main/docs/TIGER_STYLE.md) is the coding philosophy behind [TigerBeetle](https://tigerbeetle.com/), a distributed financial transactions database written in Zig. It originates from systems programming but the principles are language-agnostic. March adopted it as the foundation of his coding style, adapted to TypeScript and Python for the Numeric data platform work.

The core priorities are **safety, performance, developer experience** — in that order.

## Key principles

### Fail fast

The system should detect errors as close to their origin as possible. A bug that crashes in development is cheaper than a bug that corrupts data in production. Every assertion is a tripwire — the earlier it fires, the smaller the blast radius.

### Assertions everywhere

Assertions are not optional safety checks. They are the primary mechanism for encoding programmer intent. The target: **a minimum of two assertions per function** — checking arguments, return values, preconditions, postconditions, and invariants.

Assertions detect **programmer errors**, not operating errors. A function that receives an argument its caller should never have passed has found a bug. The correct response is to crash, not to return an error. See [[the boundary rule]] for the full distinction.

Split compound assertions. `assert(a); assert(b);` is better than `assert(a && b);` — simpler to read, more precise when it fails.

Assert the **positive space** (what you expect) AND the **negative space** (what you don't expect). Bugs live at the boundary between valid and invalid data.

### Paired assertions

For every property you want to enforce, find at least two different code paths where an assertion can verify it. The idea: if data is valid when written, assert it's still valid when read. If an invariant holds before a transformation, assert it holds after.

```typescript
// Assert before writing to ClickHouse.
assert(record.tenant_id !== null, "null tenant_id before write");

// Assert after reading from ClickHouse.
assert(record.tenant_id !== null, "null tenant_id after read");
```

If the first assertion passes but the second fails, the bug is between them — in the write path, the storage layer, or the read path. Paired assertions narrow the search space.

Source: [It Takes Two to Contract](https://tigerbeetle.com/blog/2023-12-27-it-takes-two-to-contract).

### Put a limit on everything

Everything in reality has a limit. All loops must have a fixed upper bound. All queues must have a maximum size. All retries must have a maximum count. Unbounded anything is a latent liveness bug — infinite loops, memory exhaustion, tail latency spikes.

Where a loop genuinely cannot terminate (event loops, long-polling), assert that fact explicitly. The assertion documents the intent and distinguishes "unbounded by design" from "unbounded by accident."

### Explicit control flow

No recursion — it makes bounding execution depth difficult. Minimal abstraction — every layer is a potential leak. Simple, flat control flow that a reader can trace without jumping between files.

Split compound conditions into nested `if/else` branches. This makes every case visible and every branch assertable. Prefer `if (a) { if (b) { ... } }` over `if (a && b) { ... }` when the cases need different handling.

Negations are error-prone. State invariants positively: `if (index < length)` is easier to get right than `if (!(index >= length))`.

### Static allocation

All memory allocated at startup, none after initialization. This eliminates use-after-free, reduces allocator pressure, and forces the designer to think about all possible memory usage patterns upfront. The constraint produces simpler designs.

In managed languages (TypeScript, Python) this translates to: avoid unbounded growth. Pre-allocate pools and buffers where possible. Don't let data structures grow without limits. Know the maximum size of every collection.

### Push ifs up, fors down

From [matklad](https://matklad.github.io/2023/11/15/push-ifs-up-and-fors-down.html): centralize control flow in the parent function. Move non-branching logic to helpers. The parent owns all `if`/`switch` decisions; helpers are pure computation that doesn't care about control flow.

Similarly, centralize state manipulation. Let the parent hold state in local variables, use helpers to compute what needs to change, and apply changes in one place. Keep leaf functions pure.

### Handle all errors

An [analysis of production failures](https://www.usenix.org/system/files/conference/osdi14/osdi14-paper-yuan.pdf) in distributed data-intensive systems found that the majority of catastrophic failures could have been prevented by simple testing of error handling code. Every error path must be exercised. Every `catch` must do something meaningful.

### Performance from the outset

The biggest performance wins (1000x) come from design decisions, not from profiling after the fact. Think about the four resources — network, disk, memory, CPU — and their two characteristics — bandwidth and latency. Do back-of-the-envelope sketches before writing code. Optimize for the slowest resources first, adjusted for frequency of access.

Batch everything. Let the CPU sprint in straight lines instead of context-switching on every event. Amortize costs across operations. Distinguish control plane (infrequent, can be slow) from data plane (frequent, must be fast).

## Adapting TigerStyle to TypeScript

The Zig-specific mechanics don't transfer directly, but the philosophy does:

| Zig mechanic | TypeScript adaptation |
|---|---|
| `comptime` assertions | Build-time type checks, `as const` assertions, schema validation at startup |
| Static memory allocation | Pre-sized maps, bounded queues, pool patterns, no unbounded `.push()` |
| No recursion | Iterative algorithms, explicit stacks, bounded loop counters |
| `@prefetch` / explicit optimization | Explicit library options at call sites, no reliance on defaults |
| Paired assertions on disk I/O | Paired assertions on database writes/reads, API request/response |

The assertion density target (two per function) applies directly. TypeScript's `assert()` from `node:assert` or a custom `assert` function that throws works identically to the Zig pattern.

## Why this matters

TigerStyle is optimized for **correctness in systems that cannot afford to be wrong** — financial databases, consensus protocols, storage engines. The Numeric data platform handles financial data. Marchhouse is a storage engine. Both domains have zero tolerance for silent data corruption. The philosophy fits.

The deeper insight is that these practices aren't just about catching bugs — they're about **making the code's assumptions visible**. Assertions are executable documentation. Limits are documented constraints. Explicit control flow is documented logic. A codebase written this way can be audited by reading the assertions alone.
