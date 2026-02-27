// Rust Typestate Pattern
//
// Zero-sized types enforce state machine transitions at compile time,
// making invalid states unrepresentable.
//
// source: original
// created: 2026-02-08
// tags: rust, code-design
//
// The typestate pattern encodes a state machine into the type system. Each
// state is a zero-sized type (ZST), and transitions are methods that consume
// `self` and return a new type. The compiler enforces valid transitions —
// calling a method on the wrong state is a type error, not a runtime panic.
// Invalid states are literally unrepresentable.
//
// This is the compile-time equivalent of assertions. Where TigerStyle says
// "assert invariants at runtime," typestates say "make the invariants
// impossible to violate in the first place." The assertion density is
// infinite — every call site is checked.
//
// References:
// - [[tigerstyle]]
// - [[Project Marchhouse - toy ClickHouse implementation|Project Marchhouse]]

use std::marker::PhantomData;

// States — zero-sized types, no runtime cost.
struct Draft;
struct Pending;
struct Posted;

struct Transfer<State> {
    id: u64,
    amount: u64,
    _state: PhantomData<State>,
}

impl Transfer<Draft> {
    fn new(id: u64, amount: u64) -> Self {
        Transfer { id, amount, _state: PhantomData }
    }

    // Consuming self means you can't use the Draft after submitting.
    fn submit(self) -> Transfer<Pending> {
        Transfer { id: self.id, amount: self.amount, _state: PhantomData }
    }
}

impl Transfer<Pending> {
    fn post(self) -> Transfer<Posted> {
        Transfer { id: self.id, amount: self.amount, _state: PhantomData }
    }

    fn void(self) {
        // Transfer is consumed — dropped, gone.
    }
}

impl Transfer<Posted> {
    fn ledger_entry(&self) -> String {
        format!("Transfer {} posted for {}", self.id, self.amount)
    }
}

// Usage — the compiler enforces the lifecycle:
fn main() {
    let transfer = Transfer::new(1, 5000);

    // transfer.post();       // Compile error: no method `post` on Transfer<Draft>
    // transfer.void();       // Compile error: no method `void` on Transfer<Draft>

    let pending = transfer.submit();

    // transfer.submit();     // Compile error: value used after move

    let posted = pending.post();

    // pending.post();        // Compile error: value used after move

    println!("{}", posted.ledger_entry());
}

// Notes:
// - The financial domain is full of state machines — transfers go from draft
//   to pending to posted (or voided). TigerBeetle uses this exact pattern
//   for its two-phase transfers.
// - The `move` semantics are the secret weapon. Because `submit(self)`
//   consumes the value, you can't accidentally hold a reference to the old
//   state. Rust's ownership model makes this safe; in languages with garbage
//   collection, you'd need discipline to avoid holding stale references.
// - Tradeoff: API rigidity. Typestates work best when the state machine is
//   fixed at compile time. If transitions depend on runtime data (e.g.,
//   "post if amount < threshold, else escalate"), you need to handle the
//   branching at the call site.
// - Compared to the runtime approach:
//       fn post(&mut self) -> Result<(), Error> {
//           assert!(self.status == Status::Pending);
//           self.status = Status::Posted;
//           Ok(())
//       }
//   The typestate version eliminates the entire category of "called method
//   in wrong state" bugs. No runtime check, no runtime cost — PhantomData
//   is zero-sized, so Transfer<Draft> and Transfer<Pending> have identical
//   memory layouts. The state exists only in the type system.
// - Applies directly to [[Project Marchhouse - toy ClickHouse
//   implementation|Project Marchhouse]] — merge parts have a lifecycle
//   (writing → sealed → merging → merged) that maps naturally to typestates.
