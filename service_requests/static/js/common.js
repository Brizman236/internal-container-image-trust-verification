(function () {
  "use strict";

  const logoutButton = document.getElementById("logout-button");
  if (!logoutButton) return;

  logoutButton.addEventListener("click", async function () {
    logoutButton.disabled = true;
    try {
      await window.App.api("/api/auth/logout", { method: "POST" });
      window.location.href = "/login";
    } catch (error) {
      window.alert(error.message);
      logoutButton.disabled = false;
    }
  });
})();
