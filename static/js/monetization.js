/* ==========================================================================
   OpenLovePDF — one tool, one unlock
   The server is the source of truth (ConversionQuotaMiddleware). This file
   shows the paywall before/after a conversion when the visitor has no credit,
   plays one sponsored ad, and retries the exact same request.

   One ad unlocks one conversion run, regardless of how many files that run
   uploads (e.g. merging 5 PDFs is still one unlock).
   ========================================================================== */
(function () {
  "use strict";

  const config = window.OPENLOVEPDF || {};
  let entitlement = config.entitlement || null;
  let pendingAction = null;
  let unlockResolver = null;
  let adToken = null;
  let countdownTimer = null;
  let unlocking = false;

  const $ = (selector, root) => (root || document).querySelector(selector);
  const $$ = (selector, root) => Array.from((root || document).querySelectorAll(selector));

  function csrfToken() {
    if (config.csrfToken) return config.csrfToken;
    const input = $("input[name=csrfmiddlewaretoken]");
    if (input) return input.value;
    const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  async function api(url, options) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "X-CSRFToken": csrfToken(),
        "X-Requested-With": "XMLHttpRequest",
        "Content-Type": "application/x-www-form-urlencoded",
      },
      ...options,
    });
    let payload = {};
    try {
      payload = await response.json();
    } catch (error) {
      payload = { ok: false, message: "Unexpected server response." };
    }
    return { status: response.status, ok: response.ok, payload };
  }

  function hasRemaining() {
    if (config.staff) return true;
    if (!entitlement) return true; // unknown → let the server decide
    return Boolean(entitlement.can_convert);
  }

  function noteUsage() {
    if (!entitlement) return;
    if (entitlement.remaining_today > 0) {
      entitlement.remaining_today -= 1;
      entitlement.used_today += 1;
    } else if (entitlement.ad_credits > 0) {
      entitlement.ad_credits -= 1;
    }
    entitlement.can_convert =
      entitlement.remaining_today > 0 || entitlement.ad_credits > 0;
    renderQuota();
  }

  function renderQuota() {
    const chip = $(".quota-chip");
    if (!chip || !entitlement) return;
    const label = $(".quota-chip__label", chip);
    if (!label) return;
    if (entitlement.plan_code && entitlement.daily_limit > 0) {
      label.textContent = `${entitlement.remaining_today} left today`;
    } else if (entitlement.ad_credits) {
      label.textContent = `${entitlement.ad_credits} ad unlock${
        entitlement.ad_credits === 1 ? "" : "s"
      }`;
    } else {
      label.textContent = "1 ad / conversion";
    }
  }

  async function refreshEntitlement() {
    try {
      const response = await fetch(config.statusUrl, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      });
      if (!response.ok) return;
      const payload = await response.json();
      if (payload.entitlement) {
        entitlement = payload.entitlement;
        renderQuota();
      }
    } catch (error) {
      /* offline — the server still enforces */
    }
  }

  /* ------------------------------------------------------------------ modal */
  const modal = () => $("#paywallModal");

  function openPaywall(action) {
    pendingAction = action || null;
    const dialog = modal();
    if (!dialog) {
      if (action) {
        action();
        return Promise.resolve(true);
      }
      // No modal markup: send the visitor to the full paywall page instead of
      // retrying a request that can only fail again.
      window.location.assign(config.paywallUrl || "/paywall/");
      return Promise.resolve(false);
    }
    // A previous attempt may have been interrupted (an older build allowed the
    // modal to close mid-countdown, leaving unlocking=true and the button dead).
    unlocking = false;
    clearInterval(countdownTimer);
    countdownTimer = null;
    adToken = null;

    dialog.hidden = false;
    // A generic overlay helper may have set display:none on an earlier close;
    // clear inline overrides so the modal can be shown again.
    dialog.style.removeProperty("display");
    dialog.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");

    const hint = $("#adHint");
    if (hint) {
      hint.textContent = entitlement && entitlement.ad_credits
        ? `You have ${entitlement.ad_credits} ad unlock${
            entitlement.ad_credits === 1 ? "" : "s"
          } ready. One ad covers this entire conversion.`
        : "One ad unlocks this conversion — no matter how many files you added.";
    }

    const button = $("#watchAdButton");
    const stage = $("#paywallAdStage");
    if (stage) stage.hidden = true;
    if (button) {
      button.disabled = false;
      button.querySelector(".btn-label").textContent = "Watch ad & unlock";
    }
    (button || dialog.querySelector("button"))?.focus();
    refreshEntitlement();

    return new Promise((resolve) => {
      unlockResolver = resolve;
    });
  }

  function closePaywall(completed) {
    const dialog = modal();
    if (dialog) {
      dialog.hidden = true;
      dialog.setAttribute("aria-hidden", "true");
    }
    document.body.classList.remove("modal-open");
    unlocking = false;
    clearInterval(countdownTimer);
    countdownTimer = null;
    adToken = null;
    pendingAction = null;
    const resolver = unlockResolver;
    unlockResolver = null;
    if (resolver) resolver(Boolean(completed));
  }

  function finishUnlock() {
    const action = pendingAction;
    const resolver = unlockResolver;
    const dialog = modal();
    if (dialog) {
      dialog.hidden = true;
      dialog.setAttribute("aria-hidden", "true");
    }
    document.body.classList.remove("modal-open");
    clearInterval(countdownTimer);
    countdownTimer = null;
    adToken = null;
    pendingAction = null;
    unlockResolver = null;

    if (resolver) resolver(true);
    if (action) {
      action();
      return;
    }
    // Rendered paywall page (no pending request): return to the tool page.
    const next = dialog && dialog.dataset.nextUrl;
    if (next) window.location.assign(next);
  }

  /* --------------------------------------------------------------- ad player */
  function injectHtml(container, html) {
    container.innerHTML = html || "";
    // Scripts inserted through innerHTML do not execute; recreate them so
    // staff-provided provider snippets actually run.
    container.querySelectorAll("script").forEach((old) => {
      const script = document.createElement("script");
      for (const attr of old.attributes) script.setAttribute(attr.name, attr.value);
      script.textContent = old.textContent;
      old.replaceWith(script);
    });
  }

  function houseAd(container) {
    container.innerHTML = `
      <div class="house-ad">
        <p class="house-ad__eyebrow">Sponsored by OpenLovePDF</p>
        <h4>Skip the ads — from $0.25/month</h4>
        <p>30 tool uses every day, every tool, priority processing.</p>
        <a class="btn btn-primary btn-sm" href="${config.pricingUrl || "/pricing/"}">See plans</a>
      </div>`;
  }

  function mountAdSlot(payload) {
    const frame = $("#paywallAdFrame");
    if (!frame) return;
    const creative = payload.creative;

    if (creative && creative.type && !["house", "adsense"].includes(creative.type)) {
      frame.innerHTML = "";
      if (creative.type === "image" && creative.url) {
        const link = document.createElement(creative.target ? "a" : "div");
        if (creative.target) {
          link.href = creative.target;
          link.target = "_blank";
          link.rel = "noopener noreferrer sponsored";
        }
        const img = document.createElement("img");
        img.src = creative.url;
        img.alt = creative.name || "Sponsored";
        img.loading = "eager";
        img.style.maxWidth = "100%";
        img.style.maxHeight = "280px";
        img.style.borderRadius = "12px";
        link.appendChild(img);
        frame.appendChild(link);
        return;
      }
      if (creative.type === "video" && creative.url) {
        const video = document.createElement("video");
        video.src = creative.url;
        video.controls = true;
        video.autoplay = true;
        video.muted = true;
        video.playsInline = true;
        video.style.maxWidth = "100%";
        video.style.maxHeight = "300px";
        video.style.borderRadius = "12px";
        frame.appendChild(video);
        return;
      }
      if (creative.type === "audio" && creative.url) {
        const wrap = document.createElement("div");
        wrap.className = "house-ad";
        wrap.innerHTML = `<p class="house-ad__eyebrow">Sponsored audio</p>`;
        const audio = document.createElement("audio");
        audio.src = creative.url;
        audio.controls = true;
        audio.autoplay = true;
        wrap.appendChild(audio);
        frame.appendChild(wrap);
        return;
      }
      if (["html", "provider"].includes(creative.type)) {
        injectHtml(frame, creative.html);
        return;
      }
    }

    if (payload.provider === "adsense" && config.adClient) {
      frame.innerHTML = "";
      const ins = document.createElement("ins");
      ins.className = "adsbygoogle";
      ins.style.display = "block";
      ins.style.width = "100%";
      ins.style.minHeight = "180px";
      ins.setAttribute("data-ad-client", config.adClient);
      if (config.adSlot) ins.setAttribute("data-ad-slot", config.adSlot);
      ins.setAttribute("data-full-width-responsive", "true");
      frame.appendChild(ins);
      if (!document.querySelector("script[data-adsense-loader]")) {
        const loader = document.createElement("script");
        loader.async = true;
        loader.dataset.adsenseLoader = "1";
        loader.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${encodeURIComponent(
          config.adClient
        )}`;
        loader.crossOrigin = "anonymous";
        document.head.appendChild(loader);
      }
      try {
        (window.adsbygoogle = window.adsbygoogle || []).push({});
      } catch (error) {
        /* blocked by an ad blocker — the house ad stays */
      }
      return;
    }

    houseAd(frame);
  }

  async function startAd() {
    if (unlocking) return;
    unlocking = true;
    const button = $("#watchAdButton");
    const label = button.querySelector(".btn-label");
    button.disabled = true;
    label.textContent = "Starting ad…";

    const { status, payload } = await api(config.adRequestUrl, { body: "" });
    if (status !== 200 || !payload.ok) {
      label.textContent = "Watch ad & unlock";
      button.disabled = false;
      unlocking = false;
      const hint = $("#adHint");
      if (hint) {
        hint.textContent =
          payload.message || "Ads are unavailable right now. Please try again in a minute.";
      }
      return;
    }

    adToken = payload.token;
    const seconds = Number.isFinite(payload.min_watch_seconds) ? payload.min_watch_seconds : 10;
    const stage = $("#paywallAdStage");
    const count = $("#paywallAdCount");
    stage.hidden = false;
    mountAdSlot(payload);
    // On short screens the creative sits below the two options; bring it into
    // view so the visitor sees the actual ad, not just the "Ad playing" label.
    requestAnimationFrame(() => {
      stage.scrollIntoView({ block: "nearest", behavior: "smooth" });
    });

    let remaining = seconds;
    count.textContent = `Your unlock is ready in ${remaining}s`;
    label.textContent = "Ad playing…";

    clearInterval(countdownTimer);
    countdownTimer = setInterval(async () => {
      remaining -= 1;
      if (remaining > 0) {
        count.textContent = `Your unlock is ready in ${remaining}s`;
        return;
      }
      clearInterval(countdownTimer);
      countdownTimer = null;
      count.textContent = "Finishing…";
      await claimUnlock();
    }, 1000);
  }

  async function claimUnlock(attempt) {
    attempt = attempt || 0;
    const body = `token=${encodeURIComponent(adToken)}`;
    const { status, payload } = await api(config.adCompleteUrl, { body });
    if (status === 200 && payload.ok) {
      entitlement = payload.entitlement || entitlement;
      renderQuota();
      unlocking = false;
      const label = $("#watchAdButton .btn-label");
      if (label) label.textContent = "Unlocked! Continuing…";
      finishUnlock();
      return;
    }
    // The server enforces a minimum watch time; retry briefly.
    if (attempt < 4 && /few more seconds/i.test(payload.message || "")) {
      setTimeout(() => claimUnlock(attempt + 1), 1500);
      return;
    }
    unlocking = false;
    const count = $("#paywallAdCount");
    if (count) count.textContent = payload.message || "Could not unlock. Please try again.";
    const button = $("#watchAdButton");
    if (button) {
      button.disabled = false;
      button.querySelector(".btn-label").textContent = "Try again";
    }
  }

  /* --------------------------------------------------------------- form gate */
  const CONVERSION_ACTIONS = /\/tools\//;

  function isConversionForm(form) {
    if (!form || form.method.toLowerCase() !== "post") return false;
    if (!form.action || !CONVERSION_ACTIONS.test(form.action)) return false;
    if (form.dataset.noQuota === "1") return false;
    return Boolean(form.querySelector('input[type="file"]')) || form.enctype === "multipart/form-data";
  }

  function attachGate() {
    $$("form").forEach((form) => {
      if (!isConversionForm(form) || form.dataset.quotaBound === "1") return;
      form.dataset.quotaBound = "1";
      form.addEventListener(
        "submit",
        (event) => {
          if (form.dataset.quotaBypass === "1") {
            delete form.dataset.quotaBypass;
            noteUsage();
            return;
          }
          const fileInputs = form.querySelectorAll('input[type="file"]');
          const hasFile = Array.from(fileInputs).some(
            (input) => input.files && input.files.length > 0
          );
          if (!hasFile) return; // nothing to convert, let the view validate
          if (hasRemaining()) {
            noteUsage();
            return;
          }
          event.preventDefault();
          event.stopImmediatePropagation();
          openPaywall(() => {
            form.dataset.quotaBypass = "1";
            form.requestSubmit ? form.requestSubmit() : form.submit();
          });
        },
        true
      );
    });
  }

  /* ------------------------------------------------- fetch 402 interceptor */
  // Tools that convert via fetch() never fire a form submit event. Catch the
  // server's 402 JSON, show the same popup, then replay the exact request.
  const nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (nativeFetch) {
    window.fetch = async function (input, init) {
      // A Request body is consumed by the first call; keep a clone for replay.
      const replayInput = input instanceof Request ? input.clone() : input;
      const response = await nativeFetch(input, init);
      if (response.status !== 402) return response;
      let data = null;
      try {
        data = await response.clone().json();
      } catch (error) {
        return response;
      }
      if (!data || data.code !== "quota_exceeded") return response;
      const unlocked = await openPaywall(null);
      if (!unlocked) return response;
      return nativeFetch(replayInput, init);
    };
  }

  /* ----------------------------------------------------------- cookie notice */
  function loadAnalytics() {
    if (!config.gaId || document.querySelector("script[data-ga-loader]")) return;
    const script = document.createElement("script");
    script.async = true;
    script.dataset.gaLoader = "1";
    script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(
      config.gaId
    )}`;
    document.head.appendChild(script);
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () {
      window.dataLayer.push(arguments);
    };
    window.gtag("js", new Date());
    window.gtag("config", config.gaId, { anonymize_ip: true });
  }

  function initCookies() {
    const notice = $("#cookieNotice");
    if (!notice) return;
    let choice = null;
    try {
      choice = localStorage.getItem("olp-cookie-choice");
    } catch (error) {
      choice = null;
    }
    if (!choice) {
      notice.hidden = false;
    } else if (choice === "all") {
      loadAnalytics();
    }
    $$("[data-cookie-choice]", notice).forEach((button) =>
      button.addEventListener("click", () => {
        try {
          localStorage.setItem("olp-cookie-choice", button.dataset.cookieChoice);
        } catch (error) {
          /* private mode */
        }
        notice.hidden = true;
        if (button.dataset.cookieChoice === "all") loadAnalytics();
      })
    );
  }

  function bindModal() {
    const dialog = modal();
    if (!dialog) return;
    // The one-unlock window is deliberately not dismissible. Remove legacy
    // close controls that may still be present in a cached HTML shell.
    $$("[data-paywall-close]", dialog).forEach((el) => el.remove());
    const watch = $("#watchAdButton");
    if (watch) watch.addEventListener("click", startAd);
  }

  document.addEventListener("DOMContentLoaded", () => {
    bindModal();
    attachGate();
    initCookies();
    refreshEntitlement();
  });

  // Small hook for custom tool scripts that prefer to ask before uploading.
  window.OpenLovePDF = {
    get entitlement() {
      return entitlement;
    },
    canConvert: hasRemaining,
    openPaywall,
    refresh: refreshEntitlement,
  };
})();
