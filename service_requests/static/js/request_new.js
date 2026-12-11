(function () {
  "use strict";

  const form = document.getElementById("request-form");
  const errorBox = document.getElementById("request-error");
  const button = document.getElementById("request-submit");
  if (!form || !button) return;

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    window.App.hide(errorBox);

    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    const payload = {
      title: document.getElementById("title").value.trim(),
      type: document.getElementById("type").value,
      description: document.getElementById("description").value.trim(),
    };

    window.App.setBusy(button, true, "Envoi…");
    try {
      const created = await window.App.api("/api/requests", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      window.location.href = "/requests/" + encodeURIComponent(created.id);
    } catch (error) {
      window.App.showError(errorBox, error.message);
      window.App.setBusy(button, false);
    }
  });
})();
