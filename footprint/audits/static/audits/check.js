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
    document.title = page.title;
    main.focus();
  } catch {
    submit.disabled = false;
    status.hidden = true;
    error.hidden = false;
  }
});

window.addEventListener("popstate", () => window.location.reload());
