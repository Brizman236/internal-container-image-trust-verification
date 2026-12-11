(function () {
  "use strict";

  const list = document.getElementById("notifications-list");
  const errorBox = document.getElementById("notifications-error");
  if (!list) return;

  function render(items) {
    list.replaceChildren();
    if (!items.length) {
      list.appendChild(
        window.App.text("p", "Aucune notification pour le moment.", "muted")
      );
      return;
    }

    items.forEach(function (item) {
      const article = document.createElement("article");
      article.className = "notification-item" + (item.is_read ? "" : " unread");

      const header = document.createElement("div");
      header.className = "notification-header";
      header.appendChild(window.App.text("strong", item.title));
      header.appendChild(
        window.App.text("span", window.App.formatDate(item.created_at), "muted small")
      );
      article.appendChild(header);
      article.appendChild(window.App.text("p", item.message));

      if (!item.is_read) {
        const actions = document.createElement("div");
        actions.className = "notification-actions";
        const button = window.App.text("button", "Marquer comme lue", "btn btn-ghost btn-small");
        button.type = "button";
        button.addEventListener("click", async function () {
          window.App.hide(errorBox);
          window.App.setBusy(button, true, "Mise à jour…");
          try {
            await window.App.api(
              "/api/notifications/" + encodeURIComponent(item.id) + "/read",
              { method: "PATCH" }
            );
            await load();
          } catch (error) {
            window.App.showError(errorBox, error.message);
            window.App.setBusy(button, false);
          }
        });
        actions.appendChild(button);
        article.appendChild(actions);
      } else {
        article.appendChild(window.App.text("span", "Lue", "badge badge-read"));
      }

      list.appendChild(article);
    });
  }

  async function load() {
    try {
      const data = await window.App.api("/api/notifications");
      render(data.items || []);
    } catch (error) {
      window.App.showError(errorBox, error.message);
    }
  }

  load();
})();
