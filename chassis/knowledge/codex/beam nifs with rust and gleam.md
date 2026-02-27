---
type: codex
description: How BEAM NIFs work, how to write them in Rust via Rustler, and how to call them from Gleam.
tags:
  - codex
  - beam
  - rust
  - gleam
sources:
  - "https://www.erlang.org/doc/system/nif.html"
  - "https://github.com/rusterlium/rustler"
  - "https://hexdocs.pm/rustler/readme.html"
  - "https://www.erlang.org/doc/system/erl_nif.html"
related:
  - "[[codex/zettelkasten method]]"
created_at: 2026-02-08
---

## What NIFs are

NIFs (Native Implemented Functions) are the BEAM's mechanism for calling native code — C, Rust, or any language that can produce a shared library — from Erlang, Elixir, or Gleam. A NIF is loaded into the BEAM VM as a shared object (`.so` / `.dylib`) and called like any other function, but it executes native machine code rather than BEAM bytecode.

NIFs exist because some work is fundamentally better done outside the BEAM: CPU-intensive computation, direct syscalls, interfacing with C libraries, or — in the case of [[Project Marchhouse - toy ClickHouse implementation|Project Marchhouse]] — managing a custom storage engine that needs precise control over memory layout and disk I/O.

## How they work

1. **The native side** defines functions that accept and return BEAM terms. In C this means working with the `ERL_NIF_TERM` type directly. In Rust, [Rustler](https://github.com/rusterlium/rustler) provides safe wrappers that handle encoding/decoding between Rust types and BEAM terms.

2. **The BEAM side** declares a module whose functions are backed by the native library. When the module loads, the BEAM resolves function names to their native implementations.

3. **Data crosses the boundary via term encoding.** BEAM terms are copied into native representations on the way in, and native values are encoded back into terms on the way out. There is no shared mutable state — the BEAM's immutability guarantees are preserved.

## The scheduler constraint

This is the most important thing to understand about NIFs: **a NIF runs on a BEAM scheduler thread, and while it runs, that scheduler cannot do anything else.** The BEAM typically runs one scheduler per CPU core. A NIF that blocks for 1ms can stall thousands of lightweight processes waiting on that scheduler.

The rules of thumb from the [Erlang NIF documentation](https://www.erlang.org/doc/system/nif.html):

- **< 1ms:** Safe to run on a normal scheduler. Most NIFs should aim for this.
- **1ms – 100ms:** Use [dirty schedulers](https://www.erlang.org/doc/system/erl_nif.html#dirty-nifs) (`dirty_cpu` for CPU-bound work, `dirty_io` for I/O-bound work). Dirty schedulers are a separate pool that won't block normal BEAM scheduling.
- **> 100ms:** Break the work into chunks and yield between them, or offload to a separate OS thread and communicate results back asynchronously.

For [[Project Marchhouse - toy ClickHouse implementation|Project Marchhouse]], this means storage operations (writing merge parts, compaction) should run on dirty I/O schedulers or be offloaded entirely, since disk writes can easily exceed 1ms.

## Rustler

[Rustler](https://github.com/rusterlium/rustler) is the standard library for writing BEAM NIFs in Rust. It provides:

- **Safe term encoding/decoding.** Rust structs that derive `NifStruct` or `NifUnitEnum` automatically convert to and from BEAM terms. No manual memory management at the boundary.
- **Resource objects.** Opaque Rust values that can be passed through the BEAM as references without copying. This is how you'd hold a handle to a storage engine instance — the BEAM passes around an opaque reference, and Rust owns the actual data.
- **Dirty scheduler annotations.** Functions can be tagged as `#[nif(schedule = "DirtyCpu")]` or `#[nif(schedule = "DirtyIo")]` to run on the appropriate dirty scheduler pool.

A minimal Rustler NIF:

```rust
#[rustler::nif]
fn add(a: i64, b: i64) -> i64 {
    a + b
}

rustler::init!("Elixir.MyNif");
```

## Calling NIFs from Gleam

Gleam doesn't have its own NIF tooling — it uses the BEAM's standard mechanism through Erlang interop. The pattern:

1. Write the NIF in Rust with Rustler, targeting an Erlang module name.
2. In Gleam, declare the external function with `@external(erlang, "module_name", "function_name")`.
3. Gleam calls the function normally; the BEAM dispatches to the native code.

```gleam
// Gleam side — declares the external NIF
@external(erlang, "marchhouse_storage", "write_merge_part")
pub fn write_merge_part(
  partition_key: String,
  data: BitArray,
) -> Result(WriteResult, StorageError)
```

```rust
// Rust side — implements the NIF
#[rustler::nif(schedule = "DirtyIo")]
fn write_merge_part(
    partition_key: String,
    data: Binary,
) -> NifResult<WriteResult> {
    // ...
}

rustler::init!("marchhouse_storage");
```

The Gleam type system provides safety on the calling side, and Rustler provides safety on the implementation side. The gap is at the boundary — if the Rust NIF returns a term that doesn't match the Gleam type declaration, you get a runtime error. This is the one place where the two type systems don't overlap. Assertions at the boundary (validating shapes on both sides) are worth the cost.

## Implications for marchhouse

The NIF boundary is the architectural seam between marchhouse's two layers. Key design decisions it forces:

- **What crosses the boundary?** Execution plans go down (Gleam -> Rust), query results come back up (Rust -> Gleam). The less data that crosses, the less serialization overhead.
- **Granularity.** Fewer, coarser NIF calls are better than many fine-grained ones — each call has encoding/decoding overhead. Batch operations where possible.
- **Error handling.** Rust panics in a NIF crash the entire BEAM VM. Rustler converts panics to BEAM exceptions, but the Rust code should use `Result` types and never panic. The [[CLAUDE#Rules|Boundary Rule]] applies here: validate at the NIF boundary with Results, assert invariants inside the Rust storage engine.
- **Resource lifecycle.** The storage engine state (open files, merge part index, write buffers) should be held as a Rustler resource object, initialized once, and passed by reference on each NIF call.
