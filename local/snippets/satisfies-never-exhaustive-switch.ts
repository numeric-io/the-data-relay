// Satisfies Never — Exhaustive Switch Without Unused Variables
//
// Compile-time exhaustiveness check that avoids TS6133 (unused variable).
//
// source: fdp — data-lake/data-ingestion/fdp-subsystem.ts
// created: 2026-02-10
// tags: code-design
//
// The common pattern for exhaustive switches in TypeScript uses a variable
// assignment: `const _exhaustive: never = value`. This triggers TS6133
// ("declared but never read") unless you disable the lint or prefix with
// underscore — which some configs still flag. The `satisfies` operator
// (TS 4.9+) achieves the same compile-time check as an expression statement
// with no binding, so there's nothing to be "unused."
//
// The principle: if you only need a type-level assertion, don't introduce
// a value-level binding. `satisfies` is a type-only operator — it narrows
// and checks without emitting any JS or creating any variable.
//
// References:
// - https://www.typescriptlang.org/docs/handbook/release-notes/typescript-4-9.html

type InngestRunStatus = "Completed" | "Failed" | "Running" | "Cancelled";
type Status = InngestRunStatus | "Pending";

function runStatusToBadge(
  status: Status
): "ok" | "error" | "warn" | "unknown" {
  switch (status) {
    case "Completed":
      return "ok";
    case "Failed":
      return "error";
    case "Running":
    case "Pending":
      return "warn";
    case "Cancelled":
      return "unknown";
    default:
      // If a new variant is added to Status without updating this switch,
      // TypeScript reports: "Type 'NewVariant' does not satisfy 'never'."
      status satisfies never;
      return "unknown";
  }
}

// Notes:
// - The old pattern (`const _exhaustive: never = status`) works but creates
//   a variable that exists only to fail compilation. The underscore prefix
//   is a convention to signal "intentionally unused," but not all linters
//   or TS configs respect it — and it's misleading since the variable's
//   whole purpose is the type annotation, not the binding.
// - `satisfies never` is purely a type-level check. It compiles to nothing.
// - Both patterns produce equally clear error messages when a case is missed.
// - The `return 'unknown'` after `satisfies never` is dead code at the type
//   level but required for runtime safety — if the value comes from an
//   untyped boundary (e.g., JSON parse), the function still returns cleanly.
