// Opaque Types — Parse, Don't Validate
//
// Gleam's opaque types ensure a value can only be constructed through a
// validation function, so downstream code never needs to re-validate.
//
// source: original
// created: 2026-02-08
// tags: gleam, code-design
//
// The "parse, don't validate" idea: instead of checking a raw value and
// passing it along as the same type (hoping nobody skips the check),
// parse it into a new type that can only exist if validation passed.
// Gleam's `pub opaque type` makes the constructor invisible outside the
// defining module — the only way to get a TenantId is through
// parse_tenant_id. Every function that accepts TenantId gets the
// invariant for free. This is [[the boundary rule]] encoded in the type
// system: validate once at the edge, trust the type everywhere inside.
//
// The `use <- bool.guard(...)` lines are early-return guards — another
// application of the `use` expression (see [[use-expression-result-pipeline]]).
// Each guard short-circuits with an Error if the condition holds,
// otherwise execution continues to the next line.
//
// References:
// - https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/
// - [[the boundary rule]]

import gleam/bool
import gleam/string

pub type ValidationError {
  Empty
  InvalidPrefix
  TooLong(max: Int)
}

pub opaque type TenantId {
  TenantId(String)
}

/// The only way to construct a TenantId. The opaque type makes the
/// TenantId constructor invisible outside this module.
pub fn parse_tenant_id(raw: String) -> Result(TenantId, ValidationError) {
  use <- bool.guard(when: string.is_empty(raw), return: Error(Empty))
  use <- bool.guard(when: !string.starts_with(raw, "tenant_"), return: Error(InvalidPrefix))
  use <- bool.guard(when: string.length(raw) > 64, return: Error(TooLong(max: 64)))
  Ok(TenantId(raw))
}

/// Downstream code accepts TenantId — no validation needed, the type
/// guarantees it. You can't accidentally pass an unvalidated string.
pub fn fetch_config(tenant: TenantId) -> Result(Config, DbError) {
  let TenantId(id) = tenant
  db.query("SELECT * FROM configs WHERE tenant_id = $1", [id])
}

// Notes:
// - This pattern shines in multi-tenant systems where a raw string
//   slipping through as a tenant identifier is a correctness (and
//   security) bug. The type makes that category of mistake impossible.
// - The opaque type has zero runtime overhead — it's still a String
//   underneath. The protection is purely at compile time.
// - You can expose a `to_string(id: TenantId) -> String` function for
//   serialization boundaries (logging, JSON encoding) while keeping
//   construction locked down.
// - The same pattern works for any validated identifier or value:
//   AccountId, Amount, EmailAddress — anywhere you'd otherwise sprinkle
//   validation checks throughout the codebase.
