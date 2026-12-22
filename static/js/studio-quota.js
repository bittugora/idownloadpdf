/**
 * iDownloadPDF Studio Quota & Policy-Compliant Rewarded Ad Gate
 * - 3 free client-side tasks every day (auto-resets at local midnight)
 * - Watch one clearly labeled rewarded ad to unlock +3 more tasks
 * - Zero paid transactions required in Zero-Upload Studio
 */
(function () {
  "use strict";

  const STORAGE_KEY = "idownloadpdf-studio-quota-v1";
  const DAILY_FREE = 3;
  const REWARD_GRANT = 3;
  const WATCH_SECONDS = 5;

  let pendingCallback = null;
  let timerId = null;
  let watching = false;

  function todayKey() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  }

  function loadState() {
    const today = todayKey();
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && parsed.day === today && typeof parsed.remaining === "number") {
          return parsed;
        }
      }
    } catch (e) {}
    const fresh = { day: today, remaining: DAILY_FREE, used: 0, unlockedBatches: 0 };
    saveState(fresh);
    return fresh;
  }

  function saveState(state) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) {}
  }

  function renderUI() {
    const state = loadState();
    const pill = document.getElementById("studioQuotaPill");
    const pillText = document.getElementById("studioQuotaText");
    if (pill && pillText) {
      if (state.remaining > 0) {
        pill.classList.remove("is-empty");
        pillText.textContent = `${state.remaining} free left`;
      } else {
        pill.classList.add("is-empty");
        pillText.textContent = "Unlock +3 (Ad)";
      }
    }

    document.querySelectorAll("[data-studio-remaining]").forEach((el) => {
      el.textContent =
        state.remaining > 0
          ? `${state.remaining} free task${state.remaining === 1 ? "" : "s"} left today`
          : "0 free left · Watch ad for +3";
    });

    const bal = document.getElementById("studioModalBalance");
    if (bal) {
      bal.textContent = `${state.remaining} task${state.remaining === 1 ? "" : "s"} remaining today`;
    }
  }

  function openModal(reasonExhausted) {
    const modal = document.getElementById("studioRewardModal");
    if (!modal) return;
    renderUI();
    const title = document.getElementById("studioRewardTitle");
    const desc = document.getElementById("studioRewardDesc");
    const stage = document.getElementById("studioRewardStage");
    const btn = document.getElementById("studioWatchRewardBtn");

    if (reasonExhausted) {
      if (title) title.textContent = "You've used your 3 free tasks today";
      if (desc) {
        desc.innerHTML =
          "Watch one short sponsored ad to unlock <strong>+3 more local PDF downloads</strong> immediately — zero credit cards or signups.";
      }
    } else {
      if (title) title.textContent = "Your Free Daily Studio Allowance";
      if (desc) {
        desc.innerHTML =
          "Every visitor gets <strong>3 free local browser tasks per day</strong>. You can watch a short rewarded ad anytime to stack <strong>+3 extra tasks</strong>.";
      }
    }

    if (stage) stage.hidden = true;
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Watch Short Ad & Unlock +3 Tasks";
    }

    modal.hidden = false;
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
  }

  function closeModal() {
    const modal = document.getElementById("studioRewardModal");
    if (watching) return;
    if (modal) {
      modal.hidden = true;
      modal.setAttribute("aria-hidden", "true");
    }
    document.body.classList.remove("modal-open");
    pendingCallback = null;
  }

  function startRewardedAd() {
    if (watching) return;
    watching = true;

    const btn = document.getElementById("studioWatchRewardBtn");
    const stage = document.getElementById("studioRewardStage");
    const ring = document.getElementById("studioRewardRing");
    const secLabel = document.getElementById("studioRewardSeconds");

    if (btn) {
      btn.disabled = true;
      btn.textContent = "Sponsored message playing…";
    }
    if (stage) stage.hidden = false;

    let elapsed = 0;
    const total = WATCH_SECONDS;
    if (secLabel) secLabel.textContent = `${total}s`;
    if (ring) ring.style.setProperty("--ring-deg", "0deg");

    clearInterval(timerId);
    timerId = setInterval(() => {
      elapsed += 1;
      const left = Math.max(0, total - elapsed);
      const deg = Math.min(360, (elapsed / total) * 360);
      if (secLabel) secLabel.textContent = left > 0 ? `${left}s` : "✓";
      if (ring) ring.style.setProperty("--ring-deg", `${deg}deg`);

      if (elapsed >= total) {
        clearInterval(timerId);
        timerId = null;
        watching = false;

        const state = loadState();
        state.remaining += REWARD_GRANT;
        state.unlockedBatches += 1;
        saveState(state);
        renderUI();

        const cb = pendingCallback;
        pendingCallback = null;
        closeModal();
        if (typeof cb === "function") {
          requireTask(cb);
        }
      }
    }, 1000);
  }

  function requireTask(callback) {
    const state = loadState();
    if (state.remaining > 0) {
      state.remaining -= 1;
      state.used += 1;
      saveState(state);
      renderUI();
      if (typeof callback === "function") callback();
      return true;
    }
    pendingCallback = callback || null;
    openModal(true);
    return false;
  }

  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  document.addEventListener("DOMContentLoaded", () => {
    renderUI();
    const pill = document.getElementById("studioQuotaPill");
    if (pill) pill.addEventListener("click", () => openModal(false));

    document.querySelectorAll("[data-open-studio-reward]").forEach((el) => {
      el.addEventListener("click", () => openModal(false));
    });
    document.querySelectorAll("[data-studio-modal-close]").forEach((el) => {
      el.addEventListener("click", closeModal);
    });
    const watchBtn = document.getElementById("studioWatchRewardBtn");
    if (watchBtn) watchBtn.addEventListener("click", startRewardedAd);
  });

  window.StudioQuota = {
    getState: loadState,
    requireTask,
    openModal,
    triggerBlobDownload,
    renderUI,
  };
})();
