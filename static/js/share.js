/* OpenLovePDF — per-platform share composer
 * Works for both the article modal and the full /share/ workspace.
 * No third-party SDKs: each network's own share dialog is used.
 */
(function () {
  "use strict";

  const readJSON = (id, fallback) => {
    const el = document.getElementById(id);
    if (!el) return fallback;
    try {
      return JSON.parse(el.textContent);
    } catch (error) {
      console.warn("share: bad JSON", id, error);
      return fallback;
    }
  };

  const specs = readJSON("share-platforms", readJSON("share-platforms-json", {}));
  const defaults = readJSON("share-defaults", readJSON("share-data", {}));
  const swapPlatform = (template, platform) => {
    if (!template) return "";
    // Templates are built with the literal "facebook" placeholder.
    return template.replace("facebook", platform);
  };

  const truncate = (text, limit) =>
    !limit || text.length <= limit ? text : text.slice(0, Math.max(0, limit - 1)).trimEnd() + "…";

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (error) {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(area);
      return ok;
    }
  };

  function setStatus(el, message, kind) {
    if (!el) return;
    el.textContent = message;
    el.dataset.kind = kind || "info";
  }

  /* ------------------------------------------------------------------ modal */
  function initModal() {
    const dialog = document.getElementById("shareModal");
    if (!dialog || typeof dialog.showModal !== "function") return;

    const platformBox = document.getElementById("sharePlatforms");
    const textArea = document.getElementById("shareText");
    const hashtags = document.getElementById("shareHashtags");
    const counter = document.getElementById("shareCounter");
    const image = document.getElementById("shareImage");
    const hint = document.getElementById("sharePreviewHint");
    let active = "facebook";

    const renderPlatforms = () => {
      platformBox.innerHTML = "";
      Object.entries(specs).forEach(([key, spec], index) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "share-platform-pill";
        button.dataset.platform = key;
        button.style.setProperty("--platform-color", spec.color);
        button.setAttribute("role", "tab");
        button.setAttribute("aria-selected", key === active ? "true" : "false");
        button.innerHTML = `<span class="share-platform__dot"></span><span>${spec.label}</span>`;
        if (index === 0) button.dataset.first = "1";
        button.addEventListener("click", () => select(key));
        platformBox.appendChild(button);
      });
    };

    const select = (key) => {
      active = key;
      const spec = specs[key] || {};
      const data = defaults[key] || {};
      platformBox.querySelectorAll("button").forEach((button) => {
        button.setAttribute("aria-selected", button.dataset.platform === key ? "true" : "false");
      });
      textArea.value = data.body || "";
      hashtags.value = data.hashtags || "";
      textArea.maxLength = spec.char_limit || 4000;
      counter.textContent = `${textArea.value.length} / ${spec.char_limit || "∞"}`;
      hint.textContent = spec.tip || "Card image generated for this network.";
      if (image) {
        image.src = swapPlatform(dialog.dataset.cardUrl, key);
        image.alt = `${spec.label || "Social"} card for this article`;
      }
    };

    const open = () => {
      renderPlatforms();
      select(active);
      dialog.showModal();
      document.body.classList.add("has-modal");
    };
    const close = () => {
      dialog.close();
      document.body.classList.remove("has-modal");
    };

    document.querySelectorAll("[data-share-open]").forEach((button) =>
      button.addEventListener("click", open)
    );
    dialog.querySelectorAll("[data-share-close]").forEach((button) =>
      button.addEventListener("click", close)
    );
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) close();
    });
    dialog.addEventListener("close", () => document.body.classList.remove("has-modal"));

    textArea.addEventListener("input", () => {
      const spec = specs[active] || {};
      counter.textContent = `${textArea.value.length} / ${spec.char_limit || "∞"}`;
      counter.dataset.limit = textArea.value.length > (spec.char_limit || 1e9) ? "over" : "ok";
    });

    document.getElementById("shareCopy").addEventListener("click", async () => {
      const text = `${textArea.value}\n\n${hashtags.value}`.trim();
      const ok = await copy(text);
      hint.textContent = ok ? "Copied to clipboard." : "Copy failed — select the text manually.";
    });

    document.getElementById("shareNative").addEventListener("click", async () => {
      if (!navigator.share) {
        hint.textContent = "This browser does not support the native share sheet.";
        return;
      }
      try {
        await navigator.share({
          title: defaults[active]?.headline || document.title,
          text: textArea.value,
          url: window.location.href,
        });
      } catch (error) {
        /* user cancelled */
      }
    });

    document.getElementById("shareOpen").addEventListener("click", () => {
      const url = new URL(swapPlatform(dialog.dataset.goUrl, active), window.location.origin);
      url.searchParams.set("text", `${textArea.value}\n${hashtags.value}`.trim());
      url.searchParams.set("image", image ? image.src : "");
      window.open(url.toString(), "_blank", "noopener,noreferrer");
    });
  }

  /* -------------------------------------------------------------- workspace */
  function initWorkspace() {
    const root = document.querySelector("[data-share-workspace]");
    if (!root) return;

    const buttons = Array.from(root.querySelectorAll("[data-platform]"));
    const headline = document.getElementById("shareHeadline");
    const body = document.getElementById("shareBody");
    const hashtags = document.getElementById("shareHashtags");
    const limit = document.getElementById("shareLimit");
    const title = document.getElementById("shareEditorTitle");
    const tip = document.getElementById("shareEditorTip");
    const image = document.getElementById("shareCardImage");
    const imageMeta = document.getElementById("shareImageMeta");
    const form = document.getElementById("shareEditorForm");
    const status = document.getElementById("shareStatus");
    const previewTitle = document.getElementById("sharePreviewTitle");
    let active = "facebook";

    const dataFor = (key) => (window.__shareData && window.__shareData[key]) || {};
    window.__shareData = readJSON("share-data", defaults);

    const select = (key) => {
      active = key;
      const spec = specs[key] || {};
      const data = dataFor(key);
      buttons.forEach((button) =>
        button.setAttribute("aria-selected", button.dataset.platform === key ? "true" : "false")
      );
      document.getElementById("sharePlatformInput").value = key;
      title.textContent = spec.label || key;
      tip.textContent = spec.tip || "";
      headline.value = data.headline || "";
      body.value = data.body || "";
      hashtags.value = data.hashtags || "";
      body.maxLength = spec.char_limit || 4000;
      limit.textContent = `${body.value.length} / ${spec.char_limit || "∞"}`;
      if (image) image.src = swapPlatform(root.dataset.cardUrl, key);
      if (imageMeta) imageMeta.textContent = `Auto-generated ${spec.image_size?.[0] || 1200}×${spec.image_size?.[1] || 630} card.`;
      if (previewTitle) previewTitle.textContent = headline.value || "Article title";
      form.action = root.dataset.saveUrl;
    };

    buttons.forEach((button) => button.addEventListener("click", () => select(button.dataset.platform)));
    body.addEventListener("input", () => {
      const spec = specs[active] || {};
      limit.textContent = `${body.value.length} / ${spec.char_limit || "∞"}`;
      limit.dataset.limit = body.value.length > (spec.char_limit || 1e9) ? "over" : "ok";
    });
    headline.addEventListener("input", () => {
      if (previewTitle) previewTitle.textContent = headline.value;
    });

    document.getElementById("shareSend").addEventListener("click", () => {
      const url = new URL(swapPlatform(root.dataset.goUrl, active), window.location.origin);
      url.searchParams.set("text", `${body.value}\n${hashtags.value}`.trim());
      url.searchParams.set("image", image ? image.src : "");
      window.open(url.toString(), "_blank", "noopener,noreferrer");
    });

    document.getElementById("shareCopyText").addEventListener("click", async () => {
      const ok = await copy(`${body.value}\n\n${hashtags.value}`.trim());
      setStatus(status, ok ? "Copied." : "Copy failed.", ok ? "ok" : "error");
    });

    const regenerate = document.getElementById("shareRegenerate");
    if (regenerate) {
      regenerate.addEventListener("click", () => {
        image.src = swapPlatform(root.dataset.cardUrl, active) + "?v=" + Date.now();
        setStatus(status, "Card regenerated.", "ok");
      });
    }

    const upload = document.getElementById("shareImageUpload");
    if (upload) {
      upload.addEventListener("change", () => {
        const file = upload.files?.[0];
        if (!file) return;
        image.src = URL.createObjectURL(file);
        imageMeta.textContent = `Custom image: ${file.name}`;
      });
    }

    const saveButton = document.getElementById("shareSaveCopy");
    if (saveButton && root.dataset.canSave === "1") {
      saveButton.addEventListener("click", async () => {
        const formData = new FormData(form);
        formData.set("platform", active);
        setStatus(status, "Saving…");
        try {
          const response = await fetch(root.dataset.saveUrl, {
            method: "POST",
            body: formData,
            headers: { "X-Requested-With": "XMLHttpRequest" },
            credentials: "same-origin",
          });
          const payload = await response.json();
          if (payload.ok && payload.image_url) image.src = payload.image_url;
          setStatus(status, payload.ok ? "Saved for this network." : "Could not save.", payload.ok ? "ok" : "error");
        } catch (error) {
          setStatus(status, "Network error while saving.", "error");
        }
      });
    }

    const webhook = document.getElementById("shareWebhook");
    if (webhook && root.dataset.canSave === "1") {
      webhook.addEventListener("click", async () => {
        setStatus(status, "Sending to automation…");
        const formData = new FormData();
        formData.set("platform", active);
        formData.set("body", body.value);
        formData.set("image_url", image ? image.src : "");
        const token = document.querySelector("#shareEditorForm [name=csrfmiddlewaretoken]");
        if (token) formData.set("csrfmiddlewaretoken", token.value);
        try {
          const response = await fetch(root.dataset.webhookUrl, {
            method: "POST",
            body: formData,
            credentials: "same-origin",
          });
          const payload = await response.json();
          setStatus(
            status,
            payload.ok
              ? "Queued for posting."
              : "Not sent. Configure SOCIAL_WEBHOOK_URL to enable automated posting.",
            payload.ok ? "ok" : "warn"
          );
        } catch (error) {
          setStatus(status, "Network error while sending.", "error");
        }
      });
    }

    select(buttons[0]?.dataset.platform || "facebook");
  }

  document.addEventListener("DOMContentLoaded", () => {
    initModal();
    initWorkspace();
  });
})();
