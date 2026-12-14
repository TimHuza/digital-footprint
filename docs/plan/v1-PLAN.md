# Digital Footprint Check

## What the project does

Digital Footprint Check is a free personal privacy audit app for an IT Step project. It helps you find public profiles that use your username, keep a record of known email breaches, and see what has changed since your last check.

The app uses Django, HTML, and CSS. PostgreSQL saves your reports and profile decisions. The first version runs on your computer and uses free tools.

## What the user enters

| Input | What it does |
|---|---|
| **Username** | Sherlock and WhatsMyName look for public profiles that use this name. |
| **Email address** | The app uses it to group the breach results you record. You check the address yourself on Have I Been Pwned. |
| **Password (optional)** | On a separate page, choose **Check password** to see how many times a password appears in the Pwned Passwords dataset. |

Use your own details. The app starts checking after you click **Run check** or **Check password**.

## What happens after Run check

1. The app checks that the username and email are entered correctly, then opens a report while the checks are running.
2. Sherlock and WhatsMyName look for profile links at the same time. The report updates as each finishes. If one source fails, you can still see the other source’s results.
3. For your email, the report offers a link to the free Have I Been Pwned search. Check your email there, then return and add any breach names you found. You can also record that you checked and found none, or leave the email section as **Not checked**. The app labels saved findings **Entered by you**. [Have I Been Pwned](https://haveibeenpwned.com/)
4. The report shows the profile leads, any breach findings you entered, and practical next steps. You can reopen it from **History**.

The separate password checker changes the password into a code in your browser. It sends only the first five characters of that code to Pwned Passwords and checks for a match in the browser. The password and its result stay out of saved reports and model requests. [Pwned Passwords](https://haveibeenpwned.com/Passwords)

## How the report and follow-up work

- **Profile leads.** The report shows each link once and lists the sources that found it. A matching username is a lead. Open the link and decide whether to mark it **Mine**, **Not mine**, or **Undecided**.
- **Breach findings.** The report shows what you recorded from HIBP, including any exposed data types you chose to add. It distinguishes an unchecked email from a completed review where you recorded no breaches.
- **Follow-up checks.** The app remembers profile decisions. It compares each username source with its last successful check and compares recorded breaches with the last completed email review. It highlights a new profile or a breach you have newly recorded. Your first report gives the app a starting point for later comparisons.
- **History.** You can reopen saved reports or clear your saved checks and decisions.

## Which AI model the app uses

**Qwen3.5 4B** is the model for the first version. It runs locally through Ollama. After you click **Run check**, Qwen can request the approved username checks. Django runs the checks and manages the results. Qwen then uses basic report details, such as finding counts and exposure types, to put suggested actions in a useful order.

Qwen receives no raw usernames, email addresses, passwords, or profile links. If it is unavailable, Django still runs the checks and the report shows built-in advice. A single model is enough for the first version.

## What to show at IT Step

Use two fictional reports so the demo can run offline:

1. Run the first sample and mark one profile **Mine**.
2. Run the follow-up. Show that the app kept your decision and highlighted one new profile and one newly recorded breach.
3. Explain what you would do next. For example, review an unfamiliar profile or change a reused password after recording a breach that involved passwords.
