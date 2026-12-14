---
name: review-changes
description: Review Digital Footprint Check code or a proposed diff for actionable defects, privacy regressions, or missing coverage of changed behavior.
---

# Review changes

Follow the approval rule in AGENTS.md. Obtain explicit user approval before implementing or making any changes.

- Establish the review base and trace affected behavior through callers and storage. Review the supplied files or implementation directly if a diff is unavailable.
- For audit changes, check the affected privacy boundaries and whether provider failures can erase successful history, hide partial results, or appear as clean checks. For data changes, consider existing reports and retries.
- Report only actionable issues with a file and line, triggering conditions, and user impact. Distinguish verified findings from coverage gaps. Keep review requests read-only.
