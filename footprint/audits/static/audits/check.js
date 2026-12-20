const initialReportEntries = 5;
const reportBatchSize = 10;

function updateReportList(entries, visibleCount, more, less) {
  entries.forEach((entry, index) => { entry.hidden = index >= visibleCount; });
  more.hidden = visibleCount >= entries.length;
  less.hidden = visibleCount <= initialReportEntries;
}

function limitReportLists() {
  for (const button of document.querySelectorAll("[data-show-more]")) {
    const list = document.getElementById(button.getAttribute("aria-controls"));
    const less = button.closest("[data-report-list]").querySelector("[data-show-less]");
    updateReportList(Array.from(list.children), initialReportEntries, button, less);
  }
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-show-more], [data-show-less]");
  if (!button || button.hidden) return;

  const section = button.closest("[data-report-list]");
  const more = section.querySelector("[data-show-more]");
  const less = section.querySelector("[data-show-less]");
  const list = document.getElementById(button.getAttribute("aria-controls"));
  const entries = Array.from(list.children);
  const visibleCount = entries.filter((entry) => !entry.hidden).length;

  if (button === more) {
    updateReportList(entries, visibleCount + reportBatchSize, more, less);
    const firstRevealed = entries[visibleCount];
    firstRevealed.tabIndex = -1;
    firstRevealed.focus();
  } else {
    // Undo only the last batch, even if it contained fewer than ten entries.
    const expandedCount = visibleCount - initialReportEntries;
    const lastBatchSize = expandedCount % reportBatchSize || reportBatchSize;
    updateReportList(entries, visibleCount - lastBatchSize, more, less);
    if (less.hidden) more.focus();
  }
});

limitReportLists();

document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!form.matches("[data-audit-form]")) return;

  event.preventDefault();
  const submit = form.querySelector("button[type=submit]");
  const status = form.querySelector("[role=status]");
  const error = form.querySelector("[role=alert]");
  submit.disabled = true;
  status.hidden = false;
  error.hidden = true;

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      mode: "same-origin",
    });
    if (!response.ok) throw new Error("Unable to load the check result");

    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    const main = page.querySelector("main");
    const sidebar = page.querySelector(".sidebar");
    if (!main || !sidebar) {
      window.location.assign(response.url);
      return;
    }

    history.pushState(null, "", response.url);
    document.querySelector("main").replaceWith(main);
    document.querySelector(".sidebar").replaceWith(sidebar);
    limitReportLists();
    document.title = page.title;
    main.focus();
  } catch {
    submit.disabled = false;
    status.hidden = true;
    error.hidden = false;
  }
});

window.addEventListener("popstate", () => window.location.reload());
