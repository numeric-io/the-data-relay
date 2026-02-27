---
type: codex
description: Reference for Claude Code SessionStart hooks — input/output protocol, configuration, and the bash-time vs Claude-time boundary.
tags:
  - codex
  - inbox
  - meta
sources:
  - "https://docs.anthropic.com/en/docs/claude-code/hooks"
related:
  - "[[claude code context domains]]"
created_at: 2026-02-13
---

## Claude Code SessionStart Hooks

Hooks are shell commands that Claude Code executes at lifecycle events. **SessionStart** hooks fire before Claude's first turn — they occupy the gap between "session launched" and "Claude responds." This makes them the mechanism for injecting dynamic context that Claude can't fetch itself (because it hasn't started yet).

### The bash-time vs Claude-time boundary

Claude Code's session lifecycle has two distinct phases:

- **Bash-time** — Hooks run. Shell commands execute, files can be read, environment can be inspected. Claude is not yet active. No skills, no reasoning, no tool use.
- **Claude-time** — Claude responds to the user's first message. Skills, tools, and reasoning are available. But the session context is already set.

This boundary matters because **skills cannot be invoked at bash-time.** A skill like `/domain` requires Claude's reasoning loop (read files, synthesize, present). If you need something to happen before Claude's first turn, it must be expressible as a shell command. The workaround: have a bash script do the file reading and output the result as `additionalContext`, achieving the same effect as a skill without needing Claude's participation.

### Configuration

Hooks are configured in `settings.json` (not a separate file) under the `hooks` key:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "bash ~/.claude/scripts/my-hook.sh",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

**Configuration locations** (in precedence order):

| Location | Scope |
|----------|-------|
| `~/.claude/settings.json` | Global — all projects |
| `.claude/settings.json` | Project — committable |
| `.claude/settings.local.json` | Project — gitignored |

### Input: what the hook receives

The hook receives JSON on **stdin** with session metadata:

```json
{
  "session_id": "abc123",
  "cwd": "/Users/march/projects/myapp",
  "transcript_path": "/Users/march/.claude/sessions/transcript.jsonl",
  "permission_mode": "default",
  "hook_event_name": "SessionStart",
  "source": "startup",
  "model": "claude-opus-4-6"
}
```

Key fields:
- **`cwd`** — The working directory where the session was launched. Use this to detect project context.
- **`source`** — One of `startup` (new session), `resume` (continued session), `clear` (after `/clear`), `compact` (after context compaction).

### Output: how to inject context

**Plain text to stdout** — added directly to Claude's context:

```bash
echo "Today's sprint focus: finish the CDC pipeline migration."
```

**JSON with `additionalContext`** — structured injection with control over visibility:

```json
{
  "suppressOutput": true,
  "hookSpecificOutput": {
    "hookEventName": "SessionStart",
    "additionalContext": "Content injected into Claude's context"
  }
}
```

- **`suppressOutput: true`** — Keeps the terminal clean. Context goes to Claude silently.
- **`additionalContext`** — String content that Claude sees as part of its session context.

### Matchers

The optional `matcher` field filters which startup types trigger the hook:

| Matcher | When it fires |
|---------|--------------|
| `startup` | New session |
| `resume` | Resumed session (`--resume`, `--continue`, `/resume`) |
| `clear` | After `/clear` command |
| `compact` | After auto or manual context compaction |

Omit `matcher` entirely to fire on all four types.

### Practical example: auto-loading domain context

The Data Relay uses a SessionStart hook (`load-domain.sh`) to inject domain orientation files before Claude's first turn. The script:

1. Reads `cwd` from stdin JSON.
2. Checks if `$cwd/CLAUDE.md` has `type: domain` frontmatter.
3. If yes, matches against `~/.claude/domains.json` to find the domain.
4. If no match, falls back to the default domain (`data-relay`).
5. Reads the domain's CLAUDE.md (if not already inside the vault) and orientation files.
6. Outputs everything as `additionalContext` with `suppressOutput: true`.

This replaces a manual `/domain` skill invocation that was structurally impossible to automate — skills require Claude-time, but domain context needs to be present at bash-time.
