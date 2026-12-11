(function () {
  "use strict";

  const form = document.getElementById("login-form");
  const errorBox = document.getElementById("login-error");
  const button = document.getElementById("login-button");
  if (!form || !button) return;

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    window.App.hide(errorBox);

    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    window.App.setBusy(button, true, "Connexion…");
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("username").value.trim(),
          password: document.getElementById("password").value,
        }),
      });
      const payload = await response.json().catch(function () {
        return null;
      });
      if (!response.ok) {
        let message = "Connexion impossible";
        if (payload && typeof payload.detail === "string") message = payload.detail;
        throw new Error(message);
      }
      window.location.href = "/";
    } catch (error) {
      window.App.showError(errorBox, error.message);
      window.App.setBusy(button, false);
    }
  });
})();
