---
type: quest
description: Introduce SourceProfile abstraction and add Stripe, Brex, and InternalBank smoke test support.
status: done
project: "[[Project Crucible - FDP end-to-end testing and production readiness|Project Crucible]]"
operation:
tags:
  - quest
  - inbox
created_at: 2026-02-23
---

Generalize the smoke test framework from hardcoded Ramp-only paths to a `SourceProfile` abstraction that encapsulates per-source setup, ingestion, queue source/sink classes, and module configuration. Add profiles for Ramp, Brex, Stripe (PaymentProcessor module), and InternalBank (Bank module). Ship the first non-Spend scenario (Stripe balance transactions). Done when the framework can run scenarios for any registered source and the Stripe scenario passes end-to-end.

Key deliverables:
- [x] `SourceProfile` type and registry in `source-profiles.ts`
- [x] Profiles for Ramp, Brex, Stripe, InternalBank
- [x] Generic setup/queue/assert phases dispatching through profiles
- [x] Stripe `startSyncIn` via `initializePaymentProcessorV1Module` (with module config ordering fix)
- [x] First Stripe scenario: `stripe-balance-transactions` with seed data and assertions
- [x] ArkType schema for skipped manifest validation (replaced manual typeof narrowing)
