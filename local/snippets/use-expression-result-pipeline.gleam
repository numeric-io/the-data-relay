// Use Expressions for Result Pipelines
//
// Gleam's `use` expression turns nested callbacks into linear,
// top-to-bottom pipelines.
//
// source: original
// created: 2026-02-08
// tags: gleam, code-design
//
// `use` is syntactic sugar for callbacks. Each `use` binds the Ok value
// from a Result; if any step returns Error, the whole chain short-circuits.
// It's Gleam's answer to Rust's `?` operator and Haskell's do-notation,
// but expressed as a general callback flattener — it works with any
// function that takes a callback as its last argument, not just Result.
//
// This is [[the boundary rule]] in action. Validation and fallible
// operations happen at the boundary via Result types, and the `use`
// syntax keeps the pipeline flat and readable. No exceptions, no hidden
// control flow — every failure point is visible on its own line. Compare
// this to [[tigerstyle]]'s insistence on simple, explicit control flow.
//
// References:
// - https://tour.gleam.run/everything/#flow-control-use
// - [[the boundary rule]]
// - [[tigerstyle]]

import gleam/result

pub type TransferError {
  NotFound(String)
  InsufficientFunds
  InvalidAmount
  AccountFrozen(String)
}

pub type Transfer {
  Transfer(id: String, from: String, to: String, amount: Int)
}

pub type Receipt {
  Receipt(transfer_id: String, amount: Int, balance_after: Int)
}

// Without `use`, this would be deeply nested result.try callbacks:
//
//   result.try(fetch_transfer(id), fn(transfer) {
//     result.try(validate(transfer), fn(validated) {
//       result.try(debit(validated), fn(balance) {
//         Ok(Receipt(...))
//       })
//     })
//   })
//
// With `use`, each line reads as "bind the Ok value, or short-circuit":

pub fn process_transfer(
  transfer_id: String,
) -> Result(Receipt, TransferError) {
  use transfer <- result.try(fetch_transfer(transfer_id))
  use validated <- result.try(validate(transfer))
  use balance <- result.try(debit(validated))

  Ok(Receipt(
    transfer_id: transfer.id,
    amount: validated.amount,
    balance_after: balance,
  ))
}

// Notes:
// - `use` is not special-cased to Result — it desugars any function that
//   takes a callback as its last argument. This means it works with
//   result.try, result.map, list.each, bool.guard, or any custom function
//   with the same shape.
// - The desugaring: `use x <- f(a)` becomes `f(a, fn(x) { ... })` where
//   `...` is everything after the `use` line. This is why it must appear
//   inside a function body — the rest of the function becomes the callback.
// - Compared to Rust's `?`, `use` is more general (not tied to Result) but
//   more verbose (you name the unwrapping function explicitly). The
//   explicitness is a feature — you always see what happens on Error.
// - For pipelines that need cleanup or logging on failure, you can swap
//   result.try for a custom function that logs before propagating. The
//   `use` syntax doesn't change — only the function you pass to `<-`.
