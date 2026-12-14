---
name: debug-issue
description: Diagnose an observed failure, flaky check, traceback, or unexpected report in Digital Footprint Check.
---

# Debug issue

Follow the approval rule in AGENTS.md. Obtain explicit user approval before implementing or making any changes.

- Turn the symptom into an expected result and a reproducible case. Record the command, input shape, and first observable failure. If reproduction is blocked, record the missing prerequisite and trace the likely path in code.
- For report discrepancies, trace the boundary that first diverges: form validation, provider response, normalization, saved state, or rendering. Swap in a controlled provider response to distinguish provider failure from local handling.
- If asked to fix the issue, use the smallest change that addresses the demonstrated cause. Rerun the original case and any adjacent failure state the change could affect. Report evidence and remaining uncertainty.
