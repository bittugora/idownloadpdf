/**
 * iDownloadPDF Client-Side Privacy & KYC PDF Redactor
 * - Auto-detects Aadhaar (12-digit), PAN, Phone, Email, Bank/Card & Custom words
 *   via PDF.js text coordinate bounding boxes
 * - Interactive mouse/touch blackout box drawing on HTML5 Canvas
 * - Exports permanently flattened image-based PDF via pdf-lib (uncopyable text)
 */
(function () {
  "use strict";

  const PATTERNS = {
    aadhaar: /\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g,
    pan: /\b[A-Z]{5}[0-9]{4}[A-Z]\b/g,
    phone: /(?:\+?\d{1,3}[\s-]?)?\b[6-9]\d{9}\b|\b\d{3}[\s-]\d{3}[\s-]\d{4}\b/g,
    email: /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi,
    bank: /\b\d{11,18}\b/g,
  };

  function dataUrlToUint8(dataUrl) {
    const base64 = dataUrl.split(",")[1];
    const raw = atob(base64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return bytes;
  }

  function initRedactor() {
    const root = document.getElementById("kycRedactStudio");
    if (!root) return;

    const dropzone = document.getElementById("redactDropzone");
    const fileInput = document.getElementById("redactFileInput");
    const workspace = document.getElementById("redactWorkspace");
    const canvas = document.getElementById("redactCanvas");
    const pageInfo = document.getElementById("redactPageInfo");
    const prevBtn = document.getElementById("redactPrevPage");
    const nextBtn = document.getElementById("redactNextPage");
    const autoScanBtn = document.getElementById("redactAutoScanBtn");
    const undoBtn = document.getElementById("redactUndoBtn");
    const clearBtn = document.getElementById("redactClearBtn");
    const exportBtn = document.getElementById("redactExportBtn");
    const customInput = document.getElementById("redactCustomWord");
    const styleSelect = document.getElementById("redactMaskStyle");
    const statusText = document.getElementById("redactStatusText");
    const matchCountEl = document.getElementById("redactMatchCount");

    const workerSrc = root.dataset.pdfWorker;
    if (window.pdfjsLib && workerSrc) {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = workerSrc;
    }

    let pdfDoc = null;
    let currentPage = 1;
    let totalPages = 0;
    let loadedFileName = "redacted.pdf";
    let basePageCanvas = null; // clean rendered copy of current page
    const boxesByPage = {}; // { pageNum: [{ x, y, w, h, label }] } normalized 0..1 coords

    let drawing = false;
    let startPt = null;
    let draftRect = null;

    function getPageBoxes(p) {
      if (!boxesByPage[p]) boxesByPage[p] = [];
      return boxesByPage[p];
    }

    function totalBoxCount() {
      return Object.values(boxesByPage).reduce((sum, arr) => sum + arr.length, 0);
    }

    function updateCounters() {
      const count = totalBoxCount();
      if (matchCountEl) matchCountEl.textContent = `${count} redaction box${count === 1 ? "" : "es"}`;
      if (pageInfo) pageInfo.textContent = `Page ${currentPage} / ${totalPages}`;
      if (prevBtn) prevBtn.disabled = currentPage <= 1;
      if (nextBtn) nextBtn.disabled = currentPage >= totalPages;
    }

    function paintMaskBox(ctx, px, py, pw, ph, style) {
      if (style === "blur") {
        // Pixelated mosaic blur so underlying glyphs are completely destroyed
        const block = Math.max(8, Math.round(Math.min(pw, ph) / 3));
        ctx.save();
        ctx.fillStyle = "#1e293b";
        ctx.fillRect(px, py, pw, ph);
        for (let y = py; y < py + ph; y += block) {
          for (let x = px; x < px + pw; x += block) {
            const shade = 25 + ((Math.floor(x + y) * 37) % 55);
            ctx.fillStyle = `rgb(${shade}, ${shade + 10}, ${shade + 22})`;
            ctx.fillRect(x, y, Math.min(block, px + pw - x), Math.min(block, py + ph - y));
          }
        }
        ctx.restore();
      } else if (style === "stamp") {
        ctx.save();
        ctx.fillStyle = "#090e1a";
        ctx.fillRect(px, py, pw, ph);
        ctx.fillStyle = "#10d9a8";
        ctx.font = `700 ${Math.max(9, Math.min(14, Math.floor(ph * 0.62)))}px monospace`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("REDACTED", px + pw / 2, py + ph / 2);
        ctx.restore();
      } else {
        ctx.fillStyle = "#090e1a";
        ctx.fillRect(px, py, pw, ph);
      }
    }

    function redrawOverlay() {
      if (!basePageCanvas || !canvas) return;
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(basePageCanvas, 0, 0);

      const style = styleSelect ? styleSelect.value : "black";
      getPageBoxes(currentPage).forEach((box) => {
        const px = box.x * canvas.width;
        const py = box.y * canvas.height;
        const pw = box.w * canvas.width;
        const ph = box.h * canvas.height;
        paintMaskBox(ctx, px, py, pw, ph, style);
        ctx.strokeStyle = "rgba(16, 217, 168, 0.8)";
        ctx.lineWidth = 1.5;
        ctx.strokeRect(px, py, pw, ph);
      });

      if (draftRect) {
        ctx.fillStyle = "rgba(16, 217, 168, 0.25)";
        ctx.strokeStyle = "#10d9a8";
        ctx.lineWidth = 2;
        ctx.fillRect(draftRect.x, draftRect.y, draftRect.w, draftRect.h);
        ctx.strokeRect(draftRect.x, draftRect.y, draftRect.w, draftRect.h);
      }
    }

    async function renderPage(num) {
      if (!pdfDoc) return;
      currentPage = num;
      const page = await pdfDoc.getPage(num);
      const viewport = page.getViewport({ scale: 1.5 });
      canvas.width = Math.floor(viewport.width);
      canvas.height = Math.floor(viewport.height);

      const off = document.createElement("canvas");
      off.width = canvas.width;
      off.height = canvas.height;
      const offCtx = off.getContext("2d", { alpha: false });
      offCtx.fillStyle = "#ffffff";
      offCtx.fillRect(0, 0, off.width, off.height);
      await page.render({ canvasContext: offCtx, viewport }).promise;

      basePageCanvas = off;
      redrawOverlay();
      updateCounters();
    }

    async function autoScanAllPages() {
      if (!pdfDoc) return;
      const activeKeys = Array.from(root.querySelectorAll("input[name='piiPattern']:checked")).map(
        (el) => el.value
      );
      const customWord = customInput ? customInput.value.trim() : "";

      if (statusText) statusText.textContent = "Scanning PDF text coordinates locally...";
      let found = 0;

      for (let p = 1; p <= totalPages; p++) {
        const page = await pdfDoc.getPage(p);
        const viewport = page.getViewport({ scale: 1.5 });
        const textContent = await page.getTextContent();
        const boxes = getPageBoxes(p);

        textContent.items.forEach((item) => {
          const str = (item.str || "").trim();
          if (!str) return;
          let matched = false;
          for (const key of activeKeys) {
            const re = PATTERNS[key];
            if (!re) continue;
            re.lastIndex = 0;
            if (re.test(str)) {
              matched = true;
              break;
            }
          }
          if (!matched && customWord && str.toLowerCase().includes(customWord.toLowerCase())) {
            matched = true;
          }
          if (!matched) return;

          const tx = window.pdfjsLib.Util.transform(viewport.transform, item.transform);
          const fontHeight = Math.hypot(tx[2], tx[3]) || 14;
          const x = tx[4] - 3;
          const y = tx[5] - fontHeight - 2;
          const w = Math.max(24, (item.width || str.length * 7) * viewport.scale + 6);
          const h = fontHeight + 6;

          boxes.push({
            x: Math.max(0, x / viewport.width),
            y: Math.max(0, y / viewport.height),
            w: Math.min(1, w / viewport.width),
            h: Math.min(1, h / viewport.height),
            label: "auto",
          });
          found += 1;
        });
      }

      redrawOverlay();
      updateCounters();
      if (statusText) {
        statusText.textContent =
          found > 0
            ? `Auto-detected & masked ${found} sensitive item(s) across ${totalPages} page(s). You can also drag anywhere on the page to draw extra blackout boxes.`
            : "No text-layer PII matched (common on camera scans). Drag directly on the page below to draw permanent blackout boxes.";
      }
    }

    async function loadFile(file) {
      if (!file) return;
      if (!window.pdfjsLib || !window.PDFLib) {
        if (statusText) statusText.textContent = "PDF engine is still initializing — please try again in a moment.";
        return;
      }
      loadedFileName = file.name.replace(/\.pdf$/i, "");
      Object.keys(boxesByPage).forEach((k) => delete boxesByPage[k]);
      const buf = await file.arrayBuffer();
      pdfDoc = await window.pdfjsLib.getDocument({ data: buf }).promise;
      totalPages = pdfDoc.numPages;
      if (workspace) workspace.hidden = false;
      await renderPage(1);
      await autoScanAllPages();
    }

    // Pointer drawing on canvas
    function pointerPos(e) {
      const rect = canvas.getBoundingClientRect();
      return {
        x: ((e.clientX - rect.left) / rect.width) * canvas.width,
        y: ((e.clientY - rect.top) / rect.height) * canvas.height,
      };
    }

    if (canvas) {
      canvas.addEventListener("pointerdown", (e) => {
        if (!pdfDoc) return;
        drawing = true;
        startPt = pointerPos(e);
        draftRect = { x: startPt.x, y: startPt.y, w: 0, h: 0 };
        canvas.setPointerCapture(e.pointerId);
      });
      canvas.addEventListener("pointermove", (e) => {
        if (!drawing || !startPt) return;
        const pt = pointerPos(e);
        draftRect = {
          x: Math.min(startPt.x, pt.x),
          y: Math.min(startPt.y, pt.y),
          w: Math.abs(pt.x - startPt.x),
          h: Math.abs(pt.y - startPt.y),
        };
        redrawOverlay();
      });
      canvas.addEventListener("pointerup", () => {
        if (!drawing) return;
        drawing = false;
        if (draftRect && draftRect.w > 6 && draftRect.h > 6) {
          getPageBoxes(currentPage).push({
            x: draftRect.x / canvas.width,
            y: draftRect.y / canvas.height,
            w: draftRect.w / canvas.width,
            h: draftRect.h / canvas.height,
            label: "manual",
          });
        }
        draftRect = null;
        redrawOverlay();
        updateCounters();
      });
    }

    async function exportFlattenedPdf() {
      if (!pdfDoc) return;
      if (exportBtn) {
        exportBtn.disabled = true;
        exportBtn.textContent = "Flattening pages securely...";
      }
      try {
        const style = styleSelect ? styleSelect.value : "black";
        const outDoc = await window.PDFLib.PDFDocument.create();
        for (let p = 1; p <= totalPages; p++) {
          const page = await pdfDoc.getPage(p);
          const baseVp = page.getViewport({ scale: 1 });
          const renderVp = page.getViewport({ scale: 1.8 });
          const tmp = document.createElement("canvas");
          tmp.width = Math.floor(renderVp.width);
          tmp.height = Math.floor(renderVp.height);
          const ctx = tmp.getContext("2d", { alpha: false });
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, tmp.width, tmp.height);
          await page.render({ canvasContext: ctx, viewport: renderVp }).promise;

          getPageBoxes(p).forEach((box) => {
            paintMaskBox(
              ctx,
              box.x * tmp.width,
              box.y * tmp.height,
              box.w * tmp.width,
              box.h * tmp.height,
              style
            );
          });

          const jpeg = tmp.toDataURL("image/jpeg", 0.88);
          const img = await outDoc.embedJpg(dataUrlToUint8(jpeg));
          const outPage = outDoc.addPage([baseVp.width, baseVp.height]);
          outPage.drawImage(img, { x: 0, y: 0, width: baseVp.width, height: baseVp.height });
        }

        const bytes = await outDoc.save();
        const blob = new Blob([bytes], { type: "application/pdf" });
        window.StudioQuota.triggerBlobDownload(blob, `${loadedFileName}_redacted_flattened.pdf`);
        if (statusText) {
          statusText.textContent = "Exported permanently flattened PDF! Underlying redacted text is completely destroyed.";
        }
      } catch (err) {
        console.error(err);
        if (statusText) statusText.textContent = "Error exporting PDF. Please retry.";
      } finally {
        if (exportBtn) {
          exportBtn.disabled = false;
          exportBtn.textContent = "Export Flattened Redacted PDF";
        }
      }
    }

    if (dropzone) {
      dropzone.addEventListener("click", () => fileInput && fileInput.click());
      dropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
      dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
      dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) loadFile(e.dataTransfer.files[0]);
      });
    }
    if (fileInput) {
      fileInput.addEventListener("change", () => {
        if (fileInput.files && fileInput.files[0]) loadFile(fileInput.files[0]);
      });
    }
    if (prevBtn) prevBtn.addEventListener("click", () => currentPage > 1 && renderPage(currentPage - 1));
    if (nextBtn) nextBtn.addEventListener("click", () => currentPage < totalPages && renderPage(currentPage + 1));
    if (autoScanBtn) autoScanBtn.addEventListener("click", autoScanAllPages);
    if (undoBtn) {
      undoBtn.addEventListener("click", () => {
        getPageBoxes(currentPage).pop();
        redrawOverlay();
        updateCounters();
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        boxesByPage[currentPage] = [];
        redrawOverlay();
        updateCounters();
      });
    }
    if (styleSelect) styleSelect.addEventListener("change", redrawOverlay);
    if (exportBtn) {
      exportBtn.addEventListener("click", () => {
        window.StudioQuota.requireTask(exportFlattenedPdf);
      });
    }
  }

  document.addEventListener("DOMContentLoaded", initRedactor);
})();
