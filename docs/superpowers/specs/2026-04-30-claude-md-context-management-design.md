**Date:** 2026-04-30
**Status:** Approved

## Context

Long sessions accumulate tokens. Past ~200K, response quality degrades and model limits loom. No rule currently prompts Claude to alert the user proactively.

## Decision

Add a `## Context Management` section to the global CLAUDE.md (`C:\users\bentego_admin\.claude\CLAUDE.md`). Claude prepends a blockquote warning to every response once the 200K threshold is crossed. Non-blocking: work continues after the notice. Resets when the user runs `/compact` or `/clear`.

## Design Details

| Property | Value |
|---|---|
| Threshold | 200 000 tokens |
| Placement | Top of every response (prepended) |
| Frequency | Every response while above threshold |
| Blocking | No — Claude continues current task |
| Reset condition | User runs `/compact` or `/clear` |

## Rule Text

> **Context limit approaching** (>200K tokens). Run `/compact` to compress this session and continue, or `/clear` to start fresh.

## Location in CLAUDE.md

Inserted between `## Behavioral Guidelines` and `## Maintenance Obligations` as a standalone `## Context Management` section.
