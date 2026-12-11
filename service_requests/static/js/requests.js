(function () {
  "use strict";

  const body = document.getElementById("requests-body");
  const errorBox = document.getElementById("requests-error");
  if (!body) return;

  function render(items) {
    body.replaceChildren();
    if (!items.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.className = "muted";
      cell.textContent = "Vous n'avez encore soumis aucune demande.";
      row.appendChild(cell);
      body.appendChild(row);
      return;
    }

    items.forEach(function (item) {
      const row = document.createElement("tr");

      const titleCell = document.createElement("td");
      const link = document.createElement("a");
      link.href = "/requests/" + encodeURIComponent(item.id);
      link.textContent = item.title;
      titleCell.appendChild(link);
      row.appendChild(titleCell);

      row.appendChild(window.App.text("td", item.type_label));
      row.appendChild(window.App.text("td", item.status_label, "badge badge-" + item.status));
      row.appendChild(window.App.text("td", window.App.formatDate(item.created_at)));

      const actionCell = document.createElement("td");
      const action = document.createElement("a");
      action.href = "/requests/" + encodeURIComponent(item.id);
      action.textContent = "Détails";
      actionCell.appendChild(action);
      row.appendChild(actionCell);

      body.appendChild(row);
    });
  }

  window.App.api("/api/requests")
    .then(function (data) {
      render(data.items || []);
    })
    .catch(function (error) {
      window.App.showError(errorBox, error.message);
    });
})();
