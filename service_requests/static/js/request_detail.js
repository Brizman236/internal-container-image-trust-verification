(function () {
  "use strict";

  const container = document.getElementById("request-detail");
  const errorBox = document.getElementById("detail-error");
  const actions = document.getElementById("status-actions");
  if (!container || !actions) return;

  const requestId = container.dataset.requestId;

  function render(data) {
    document.title = data.title + " · Services administratifs";
    document.getElementById("detail-title").textContent = data.title;
    document.getElementById("detail-subtitle").textContent = "Demande " + data.type_label;
    document.getElementById("detail-type").textContent = data.type_label;
    document.getElementById("detail-created").textContent = window.App.formatDate(data.created_at);
    document.getElementById("detail-updated").textContent = window.App.formatDate(data.updated_at);
    document.getElementById("detail-description").textContent = data.description;

    const statusCell = document.getElementById("detail-status");
    statusCell.replaceChildren(window.App.statusBadge(data.status, data.status_label));

    actions.replaceChildren();
    if (!data.allowed_transitions.length) {
      actions.appendChild(
        window.App.text("p", "Cette demande est dans un état terminal.", "muted")
      );
      return;
    }

    data.allowed_transitions.forEach(function (transition) {
      const button = window.App.text("button", transition.label, "btn btn-secondary");
      button.type = "button";
      button.addEventListener("click", async function () {
        window.App.hide(errorBox);
        window.App.setBusy(button, true, "Mise à jour…");
        try {
          await window.App.api(
            "/api/requests/" + encodeURIComponent(requestId) + "/status",
            { method: "PATCH", body: JSON.stringify({ status: transition.value }) }
          );
          await load();
        } catch (error) {
          window.App.showError(errorBox, error.message);
          window.App.setBusy(button, false);
        }
      });
      actions.appendChild(button);
    });
  }

  async function load() {
    try {
      const data = await window.App.api("/api/requests/" + encodeURIComponent(requestId));
      render(data);
    } catch (error) {
      window.App.showError(errorBox, error.message);
    }
  }

  load();
})();
