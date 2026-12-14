---
name: implement-change
description: Implement an agreed Digital Footprint Check feature, refactor, or integration through the app's normal entry points.
---

# Implement change

Follow the approval rule in AGENTS.md. Obtain explicit user approval before implementing or making any changes.

- Identify the acceptance criteria, owning entry point, and any existing records or callers affected. Follow the patterns in code that actually exists. When starting a planned component, implement a small end-to-end slice with replaceable provider boundaries.
- For persistent changes, account for existing report data and retries. Keep migrations with the model change when the schema changes. At external provider boundaries, preserve a meaningful distinction between a successful empty result and an unavailable check.
- Verify via the normal entry point and use existing checks where applicable. Add focused regression coverage when current checks miss a behavior the change could break.
