---
type: quest
description: Migrate flat tracking files to directory-based notes and rationalize directory structure across all domains.
status: done
project: "[[Project Relay - Data Relay infrastructure and workflows|Project Relay]]"
operation:
tags:
  - quest
created_at: 2026-02-21
---

Refactor the Data Relay (and the domain framework generally) to replace flat tracking files with directory-based tracking — each entry becomes its own note inside a corresponding directory. Also rationalizes the overall directory structure into `chassis/`, `local/`, `periodics/`, `meta/`, `skills/`, `logs/`. Done when the migration is complete across both the Data Relay and the Atelier, the domain chassis templates are updated, and skills that read/write these types are adapted to the new structure.

See [[vault-directory-restructuring-and-flat-file-migration]] for the full design doc.
