# Digital Footprint Check v2

The IT Step demo uses free services and runs locally with Django and PostgreSQL. Users sign in to their own accounts and land on a dashboard with two tabs in the left sidebar.

## Accounts and dashboard

- Users can choose any display name. Multiple accounts can use the same display name. Each account has one username, and each username can belong to only one account.
- Account passwords must be at least 8 characters. Special characters are allowed and optional. Different accounts can use the same password.
- **Check** contains the audit form, which asks for a **username**, **email**, and an **optional password**. The username to check is a separate field from the account username. One click on **Run check** runs the lookups and shows the report on the dashboard.
- **Reports** lists every report saved to the signed-in account. Each entry shows the report name, a short description, and the date the check ran. Selecting an entry opens the full report. Users can choose report names freely, and duplicate report names are allowed.
- Saved reports, profile decisions, and comparisons with previous checks are private to each account.

## How the email check works

Use **XposedOrNot** for the automatic email check. Its free API supports personal, low-volume use without an account or API key. Django sends the email over HTTPS and shows the breach names, dates or years, and exposed data types the service provides. The published free limit is 25 checks per hour and 100 per day per IP address. [XposedOrNot API documentation](https://xposedornot.com/api_doc)

- If the service finds nothing, show **No breaches found by XposedOrNot**. If the service times out or reaches its limit, show **Email check unavailable** and keep the other results visible.
- Tell the user next to the email field that the address is sent to XposedOrNot. Save the result in the report so a later successful check can highlight newly found breaches. Keep failed checks from replacing the last successful result.

## Which local model does what

| Local model | Job |
|---|---|
| **`qwen3.5:4b`** | After **Run check**, requests one approved audit. Django validates that request and starts the username and email lookups. If the model is slow or unavailable, Django starts them directly. [Model on Ollama](https://ollama.com/library/qwen3.5:4b) |
| **Cisco Foundation-Sec 1.1 8B Instruct** | Reads a short summary of the results and prioritizes practical next steps, such as reviewing an unfamiliar profile or changing a reused password. Django shows built-in advice if the model is unavailable. [Model on Hugging Face](https://huggingface.co/fdtn-ai/Foundation-Sec-1.1-8B-Instruct-Q4_K_M-GGUF) |

Use `qwen3.5:4b` and the **Q4_K_M** Cisco model in Ollama. Load one model at a time on your PC. Neither model receives the username, email, password, or profile links. The models help run and explain the audit. Sherlock, WhatsMyName, and XposedOrNot supply the findings.

### Worked example

These are fictional results. The user enters `user123` and `user123@gmail.com`, leaves the password blank, and clicks **Run check**.

1. **Qwen asks Django to start the audit.** Django sends `user123` to Sherlock and WhatsMyName and sends `user123@gmail.com` to XposedOrNot.
2. **The lookup tools return the findings.** Sherlock finds GitHub and GitLab profiles, and WhatsMyName finds the same GitLab profile. Django shows two profile links and credits both sources for GitLab. XposedOrNot reports two breaches for the email address.

   | Fictional breach | What happened |
   |---|---|
   | **Example Shop, 2025** | An online store reported a breach involving email addresses and passwords. |
   | **Example Forum, 2024** | A discussion forum reported a breach involving email addresses and usernames. |

3. **Cisco Foundation-Sec 8B explains the results.** Django gives Cisco the profile count, breach years, and reported data types. The report could show this advice alongside the findings:

   > Review the two profile links and mark which ones are yours. For the 2025 shop breach, change the password you used there if you still use it, and change it anywhere else you reused it. For the 2024 forum breach, watch for suspicious messages that use your username to seem familiar.

## What the user sees

1. **Profile leads.** Sherlock and WhatsMyName run in parallel with the email check. The report shows each profile link once and lists which sources found it. The user can mark a profile **Mine**, **Not mine**, or **Undecided**, and the app remembers that choice.
2. **Email breaches.** The report shows what XposedOrNot found and highlights breaches that appeared since the last successful check for that email.
3. **Optional password result.** The same click starts the password check if the field was filled in. The browser sends only the first five characters of the password hash to the free Pwned Passwords service and matches the rest locally. The result appears on the report page for that visit and stays out of saved history. [Pwned Passwords API](https://haveibeenpwned.com/API/v3#PwnedPasswords)
4. **Next steps and saved reports.** The user sees suggested actions and can reopen past checks from **Reports**.

## What to verify before the demo

- Test the email check with a safe sample address, then test a match, no match, and a provider failure using sample responses. Verify that the report distinguishes all three.
- Test both models locally, including how long Cisco takes to load on your PC. Run the audit with Ollama stopped and confirm it still produces a report.
- Run two fictional reports offline. The second must keep the saved profile decision and highlight one new profile and one new breach.
- Sign in with two fictional accounts and check that each can open only its own reports and that each account has its own profile decisions and comparison results.

See the [implementation plan](Implementation-Plan.md) for the stack, build order, and acceptance checks.
