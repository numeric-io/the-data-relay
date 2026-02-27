---
type: note
description: An exploration of Justfiles as a replacement for Makefile project task orchestration
tags:
  - experiment
  - inbox
maps:
links:
created_at: 2026-02-08
---

Makefiles have been the standard tool so far in my projects. I generally use them, though, for defining repeatable _tasks_ to run in a project; very rarely do I use them to generate actual compilation artifacts. Thus, I am interested in piloting Justfiles as a replacement, since their design intention is to be "Makefiles specifically for running tasks, not compiling."

I am using a Justfile here in the data relay and so far, I like it.