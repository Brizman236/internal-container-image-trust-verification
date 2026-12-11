(function () {
  "use strict";

  const meta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = meta ? meta.getAttribute("content") || "" : "";

  function extractDetail(payload, fallback) {
    if (!payload) return fallback;
    const detail = payload.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => (item && item.msg ? item.msg : JSON.stringify(item)))
        .join(" · ");
    }
    return fallback;
  }

  async function api(path, options) {
    const opts = Object.assign({ credentials: "same-origin" }, options || {});
    const headers = new Headers(opts.headers || {});
    const method = (opts.method || "GET").toUpperCase();

    if (opts.body && !(opts.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (method !== "GET" && method !== "HEAD" && csrfToken) {
      headers.set("X-CSRF-Token", csrfToken);
    }
    opts.headers = headers;

    const response = await fetch(path, opts);
    if (response.status === 401) {
      window.location.href = "/login";
      throw new Error("Session expirée. Veuillez vous reconnecter.");
    }
    if (!response.ok) {
      let payload = null;
      try {
        payload = await response.json();
      } catch (error) {
        payload = null;
      }
      throw new Error(extractDetail(payload, "Erreur " + response.status));
    }
    if (response.status === 204) return null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.indexOf("application/json") !== -1) return response.json();
    return response.text();
  }

  function text(tag, value, className) {
    const element = document.createElement(tag);
    if (value !== undefined && value !== null) element.textContent = value;
    if (className) element.className = className;
    return element;
  }

  function formatDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleString("fr-FR", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  }

  function formatSize(bytes) {
    if (!Number.isFinite(bytes)) return "—";
    if (bytes < 1024) return bytes + " o";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " Ko";
    return (bytes / (1024 * 1024)).toFixed(1) + " Mo";
  }

  function statusBadge(status, label) {
    return text("span", label || status, "badge badge-" + status);
  }

  function showError(element, message) {
    if (!element) return;
    element.textContent = message;
    element.classList.remove("hidden");
  }

  function showSuccess(element, message) {
    if (!element) return;
    element.textContent = message;
    element.classList.remove("hidden");
  }

  function hide(element) {
    if (!element) return;
    element.classList.add("hidden");
    element.textContent = "";
  }

  function setBusy(button, busy, busyLabel) {
    if (!button) return;
    if (busy) {
      button.dataset.originalLabel = button.textContent;
      button.textContent = busyLabel || "Traitement…";
      button.disabled = true;
    } else {
      button.textContent = button.dataset.originalLabel || button.textContent;
      button.disabled = false;
    }
  }

  window.App = {
    api,
    text,
    formatDate,
    formatSize,
    statusBadge,
    showError,
    showSuccess,
    hide,
    setBusy,
  };
})();
