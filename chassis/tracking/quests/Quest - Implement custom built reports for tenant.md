---
type: quest
description: Implement one-off, custom reports required by a specific FDP tenant.
status: done
project:
operation: "[[Operation Steward - overall platform investments|Operation Steward]]"
tags:
  - quest
created_at: 2026-02-08
---

Implement one-off, custom reports required by a specific FDP tenant. Done when all requested reports are built, tested, and available for execution.

- [x] fix invoice amounts calculation in BBR
- [x] fix money handling in all reports (naively, just need to /100)
- [x] implement invoice import report
	- [x] OK to use invoice ID right off the root rather than getting actual invoice_number
- [x] implement balance summary report
	- [x] for revenue breakdown, just group by sku
	- [x] wait on alec to completely confirm desired accounts
- [x] update total credits on revenue JE
- [ ] investigate discrepancies between BBR and revenue waterfall
