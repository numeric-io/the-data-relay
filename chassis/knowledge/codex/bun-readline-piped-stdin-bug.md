---
type: codex
description: Bun's node:readline silently drops lines when reading sequential questions from piped stdin. Use prompt() instead.
tags:
  - codex
  - inbox
  - typescript
sources:
  - "https://bun.sh/docs/api/utils#prompt"
related:
  - "[[codex/claude code sessionstart hooks|Claude Code SessionStart Hooks]]"
created_at: 2026-02-15
---

# Bun readline — sequential questions drop piped input

## The Problem

Bun's `node:readline/promises` implementation silently breaks when calling `.question()` sequentially on piped stdin. Only the first answer is read correctly — subsequent calls hang indefinitely.

```typescript
import { createInterface } from "node:readline/promises";

const rl = createInterface({ input: process.stdin, output: process.stderr });
const a1 = await rl.question("Q1: "); // works
const a2 = await rl.question("Q2: "); // hangs forever
rl.close();
```

```bash
printf "hello\nworld\n" | bun run script.ts
# Output: Q1: Got: hello
# Q2: <hangs>
```

The same code works correctly in Node.js. This is a Bun-specific bug in its Node compatibility layer — the readline implementation appears to consume the entire piped buffer on the first read, leaving nothing for subsequent questions.

Interactive use (TTY) is unaffected — the bug only manifests with piped or redirected stdin.

## The Fix

Bun's global `prompt()` function handles both interactive and piped multi-line input correctly:

```typescript
const a1 = prompt("Q1:");  // works
const a2 = prompt("Q2:");  // works
const a3 = prompt("Q3:");  // works
```

```bash
printf "hello\nworld\nfoo\n" | bun run script.ts
# Q1: Got: hello
# Q2: Got: world
# Q3: Got: foo
```

## Trade-offs

`prompt()` writes to stdout, not stderr. If your script uses stdout for data output (e.g., printing a rendered template), prompt messages will interleave. For scripts where prompting and data output happen in separate phases (generate first, then prompt), this is fine. For interleaved prompting and output, you'd need a different approach.

## When This Matters

Any Bun script that asks multiple sequential questions — CLI tools, post-processing commands, interactive setup wizards. If you only ask one question, readline works fine.

Discovered while building an exercise rating CLI that prompts for 4–5 ratings in sequence.
