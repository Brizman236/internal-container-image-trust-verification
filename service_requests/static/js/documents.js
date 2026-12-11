(function () {
  "use strict";

  const body = document.getElementById("documents-body");
  const errorBox = document.getElementById("documents-error");
  const form = document.getElementById("upload-form");
  const uploadError = document.getElementById("upload-error");
  const uploadSuccess = document.getElementById("upload-success");
  const button = document.getElementById("upload-button");
  if (!body || !form || !button) return;

  function render(items) {
    body.replaceChildren();
    if (!items.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 5;
      cell.className = "muted";
      cell.textContent = "Aucun document déposé.";
      row.appendChild(cell);
      body.appendChild(row);
      return;
    }

    items.forEach(function (item) {
      const row = document.createElement("tr");
      row.appendChild(window.App.text("td", item.original_name));
      row.appendChild(window.App.text("td", item.content_type));
      row.appendChild(window.App.text("td", window.App.formatSize(item.size)));
      row.appendChild(window.App.text("td", window.App.formatDate(item.created_at)));

      const actionCell = document.createElement("td");
      const link = document.createElement("a");
      link.href = "/api/documents/" + encodeURIComponent(item.id) + "/download";
      link.textContent = "Télécharger";
      actionCell.appendChild(link);
      row.appendChild(actionCell);

      body.appendChild(row);
    });
  }

  async function load() {
    try {
      const data = await window.App.api("/api/documents");
      render(data.items || []);
    } catch (error) {
      window.App.showError(errorBox, error.message);
    }
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    window.App.hide(uploadError);
    window.App.hide(uploadSuccess);

    const fileInput = document.getElementById("file");
    if (!fileInput.files.length) {
      fileInput.reportValidity();
      return;
    }

    const data = new FormData();
    data.append("file", fileInput.files[0]);

    window.App.setBusy(button, true, "Dépôt…");
    try {
      await window.App.api("/api/documents", { method: "POST", body: data });
      form.reset();
      window.App.showSuccess(uploadSuccess, "Document déposé avec succès.");
      await load();
    } catch (error) {
      window.App.showError(uploadError, error.message);
    } finally {
      window.App.setBusy(button, false);
    }
  });

  load();
})();
