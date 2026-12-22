/**
 * iDownloadPDF Theme Switcher — Unified Light / Dark Obsidian Toggle
 * Shares the exact same storage key with the pre-paint <head> script.
 */
(function () {
  "use strict";

  const THEME_STORAGE_KEY = "idownloadpdf-theme";
  const DARK_THEME = "dark";
  const LIGHT_THEME = "light";

  function getCurrentTheme() {
    try {
      const saved =
        localStorage.getItem(THEME_STORAGE_KEY) ||
        localStorage.getItem("theme");
      if (saved === DARK_THEME || saved === LIGHT_THEME) return saved;
    } catch (e) {}
    if (
      window.matchMedia &&
      window.matchMedia("(prefers-color-scheme: dark)").matches
    ) {
      return DARK_THEME;
    }
    return LIGHT_THEME;
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const toggleBtn = document.getElementById("themeToggle");
    if (toggleBtn) {
      toggleBtn.setAttribute(
        "aria-pressed",
        theme === DARK_THEME ? "true" : "false"
      );
      toggleBtn.setAttribute(
        "aria-label",
        theme === DARK_THEME ? "Switch to light mode" : "Switch to dark mode"
      );
    }
  }

  function toggleTheme() {
    const next = getCurrentTheme() === DARK_THEME ? LIGHT_THEME : DARK_THEME;
    try {
      localStorage.setItem(THEME_STORAGE_KEY, next);
      localStorage.setItem("theme", next);
    } catch (e) {}
    applyTheme(next);
  }

  function init() {
    applyTheme(getCurrentTheme());
    const toggleBtn = document.getElementById("themeToggle");
    if (toggleBtn) toggleBtn.addEventListener("click", toggleTheme);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.ThemeSwitcher = {
    toggle: toggleTheme,
    setTheme: (theme) => {
      try {
        localStorage.setItem(THEME_STORAGE_KEY, theme);
        localStorage.setItem("theme", theme);
      } catch (e) {}
      applyTheme(theme);
    },
    getCurrentTheme,
  };
})();
