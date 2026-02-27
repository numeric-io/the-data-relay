---
type: codex
description: Using $PPID as a stable, lightweight identifier for a running Claude Code session — enables state sharing between tool invocations via mapping files.
tags:
  - codex
  - inbox
  - meta
sources:
  - "https://code.claude.com/docs/en/statusline"
  - "https://code.claude.com/docs/en/hooks"
related:
  - "[[claude code sessionstart hooks]]"
  - "[[claude code context domains]]"
created_at: 2026-02-14
---

## $PPID as a Claude Code Session Identifier

Claude Code spawns shell processes for three distinct purposes: hooks (SessionStart, etc.), status line commands, and Bash tool invocations. All three are direct children of the same Node.js process — the Claude Code instance running the session. This means `$PPID` (the parent process ID) is identical across all of them within a single session.

This makes `$PPID` a stable, zero-cost session identifier that requires no filesystem scanning, path encoding, or environment variable support.

### Why not other identifiers?

| Approach | Problem |
|----------|---------|
| `session_id` from stdin JSON | Only available in hooks and status line stdin — not exposed as an env var, so Bash tool invocations can't access it |
| Transcript file path | Requires encoding the cwd to find the project directory, then scanning for the freshest `.jsonl` file — fragile and slow |
| `$$` (current PID) | Different for every shell invocation — useless for cross-invocation state |
| Custom env var | Claude Code doesn't expose `CLAUDE_SESSION_ID` or similar (as of Feb 2026) |

`$PPID` is the only identifier that's (a) available in all three contexts, (b) stable for the session's lifetime, and (c) requires no computation.

### Verified behavior

Tested by comparing `$PPID` from a Bash tool invocation and from the status line script within the same session:

```bash
# From Bash tool:
echo $PPID  # → 92839

# From statusline-command.sh:
echo "$PPID" > /tmp/statusline-ppid.txt  # → 92839
```

Both return the PID of the Claude Code Node.js process.

### State sharing pattern

The primary use case: sharing session-scoped state between tool invocations via a mapping file keyed by `$PPID`.

```
~/.claude/state/
  quest-92839     ← session A's active quest
  quest-14205     ← session B's active quest
```

**Writer** (e.g., `/relay-focus` skill via Bash tool):

```bash
mkdir -p ~/.claude/state
echo "Quest: Implement statusline" > ~/.claude/state/quest-$PPID
```

**Reader** (e.g., statusline script):

```bash
quest_file="$HOME/.claude/state/quest-${PPID}"
if [ -f "$quest_file" ]; then
    quest="$(cat "$quest_file")"
fi
```

This handles multiple concurrent sessions naturally — each session writes and reads its own file, keyed by its own PID.

### Lifecycle and cleanup

- **Session start**: No state file exists. Readers see nothing (graceful absence).
- **During session**: State files are written on demand (e.g., when a quest is anchored).
- **Session end**: The Claude Code process exits. The PID becomes available for reuse by the OS.
- **Stale files**: Old `quest-*` files linger after sessions end. This is harmless — the PID will eventually be reused by an unrelated process, but no Claude Code component reads the file unless `$PPID` matches. Periodic cleanup (e.g., pruning files older than 24h) is optional.

### Limitations

- **PID reuse**: After a session ends, the OS may assign the same PID to a new Claude Code instance. That new session would see stale state from the old one. In practice this is rare and the impact is low (a stale quest name in the status line until the new session anchors its own quest).
- **Not durable**: `$PPID` changes every time Claude Code restarts. This is a feature, not a bug — session-scoped state *should* reset on restart. For persistent state across sessions, use a different key (e.g., project path).
- **Process tree assumption**: Assumes hooks, status line, and Bash tool invocations are all direct children of the Claude Code process. This held true in testing (Feb 2026, Claude Code v1.x) but could change if Claude Code introduces intermediate process layers.
