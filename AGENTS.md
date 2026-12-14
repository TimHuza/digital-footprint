# Digital Footprint Check

Start with [the final product plan](docs/Plan.md) for current requirements and use [the implementation plan](docs/Implementation-Plan.md) for architecture and milestones. Use the [v1 plan](docs/plan/v1-PLAN.md) or [v2 draft](docs/plan/v2-PLAN.md) for historical context or when a task explicitly targets that version. Check the current files before assuming planned components or commands already exist.

## Approval before changes

Always ask the user for explicit approval before implementing anything or creating, modifying, or deleting project files, configuration, or data. Describe the proposed changes and wait for the user's approval before starting. This applies even when the user initially asks for the change. Ask again if the proposed work expands beyond the approved scope.

Read-only investigation, planning, and review can proceed while approval is pending. For delegated work, the main agent obtains approval and communicates the approved scope. A subagent without that confirmation must remain read-only and ask the main agent to obtain it.

## Project requirements

- The final product plan targets a local Django and PostgreSQL app for a personal privacy audit. Users sign in to their own accounts and land on a dashboard with two tabs in the left sidebar. **Check** contains the audit form and **Run check**. **Reports** lists all reports saved to the signed-in account. Each entry shows its name, short description, and check date and opens the full report.
- Users can choose their display name and report names freely. Duplicate names are allowed. Each account has one unique username. The audit form has a separate username field. Account passwords must have at least 8 characters. Special characters are allowed and optional. Different accounts can use the same password.
- Keep successful results visible when another provider fails. Scope saved reports, profile decisions, and comparisons to the signed-in account. Compare findings against the last successful check for the relevant source and preserve saved profile decisions across reports.
- Keep the optional password and its result out of Django requests, logs, and saved history. The browser sends only the five-character hash prefix to Pwned Passwords and matches the suffix locally.
- Django controls which checks can run. Send Ollama only the sanitized report summaries it needs and keep the audit usable when Ollama is unavailable.

## Skills and agents

Use the skill that matches the task. When the user asks for delegation, use the matching agent and give it a specific question or a defined set of files to own.

| Task | Skill | Agent |
| --- | --- | --- |
| Diagnose unexpected behavior | `$debug-issue` | `debugger` |
| Implement a feature or refactor | `$implement-change` | `programmer` |
| Design a feature or plan a milestone | `$plan-work` | `planner` |
| Review a diff or implementation | `$review-changes` | `code-reviewer` |

## Verification

Use fictional identities and mocked provider responses for repeatable checks. Use the commands defined by the project once they exist. For app changes, verify the normal user flow and any affected failure or follow-up behavior. Report what you ran and what you could only inspect.
