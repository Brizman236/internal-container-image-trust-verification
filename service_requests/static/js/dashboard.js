(function () {
  "use strict";

  const recent = document.getElementById("recent-notifications");
  if (!recent) return;

  async function loadCounts() {
    const data = await window.App.api("/api/dashboard");
    Object.keys(data.counts).forEach(function (status) {
      const target = document.getElementById("count-" + status);
      if (target) target.textContent = data.counts[status].count;
    });
  }

  function renderNotifications(items) {
    recent.replaceChildren();
    if (!items.length) {
      recent.appendChild(window.App.text("p", "Aucune notification pour le moment.", "muted"));
      return;
    }
    items.slice(0, 5).forEach(function (item) {
      const article = document.createElement("article");
      article.className = "notification-item" + (item.is_read ? "" : " unread");

      const header = document.createElement("div");
      header.className = "notification-header";
      header.appendChild(window.App.text("strong", item.title));
      header.appendChild(window.App.text("span", window.App.formatDate(item.created_at), "muted small"));
      article.appendChild(header);
      article.appendChild(window.App.text("p", item.message));
      recent.appendChild(article);
    });
  }

  async function loadNotifications() {
    try {
      const data = await window.App.api("/api/notifications");
      renderNotifications(data.items || []);
    } catch (error) {
      recent.replaceChildren();
      recent.appendChild(
        window.App.text("p", "Notifications indisponibles : " + error.message, "alert alert-error")
      );
    }
  }

  Promise.allSettled([loadCounts(), loadNotifications()]).then(function (results) {
    const countsResult = results[0];
    if (countsResult.status === "rejected") {
      recent.replaceChildren();
      recent.appendChild(
        window.App.text("p", "Tableau de bord indisponible : " + countsResult.reason.message, "alert alert-error")
      );
    }
  });
})();
