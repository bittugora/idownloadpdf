/**
 * iDownloadPDF Motion & Micro-Interaction Engine
 * - Top aurora scroll progress bar
 * - Floating glass header scroll elevation
 * - IntersectionObserver staggered scroll-reveal choreography
 * - Animated metric counters on viewport entry
 * - Cursor-tracking 3D spotlight glow on cards & tool tiles
 * - Interactive hero live Studio console switcher
 */
(function () {
  "use strict";

  const reducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function initScrollProgressAndHeader() {
    const bar = document.getElementById("scrollProgress");
    const header = document.querySelector(".site-header");
    let ticking = false;

    const update = () => {
      ticking = false;
      const scrollY = window.scrollY || window.pageYOffset || 0;
      if (header) {
        header.classList.toggle("is-scrolled", scrollY > 24);
      }
      if (bar) {
        const docHeight =
          document.documentElement.scrollHeight - window.innerHeight;
        const pct = docHeight > 0 ? Math.min(100, (scrollY / docHeight) * 100) : 0;
        bar.style.width = `${pct.toFixed(2)}%`;
      }
    };

    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(update);
        }
      },
      { passive: true }
    );
    update();
  }

  function initScrollReveals() {
    const items = document.querySelectorAll("[data-reveal]");
    if (!items.length) return;

    if (reducedMotion || !("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    document.documentElement.classList.add("motion-ready");

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
    );

    items.forEach((el, idx) => {
      const explicitDelay = el.getAttribute("data-reveal-delay");
      if (explicitDelay) {
        el.style.setProperty("--reveal-delay", `${explicitDelay}ms`);
      } else if (el.hasAttribute("data-reveal-stagger")) {
        el.style.setProperty("--reveal-delay", `${(idx % 6) * 70}ms`);
      }
      observer.observe(el);
    });

    // Safety net: ensure above-the-fold elements reveal immediately
    requestAnimationFrame(() => {
      const vh = window.innerHeight || 900;
      items.forEach((el) => {
        const rect = el.getBoundingClientRect();
        if (rect.top < vh * 0.95) {
          el.classList.add("is-visible");
        }
      });
    });
  }

  function initCounters() {
    const counters = document.querySelectorAll("[data-count-to]");
    if (!counters.length) return;

    const animateCounter = (el) => {
      const target = parseFloat(el.getAttribute("data-count-to") || "0");
      const prefix = el.getAttribute("data-count-prefix") || "";
      const suffix = el.getAttribute("data-count-suffix") || "";
      const decimals = (el.getAttribute("data-count-to") || "").includes(".") ? 1 : 0;

      if (reducedMotion) {
        el.textContent = `${prefix}${target.toFixed(decimals)}${suffix}`;
        return;
      }

      const duration = 1150;
      const start = performance.now();
      const step = (now) => {
        const t = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        const current = target * eased;
        el.textContent = `${prefix}${current.toFixed(decimals)}${suffix}`;
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };

    if (!("IntersectionObserver" in window)) {
      counters.forEach(animateCounter);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          animateCounter(entry.target);
          observer.unobserve(entry.target);
        });
      },
      { threshold: 0.2 }
    );
    counters.forEach((el) => observer.observe(el));
  }

  function initSpotlightHover() {
    if (reducedMotion) return;
    document.addEventListener(
      "pointermove",
      (event) => {
        const card = event.target.closest(".spotlight-card, .tool-tile");
        if (!card) return;
        const rect = card.getBoundingClientRect();
        const x = ((event.clientX - rect.left) / rect.width) * 100;
        const y = ((event.clientY - rect.top) / rect.height) * 100;
        card.style.setProperty("--mouse-x", `${x.toFixed(1)}%`);
        card.style.setProperty("--mouse-y", `${y.toFixed(1)}%`);
      },
      { passive: true }
    );
  }

  function initHeroConsole() {
    const consoleRoot = document.getElementById("heroStudioConsole");
    if (!consoleRoot) return;
    const tabs = consoleRoot.querySelectorAll("[data-console-tab]");
    const panes = consoleRoot.querySelectorAll("[data-console-pane]");
    let activeIdx = 0;
    let userInteracted = false;

    const activate = (key) => {
      tabs.forEach((btn, idx) => {
        const match = btn.getAttribute("data-console-tab") === key;
        btn.classList.toggle("is-active", match);
        btn.setAttribute("aria-selected", match ? "true" : "false");
        if (match) activeIdx = idx;
      });
      panes.forEach((pane) => {
        const match = pane.getAttribute("data-console-pane") === key;
        pane.classList.toggle("is-active", match);
      });
    };

    tabs.forEach((btn) => {
      btn.addEventListener("click", () => {
        userInteracted = true;
        activate(btn.getAttribute("data-console-tab"));
      });
    });

    // Gentle auto-cycle until user clicks a tab
    if (!reducedMotion && tabs.length > 1) {
      setInterval(() => {
        if (userInteracted || document.hidden) return;
        activeIdx = (activeIdx + 1) % tabs.length;
        const nextKey = tabs[activeIdx].getAttribute("data-console-tab");
        if (nextKey) activate(nextKey);
      }, 5200);
    }
  }

  function initAllToolsFilter() {
    const input = document.getElementById("allToolsSearch");
    if (!input) return;
    const blocks = document.querySelectorAll("[data-tool-category]");
    const emptyState = document.getElementById("allToolsEmpty");

    const filter = () => {
      const q = (input.value || "").trim().toLowerCase();
      let visibleTotal = 0;
      blocks.forEach((block) => {
        let blockMatches = 0;
        block.querySelectorAll(".tool-tile").forEach((tile) => {
          const text = (tile.textContent || "").toLowerCase();
          const show = !q || text.includes(q);
          tile.style.display = show ? "" : "none";
          if (show) blockMatches += 1;
        });
        block.style.display = blockMatches > 0 ? "" : "none";
        visibleTotal += blockMatches;
      });
      if (emptyState) emptyState.hidden = visibleTotal > 0;
    };

    input.addEventListener("input", filter);
  }

  document.addEventListener("DOMContentLoaded", () => {
    initScrollProgressAndHeader();
    initScrollReveals();
    initCounters();
    initSpotlightHover();
    initHeroConsole();
    initAllToolsFilter();
  });
})();
