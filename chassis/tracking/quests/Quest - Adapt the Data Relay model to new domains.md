---
type: quest
description: Extend the vault chassis to non-technical pursuits, starting with an art studies vault.
status: done
project: "[[Project Relay - Data Relay infrastructure and workflows|Project Relay]]"
operation:
tags:
  - quest
created_at: 2026-02-12
---

Extend the vault chassis to non-technical pursuits, starting with an art studies vault. Includes building the `/domain` skill for multi-vault context switching, slimming the global CLAUDE.md, and standing up the first non-technical vault. Done when the art vault is operational with its own skills, templates, and CLAUDE.md. See [[multi-vault-feasibility]] for the full design doc.

- [x] implement /domain skill and session hook
- [x] refactor existing skills into chassis skills (in dotfiles) and relay specific skills
	- [x] handle active domain resolution (vault path passed as argument from session context)
	- [x] Update relevant CLAUDE.md instructions
- [x] implement atelier domain
	- [x] define expected chassis directories, files
	- [x] copy over expected chassis file templates
