# Digital Footprint Check v2 Implementation Plan

## Application and stack

- Build **one local web application** for the IT Step demo. Use one Django project with one internal app, `audits`, for the dashboard, audit form, provider integrations, saved reports, and profile decisions.
- Use **Python 3.12** with **Django 5.2 LTS** for the backend, **HTML** with Django templates and **CSS** for the interface, and **vanilla JavaScript** for form submission, the loading state, and the browser-only password check. [Django 5.2 release notes](https://docs.djangoproject.com/en/5.2/releases/5.2/)
- Use **PostgreSQL 17** with Psycopg 3 for persistence. Run Django and Ollama directly on Windows and PostgreSQL through Docker Compose. Bind local services to loopback. The first release requires no frontend build, separate API service, or background worker.

## Accounts and dashboard

- Use Django authentication and password hashing for local accounts. Enforce one unique username per account with a database constraint. Store the display name separately and allow duplicate display names. Require account passwords of at least 8 characters, allow special characters without requiring them, and allow different accounts to use the same password.
- Require sign-in for the dashboard, checks, saved reports, and profile decisions. After sign-in, open the dashboard with **Check** and **Reports** in the left sidebar. **Check** contains the audit form and **Run check**. Keep the username to check separate from the account username.
- Associate each report with the signed-in account. Store its user-chosen name, short description, and check timestamp, and allow duplicate report names. **Reports** lists all reports owned by the account and shows their name, short description, and check date. Use the report ID to open the full report and enforce ownership for direct requests as well as listing.

## Audit flow and data

- **Run check** validates the username and email and shows a loading state. Django runs Sherlock, WhatsMyName, and XposedOrNot concurrently, with a deadline for each. Once the checks settle, Django saves the report and returns its rendered content and the URL for reopening it from **Reports**. JavaScript displays the report in the same document. A provider failure leaves the other results visible.
- Give each provider a shared result format with a status and normalized findings. Use Sherlock’s structured CLI output, a pinned WhatsMyName site dataset, and XposedOrNot’s breach analytics endpoint for breach names, dates or years, and exposed data types. Attribute the email results to XposedOrNot, and say beside the email field that the provider receives the address. Distinguish an explicit no-match response from a timeout, rate limit, or invalid response. [Sherlock CLI](https://sherlockproject.xyz/usage) · [WhatsMyName dataset](https://github.com/WebBreacher/WhatsMyName) · [XposedOrNot API](https://xposedornot.com/api_doc)
- Save each report, its provider outcomes, and their findings in PostgreSQL. Merge matching profile URLs while preserving source attribution. Key **Mine**, **Not mine**, and **Undecided** decisions by account, checked username, and canonical profile URL. Within each account, compare profiles for the checked username per source and breaches per email against the last successful result. The first successful result establishes the baseline, even if it contains zero findings. A failed check leaves the previous baseline in place.
- On the same click, check the optional password in the browser. Hash it locally, send only the five-character SHA-1 prefix directly to Pwned Passwords, and match the suffix locally. Keep the password input outside the Django form payload and hold the result only in browser memory for the current report view. Reloading or reopening the report shows only the saved results. [Pwned Passwords API](https://haveibeenpwned.com/api/v3#PwnedPasswords)
- Add the two local Ollama models after the core report works. `qwen3.5:4b` can return one approved audit request after the user clicks **Run check**. Django validates it and runs the same fixed provider set directly if the model fails. Cisco Foundation-Sec 1.1 8B in Q4_K_M ranks predefined advice using only finding counts and approved exposure categories. Run the models sequentially with deadlines and fall back to built-in advice. [Ollama API](https://docs.ollama.com/api/generate)

## Build order and acceptance checks

| Milestone | Acceptance check |
| --- | --- |
| **1. Local setup, accounts, and offline reports** | Start Django and PostgreSQL, apply migrations, and sign in with two fictional accounts. Verify that duplicate usernames are rejected, duplicate display names and passwords work, and passwords under 8 characters are rejected. Run two offline audits under one account. The second report preserves a profile decision and highlights one new profile and one new breach. Both reports show their name, short description, and check date in **Reports** and reopen from there. Check that duplicate report names work and that the other account cannot view those reports by direct URL or inherit their profile decisions or comparison baselines. |
| **2. Live providers** | Verify match, no match, timeout, rate-limit, and malformed-response cases using fixtures. Run a live smoke test with an address and username approved for testing. Confirm that one failed provider leaves successful results visible and preserves its previous baseline. |
| **3. Browser password check** | Verify skipped, matched, unmatched, and unavailable states. Inspect browser requests, Django logs, and stored data to confirm that the password, full hash, and result stay out of Django and history. Reload the report and confirm the password result is gone. |
| **4. Ollama and demo** | Measure both models on the demo PC, including the Cisco model’s cold start. Stop Ollama and confirm the audit still completes with built-in advice. Rehearse the full demo using fictional fixtures in a separate local demo database. |

## Product requirements

See the [final product plan](Plan.md) for the audit requirements and model choices.
