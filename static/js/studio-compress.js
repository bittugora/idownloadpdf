/**
 * iDownloadPDF Client-Side Exact-KB PDF Compressor
 * Uses vendored PDF.js + pdf-lib + adaptive Canvas JPEG downsampling binary search
 * strictly inside the user's browser (0 bytes uploaded).
 */
(function () {
  "use strict";

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "—";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function dataUrlToUint8(dataUrl) {
    const base64 = dataUrl.split(",")[1];
    const raw = atob(base64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    return bytes;
  }

  async function buildPdfAtSetting(pdfDocJs, scale, quality) {
    const outDoc = await window.PDFLib.PDFDocument.create();
    const totalPages = pdfDocJs.numPages;
    let firstPreviewUrl = null;

    for (let p = 1; p <= totalPages; p++) {
      const page = await pdfDocJs.getPage(p);
      const baseViewport = page.getViewport({ scale: 1 });
      const renderViewport = page.getViewport({ scale });
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.floor(renderViewport.width));
      canvas.height = Math.max(1, Math.floor(renderViewport.height));
      const ctx = canvas.getContext("2d", { alpha: false });
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      await page.render({ canvasContext: ctx, viewport: renderViewport }).promise;
      const jpegUrl = canvas.toDataURL("image/jpeg", quality);
      if (p === 1) firstPreviewUrl = jpegUrl;

      const jpgImage = await outDoc.embedJpg(dataUrlToUint8(jpegUrl));
      const outPage = outDoc.addPage([baseViewport.width, baseViewport.height]);
      outPage.drawImage(jpgImage, {
        x: 0,
        y: 0,
        width: baseViewport.width,
        height: baseViewport.height,
      });
    }

    const pdfBytes = await outDoc.save({ useObjectStreams: true });
    return { pdfBytes, firstPreviewUrl };
  }

  function initCompressor() {
    const root = document.getElementById("exactKbStudio");
    if (!root) return;

    const dropzone = document.getElementById("kbDropzone");
    const fileInput = document.getElementById("kbFileInput");
    const targetInput = document.getElementById("kbTargetInput");
    const targetSlider = document.getElementById("kbTargetSlider");
    const presetButtons = root.querySelectorAll("[data-kb-preset]");
    const fileCard = document.getElementById("kbFileCard");
    const fileNameEl = document.getElementById("kbFileName");
    const fileOrigSizeEl = document.getElementById("kbOrigSize");
    const compressBtn = document.getElementById("kbCompressBtn");
    const progressWrap = document.getElementById("kbProgressWrap");
    const progressBar = document.getElementById("kbProgressBar");
    const progressLabel = document.getElementById("kbProgressLabel");
    const resultCard = document.getElementById("kbResultCard");
    const resOrig = document.getElementById("kbResOrig");
    const resNew = document.getElementById("kbResNew");
    const resSaved = document.getElementById("kbResSaved");
    const resNote = document.getElementById("kbResNote");
    const previewImg = document.getElementById("kbPreviewImg");
    const downloadBtn = document.getElementById("kbDownloadBtn");
    const errorBox = document.getElementById("kbErrorBox");

    let selectedFile = null;
    let compressedBlob = null;
    let outputFilename = "compressed.pdf";

    const workerSrc = root.dataset.pdfWorker;
    if (window.pdfjsLib && workerSrc) {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = workerSrc;
    }

    function setTargetKb(val) {
      const clamped = Math.max(20, Math.min(5000, parseInt(val, 10) || 100));
      if (targetInput) targetInput.value = String(clamped);
      if (targetSlider) targetSlider.value = String(Math.min(1000, clamped));
      presetButtons.forEach((btn) => {
        btn.classList.toggle("is-active", parseInt(btn.dataset.kbPreset, 10) === clamped);
      });
    }

    presetButtons.forEach((btn) => {
      btn.addEventListener("click", () => setTargetKb(btn.dataset.kbPreset));
    });
    if (targetInput) {
      targetInput.addEventListener("input", () => setTargetKb(targetInput.value));
    }
    if (targetSlider) {
      targetSlider.addEventListener("input", () => setTargetKb(targetSlider.value));
    }

    function showError(msg) {
      if (!errorBox) return;
      errorBox.textContent = msg;
      errorBox.hidden = !msg;
    }

    function handleFile(file) {
      showError("");
      if (!file) return;
      if (!/\.pdf$/i.test(file.name) && file.type !== "application/pdf") {
        showError("Please select a valid PDF file.");
        return;
      }
      selectedFile = file;
      compressedBlob = null;
      if (resultCard) resultCard.hidden = true;
      if (fileCard) fileCard.hidden = false;
      if (fileNameEl) fileNameEl.textContent = file.name;
      if (fileOrigSizeEl) fileOrigSizeEl.textContent = formatBytes(file.size);
      if (compressBtn) compressBtn.disabled = false;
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
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
          handleFile(e.dataTransfer.files[0]);
        }
      });
    }
    if (fileInput) {
      fileInput.addEventListener("change", () => {
        if (fileInput.files && fileInput.files[0]) handleFile(fileInput.files[0]);
      });
    }

    async function runCompression() {
      if (!selectedFile) return;
      if (!window.pdfjsLib || !window.PDFLib) {
        showError("Local PDF engine is still loading. Please wait 2 seconds and try again.");
        return;
      }

      showError("");
      const targetKb = Math.max(20, parseInt(targetInput.value, 10) || 100);
      const targetBytes = targetKb * 1024;

      if (compressBtn) compressBtn.disabled = true;
      if (resultCard) resultCard.hidden = true;
      if (progressWrap) progressWrap.hidden = false;

      const setProgress = (pct, msg) => {
        if (progressBar) progressBar.style.width = `${pct}%`;
        if (progressLabel) progressLabel.textContent = msg;
      };

      try {
        setProgress(12, "Reading PDF locally in browser RAM (0 bytes uploaded)...");
        const arrayBuf = await selectedFile.arrayBuffer();

        if (selectedFile.size <= targetBytes) {
          setProgress(100, "Already under target KB!");
          compressedBlob = new Blob([arrayBuf], { type: "application/pdf" });
          outputFilename = selectedFile.name.replace(/\.pdf$/i, `_${targetKb}kb.pdf`);
          if (resOrig) resOrig.textContent = formatBytes(selectedFile.size);
          if (resNew) resNew.textContent = formatBytes(selectedFile.size);
          if (resSaved) resSaved.textContent = "Already ≤ target";
          if (resNote) {
            resNote.textContent = `Your file (${formatBytes(selectedFile.size)}) is already strictly under ${targetKb} KB.`;
          }
          if (previewImg) previewImg.hidden = true;
          if (resultCard) resultCard.hidden = false;
          if (compressBtn) compressBtn.disabled = false;
          return;
        }

        const pdfDocJs = await window.pdfjsLib.getDocument({ data: arrayBuf }).promise;
        setProgress(25, `Loaded ${pdfDocJs.numPages} page(s). Running adaptive target-${targetKb}KB solver...`);

        // Candidate ladder from high sharpness down to ultra-compact
        const ladder = [
          { scale: 1.5, quality: 0.78 },
          { scale: 1.35, quality: 0.68 },
          { scale: 1.2, quality: 0.58 },
          { scale: 1.05, quality: 0.5 },
          { scale: 0.95, quality: 0.42 },
          { scale: 0.85, quality: 0.35 },
          { scale: 0.72, quality: 0.28 },
          { scale: 0.62, quality: 0.22 },
          { scale: 0.52, quality: 0.16 },
        ];

        let best = null;
        let smallest = null;
        let low = 0;
        let high = ladder.length - 1;
        let step = 0;

        // Binary search the sharpest ladder rung that lands <= targetBytes
        while (low <= high) {
          step += 1;
          const mid = Math.floor((low + high) / 2);
          const cfg = ladder[mid];
          setProgress(
            Math.min(92, 30 + step * 15),
            `Pass ${step}: testing ${Math.round(cfg.scale * 72)} DPI @ ${Math.round(cfg.quality * 100)}% quality...`
          );
          const attempt = await buildPdfAtSetting(pdfDocJs, cfg.scale, cfg.quality);
          const size = attempt.pdfBytes.byteLength;

          if (!smallest || size < smallest.pdfBytes.byteLength) {
            smallest = { ...attempt, cfg };
          }
          if (size <= targetBytes) {
            best = { ...attempt, cfg };
            high = mid - 1; // try sharper!
          } else {
            low = mid + 1; // need smaller
          }
        }

        const winner = best || smallest;
        setProgress(100, "Local compression complete!");

        compressedBlob = new Blob([winner.pdfBytes], { type: "application/pdf" });
        const baseName = selectedFile.name.replace(/\.pdf$/i, "");
        outputFilename = `${baseName}_${targetKb}kb_idownloadpdf.pdf`;

        const savedPct = Math.max(
          0,
          Math.round(((selectedFile.size - compressedBlob.size) / selectedFile.size) * 100)
        );
        if (resOrig) resOrig.textContent = formatBytes(selectedFile.size);
        if (resNew) resNew.textContent = formatBytes(compressedBlob.size);
        if (resSaved) resSaved.textContent = `-${savedPct}%`;
        if (resNote) {
          resNote.textContent = best
            ? `Hit target strictly under ${targetKb} KB at ${Math.round(winner.cfg.scale * 72)} DPI (${Math.round(winner.cfg.quality * 100)}% quality). 0 bytes uploaded.`
            : `Compressed to minimum practical size (${formatBytes(compressedBlob.size)}) across ${pdfDocJs.numPages} page(s). Tip: split pages for ultra-tiny limits.`;
        }
        if (previewImg && winner.firstPreviewUrl) {
          previewImg.src = winner.firstPreviewUrl;
          previewImg.hidden = false;
        }
        if (resultCard) resultCard.hidden = false;
      } catch (err) {
        console.error(err);
        showError("Could not compress this PDF locally. If it is password-protected, unlock it first under All Tools → Unlock PDF.");
      } finally {
        if (compressBtn) compressBtn.disabled = false;
      }
    }

    if (compressBtn) {
      compressBtn.addEventListener("click", runCompression);
    }

    if (downloadBtn) {
      downloadBtn.addEventListener("click", () => {
        if (!compressedBlob) return;
        window.StudioQuota.requireTask(() => {
          window.StudioQuota.triggerBlobDownload(compressedBlob, outputFilename);
        });
      });
    }

    setTargetKb(root.dataset.defaultKb || "100");
  }

  document.addEventListener("DOMContentLoaded", initCompressor);
})();
