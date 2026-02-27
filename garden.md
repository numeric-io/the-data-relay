---
type: garden
description: Half-baked ideas and stray thoughts — not yet formed enough for their own note.
tags:
  - garden
  - ideas
---
## 🧠 ideas & thoughts

- **Reflect-at-breakpoints vs proactive-skill-prompting.** The current CLAUDE.md has two overlapping instructions: "proactively use relay skills" (look for opportunities to invoke `/relay-comment`, `/relay-snippet`, etc. independently during work) and "reflect at completion points" (invoke `/relay-reflect` at natural breakpoints). If `/relay-reflect` proves effective, the proactive prompting may be redundant — or even counterproductive, since mid-work skill invocations interrupt flow while reflection at breakpoints is natural. The experiment: lean on `/relay-reflect` for a few sessions and see if the proactive prompting adds anything beyond what reflection catches. If not, simplify the instructions to just the reflect pattern. The upside of consolidation: fewer rules, clearer signal about when to extract insights, and March controls the timing rather than Claude guessing.

- **Domain bootstrap script.** After bootstrapping the Atelier manually, the steps are mechanical enough to automate: `just new-domain <name> <path> <prefix>` that creates directories, copies chassis templates, generates skeleton flat files with correct frontmatter, stubs CLAUDE.md/organization.md/README.md, registers in `domains.json`, and creates the audit log. Not urgent with only 2 domains and a third deferred, but if the count reaches 4+ the manual process won't scale. Could live in the dotfiles Justfile alongside `install-claude`.

- **Monotonic counter as broadcast signal in Preact/React.** Parent increments a number, children derive boolean state from parity (`signal % 2 === 1`). Avoids lifting N individual states to the parent or introducing context. Used in FDP dashboard for collapse-all: `collapseAllSignal` is a counter, each `DomainGroup` responds via `useEffect` and sets its own `collapsed` state from the signal's parity. Could generalize to any "toggle all" or "reset all" pattern where the parent doesn't need to know each child's current state — it just broadcasts intent.

- **Relay scripts as implicit integration tests.** Building external consumers of the flat files (like `relay-status.sh`) dogfoods the hierarchy conventions. If parsing is painful or links are unreliable, that's a signal the format needs work. The first script already caught asymmetric cross-linking — a form of data integrity issue that only surfaces when you try to read the graph programmatically.

- **Vault-per-pursuit vs vault-per-role as an organizing axis.** March chose "one vault per niche" (data relay, art studies, game dev) but there's an alternative axis: one vault per Claude collaboration role (implementation partner, knowledge organizer, brainstorming collaborator). The pursuit axis won — but if game dev wants both implementation partnering *and* narrative brainstorming, the role axis resurfaces. The two axes might not conflict if roles are scoped within a vault rather than being the vault's organizing principle.

- **Auto-detection of domain vaults by walking up directories.** Could `/domain` auto-detect vaults from subdirectories? If you're in a nested repo inside a vault, or a subdirectory without its own CLAUDE.md, the `type: domain` frontmatter might not be at the cwd. Walking up the directory tree to find the nearest `type: domain` CLAUDE.md could make detection more robust. Not urgent — current setup works because Claude Code reads project CLAUDE.md from the repo root — but worth revisiting if vault-internal repos become common.

- **`settings.json` portability problem.** `~/.claude/settings.json` mixes machine-specific config (`enabledPlugins` — which LSP plugins are installed varies per machine) with portable config (`hooks` — same hooks should run everywhere). Can't symlink the whole file into dotfiles without carrying machine-specific state. Possible approaches: (1) merge script at install time that composites a base settings file with machine-local overrides, (2) composable settings files if Claude Code ever supports `settings.d/`-style includes, (3) just accept the duplication and manually keep hooks in sync across machines. Not urgent while there's only one machine, but becomes real when the gigabox enters the picture.

- **Statusline as a live domain dashboard via PPID state files.** Any skill can write `~/.claude/state/<key>-$PPID` and the statusline reads it. Quest display was the first use, but the pattern is general. Candidates: pending inbox count, active project name, session cost threshold warnings, time-in-session, last skill invoked. The statusline stops being static labels and becomes a live read-head over session state.

- **Weighted random + SM-2 as a general-purpose practice engine.** The atelier regiment script's structure — configurable level distribution, typed event log, post-session rating, SR interval updates with graduation — isn't art-specific. Any skill domain with a pool of discrete practice items could reuse the same bones: language vocabulary, music scales/etudes, coding kata, math problem sets. The distribution shapes the difficulty curve, the SR layer handles reinforcement, and the event log provides the analytics substrate. If a second use case surfaces, worth extracting the core (sampling, SR computation, event logging, frontmatter state management) into a reusable module.

## 🌿 sprouts

Ideas that are gaining shape. A few sentences, a captured pattern, a clearer direction.

- **The work hierarchy is a time-horizon stack.** Missions (years) → operations (months) → projects (weeks) → quests (sessions). Write frequency increases as you go down — missions are near-immutable, quests churn every few sessions. Read frequency is roughly uniform across levels, but at different cadences. Implication: tooling investment should follow write frequency. Quests need the most skill support (high churn), missions need the least (high stability). This also explains why quests were the biggest gap — they're the highest-churn level and had zero write-path tooling.


## 🧵 threads

Connections emerging between ideas

- ...

## 🔗 offshoots

if something here grows into its own note:

- ...


## 🪴 compost

old ideas discards

-  ...
