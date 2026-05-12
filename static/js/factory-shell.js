/**
 * Shared UI: appearance (system / light / dark) and optional env label.
 * Persists theme in localStorage under factory-theme: "system" | "light" | "dark".
 */
(function () {
  var STORAGE_KEY = "factory-theme";

  function getStored() {
    var v = localStorage.getItem(STORAGE_KEY);
    if (v === "light" || v === "dark" || v === "system") return v;
    return "system";
  }

  function apply() {
    var root = document.documentElement;
    var mode = getStored();
    root.classList.remove("theme-light", "theme-dark");
    if (mode === "light") root.classList.add("theme-light");
    if (mode === "dark") root.classList.add("theme-dark");
  }

  function label() {
    var mode = getStored();
    if (mode === "light") return "Appearance: light";
    if (mode === "dark") return "Appearance: dark";
    return "Appearance: system";
  }

  function cycle() {
    var cur = getStored();
    var next = cur === "system" ? "light" : cur === "light" ? "dark" : "system";
    localStorage.setItem(STORAGE_KEY, next);
    apply();
    syncButtons();
  }

  function syncButtons() {
    var text = label();
    document.querySelectorAll("[data-factory-theme-toggle]").forEach(function (btn) {
      btn.textContent = text;
      var mode = getStored();
      btn.setAttribute("aria-pressed", mode === "system" ? "false" : "true");
      btn.setAttribute("title", "Cycles system default, light, and dark");
    });
  }

  function bindThemeToggles() {
    document.querySelectorAll("[data-factory-theme-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        cycle();
      });
    });
    syncButtons();
  }

  function initEnvPill() {
    var host = window.location.hostname;
    var pill = document.querySelector("[data-factory-env]");
    if (!pill) return;
    pill.classList.remove("is-hidden");
    if (host === "localhost" || host === "127.0.0.1") {
      pill.textContent = "Local";
    } else {
      pill.textContent = "Live";
    }
  }

  window.factoryShell = {
    init: function () {
      apply();
      bindThemeToggles();
      initEnvPill();
    },
    getThemeLabel: label,
  };
})();
