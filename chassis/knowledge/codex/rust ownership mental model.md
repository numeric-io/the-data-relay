---
type: codex
description: A practical mental model for Rust's ownership system, framed through the lens of resource management.
tags:
  - rust
  - codex
sources:
maps:
links:
created_at: 2026-02-08
---

# Rust Ownership Mental Model

Rust's ownership system is often taught as a set of rules to memorize: one owner, borrowing, lifetimes. A more useful frame is to think of it as **a compile-time resource management protocol** — the same kind of thinking that goes into designing database connection pools or file handle lifecycles, but enforced by the compiler instead of convention.

## The three rules as resource invariants

1. **Every value has exactly one owner.** This is the single-writer principle. At any point in time, exactly one binding is responsible for a value's lifecycle. This isn't novel — C++ `unique_ptr` does the same thing — but Rust makes it the default rather than an opt-in smart pointer.

2. **Borrowing is read-locking.** An immutable borrow (`&T`) is a shared read lock. Multiple readers can hold borrows simultaneously, but no writer can exist while readers are active. A mutable borrow (`&mut T`) is an exclusive write lock. The compiler enforces the readers-writer lock at compile time.

3. **Lifetimes are scope-bounded leases.** A lifetime annotation isn't telling the compiler how long something lives — it's telling the compiler that two references must be valid for the same scope. Think of it as a lease: the borrower's lease cannot outlive the owner's tenure.

## Why this matters for [[Project Marchhouse - toy ClickHouse implementation|Project Marchhouse]]

The storage engine layer — merge parts, compaction, buffer pools — is exactly the kind of code where ownership semantics pay off the most. Consider:

- **Merge parts** are owned values. A compaction job takes ownership of input parts and produces new output parts. The old parts are dropped (freed) when compaction completes. Rust enforces that no reader is still referencing a part that's being compacted — the borrow checker catches this at compile time.

- **Buffer pools** are a natural fit for arena-style allocation. Allocate a slab at startup, hand out `&mut [u8]` slices as exclusive borrows. The compiler guarantees no two writers alias the same buffer region.

- **Column data** that flows through the query pipeline can be passed by shared reference (`&[T]`) during read-only scan operations, then taken by ownership (`Vec<T>`) when a merge or aggregation needs to produce a new column. The type system makes the handoff explicit.

## The cost

Ownership has friction. Graphs, parent pointers, self-referential structures, and shared mutable state all fight the model. The standard escape hatches — `Rc<RefCell<T>>`, `Arc<Mutex<T>>`, `unsafe` — exist for good reason. The key insight is that reaching for an escape hatch should feel like a design decision, not a workaround. If you need `Rc` everywhere, the data structure might want a different shape.

## Sources

- [The Rust Book — Understanding Ownership](https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html)
- [The Rustonomicon — Ownership and Lifetimes](https://doc.rust-lang.org/nomicon/ownership.html)
- [Niko Matsakis — Rust: A Language for the Next 40 Years (RustConf 2019)](https://www.youtube.com/watch?v=A3AdN7U24iU)
