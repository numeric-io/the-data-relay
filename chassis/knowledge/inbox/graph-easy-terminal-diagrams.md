---
type: draft
description: Installing and using graph-easy for ASCII/Unicode diagrams in the terminal — the cpanm gotchas on macOS and useful input format options.
tags:
  - inbox
maps:
links:
created_at: 2026-02-12
---

## graph-easy for terminal diagrams

[graph-easy](https://metacpan.org/dist/Graph-Easy) is a Perl tool that converts a simple text-based graph description into ASCII or Unicode box-and-arrow diagrams. Useful for rendering relationship graphs directly in the terminal without a browser or GUI.

### Installation on macOS

graph-easy is **not** in Homebrew. It's a CPAN module installed via `cpanm`:

```bash
brew install cpanminus
cpanm Graph::Easy
```

This installs the `graph-easy` binary to `~/perl5/bin/`. Two things are needed for it to work:

1. **Add `~/perl5/bin` to PATH** — otherwise the binary isn't found.
2. **Set `PERL5LIB`** — the system Perl on macOS doesn't search `~/perl5/lib/perl5` by default. Without this, `graph-easy` fails with `Can't locate Graph/Easy.pm in @INC`. Fix:

```bash
export PERL5LIB="$HOME/perl5/lib/perl5${PERL5LIB:+:$PERL5LIB}"
```

### Input format

The basic format is one edge per line:

```
[ Node A ] -> [ Node B ]
[ Node B ] -> [ Node C ]
```

#### Useful directives

- **Top-down layout:** `graph { flow: south; }` — renders the graph vertically instead of left-to-right. Much better for hierarchies and narrow terminals.
- **Multi-line labels:** Use `\n` inside node names: `[ mission\nBuild the thing ]` renders as two lines inside the box.
- **Output format:** `--as=boxart` produces Unicode box-drawing characters (nicer than default ASCII).

#### Color

Node attributes like `{ color: yellow; }` and `{ border-color: cyan; }` exist in the format spec but **do not produce ANSI colors in terminal output**. Colors only work for HTML/SVG export. For terminal color, post-process the output with ANSI escape codes.

### References

- [Graph::Easy on CPAN](https://metacpan.org/dist/Graph-Easy)
- [Graph-Easy GitHub](https://github.com/ironcamel/Graph-Easy)
- [Graph::Easy manual](http://bloodgate.com/perl/graph/manual/)
