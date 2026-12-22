/**
 * iDownloadPDF Bill & Statement Studio (100% Client-Side)
 * - Mode 1: Multi-Bill / Receipt Photos -> Clean 1-up, 2-up, or 4-up A4 PDF Grid
 * - Mode 2: Digital PDF Bank Statement / Invoice Table -> Clean CSV / Excel Extractor
 */
(function () {
  "use strict";

  function initBillStudio() {
    const root = document.getElementById("billStudioRoot");
    if (!root) return;

    const workerSrc = root.dataset.pdfWorker;
    if (window.pdfjsLib && workerSrc) {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = workerSrc;
    }

    // Tab switcher
    const tabBtns = root.querySelectorAll("[data-bill-tab]");
    const tabPanels = root.querySelectorAll("[data-bill-panel]");
    const activateTab = (key) => {
      tabBtns.forEach((b) => b.classList.toggle("is-active", b.dataset.billTab === key));
      tabPanels.forEach((p) => {
        p.hidden = p.dataset.billPanel !== key;
      });
    };
    tabBtns.forEach((btn) => btn.addEventListener("click", () => activateTab(btn.dataset.billTab)));
    activateTab(root.dataset.defaultTab || "grid");

    /* ================================================= MODE 1: RECEIPTS GRID */
    const gridDrop = document.getElementById("billGridDrop");
    const gridInput = document.getElementById("billGridInput");
    const gridList = document.getElementById("billGridList");
    const gridLayout = document.getElementById("billGridLayout");
    const gridTitle = document.getElementById("billGridTitle");
    const gridExportBtn = document.getElementById("billGridExportBtn");
    const gridStatus = document.getElementById("billGridStatus");
    let receiptFiles = [];

    function renderReceiptList() {
      if (!gridList) return;
      gridList.innerHTML = "";
      receiptFiles.forEach((file, idx) => {
        const chip = document.createElement("div");
        chip.className = "d-flex align-items-center justify-content-between gap-2 p-2 px-3 rounded-3";
        chip.style.background = "var(--surface-muted)";
        chip.style.border = "1px solid var(--border-color)";
        chip.innerHTML = `<span class="small fw-semibold text-truncate">${idx + 1}. ${file.name}</span>
          <button type="button" class="btn btn-ghost btn-sm py-1 px-2" data-remove-idx="${idx}">Remove</button>`;
        gridList.appendChild(chip);
      });
      gridList.querySelectorAll("[data-remove-idx]").forEach((btn) => {
        btn.addEventListener("click", () => {
          receiptFiles.splice(parseInt(btn.dataset.removeIdx, 10), 1);
          renderReceiptList();
        });
      });
      if (gridExportBtn) gridExportBtn.disabled = receiptFiles.length === 0;
    }

    function addReceiptFiles(fileList) {
      Array.from(fileList || []).forEach((f) => {
        if (/^image\//.test(f.type) || /\.(jpg|jpeg|png|webp)$/i.test(f.name)) {
          receiptFiles.push(f);
        }
      });
      renderReceiptList();
    }

    if (gridDrop) {
      gridDrop.addEventListener("click", () => gridInput && gridInput.click());
      gridDrop.addEventListener("dragover", (e) => {
        e.preventDefault();
        gridDrop.classList.add("dragover");
      });
      gridDrop.addEventListener("dragleave", () => gridDrop.classList.remove("dragover"));
      gridDrop.addEventListener("drop", (e) => {
        e.preventDefault();
        gridDrop.classList.remove("dragover");
        addReceiptFiles(e.dataTransfer.files);
      });
    }
    if (gridInput) {
      gridInput.addEventListener("change", () => addReceiptFiles(gridInput.files));
    }

    async function imageFileToJpegBytes(file) {
      const bitmap = await createImageBitmap(file);
      const canvas = document.createElement("canvas");
      const maxDim = 1500;
      const scale = Math.min(1, maxDim / Math.max(bitmap.width, bitmap.height));
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const ctx = canvas.getContext("2d", { alpha: false });
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL("image/jpeg", 0.85);
      const raw = atob(dataUrl.split(",")[1]);
      const arr = new Uint8Array(raw.length);
      for (let i = 0; i < raw.length; i++) arr[i] = raw.charCodeAt(i);
      return arr;
    }

    async function exportBillsPdf() {
      if (!receiptFiles.length || !window.PDFLib) return;
      if (gridStatus) gridStatus.textContent = "Arranging receipts onto A4 sheets locally...";
      const perPage = parseInt(gridLayout ? gridLayout.value : "2", 10) || 2;
      const headerText = (gridTitle ? gridTitle.value.trim() : "") || "Expense Bills & Receipts";

      const { PDFDocument, StandardFonts, rgb } = window.PDFLib;
      const doc = await PDFDocument.create();
      const fontBold = await doc.embedFont(StandardFonts.HelveticaBold);

      const pageW = 595.28;
      const pageH = 841.89;
      const margin = 36;
      const topGap = 54;
      const cols = perPage === 4 ? 2 : 1;
      const rows = perPage === 1 ? 1 : 2;
      const cellW = (pageW - margin * 2 - (cols - 1) * 16) / cols;
      const cellH = (pageH - margin - topGap - (rows - 1) * 16) / rows;

      for (let i = 0; i < receiptFiles.length; i += perPage) {
        const page = doc.addPage([pageW, pageH]);
        page.drawText(headerText.replace(/[^\x20-\x7E]/g, " "), {
          x: margin,
          y: pageH - 34,
          size: 13,
          font: fontBold,
          color: rgb(0.06, 0.09, 0.16),
        });

        const slice = receiptFiles.slice(i, i + perPage);
        for (let idx = 0; idx < slice.length; idx++) {
          const jpgBytes = await imageFileToJpegBytes(slice[idx]);
          const img = await doc.embedJpg(jpgBytes);
          const col = idx % cols;
          const row = Math.floor(idx / cols);
          const boxX = margin + col * (cellW + 16);
          const boxY = pageH - topGap - (row + 1) * cellH - row * 16;

          const scale = Math.min((cellW - 12) / img.width, (cellH - 22) / img.height);
          const drawW = img.width * scale;
          const drawH = img.height * scale;
          const drawX = boxX + (cellW - drawW) / 2;
          const drawY = boxY + (cellH - drawH) / 2;

          page.drawRectangle({
            x: boxX,
            y: boxY,
            width: cellW,
            height: cellH,
            borderColor: rgb(0.86, 0.9, 0.94),
            borderWidth: 1,
          });
          page.drawImage(img, { x: drawX, y: drawY, width: drawW, height: drawH });
        }
      }

      const bytes = await doc.save();
      const blob = new Blob([bytes], { type: "application/pdf" });
      window.StudioQuota.triggerBlobDownload(blob, "combined_bills_a4_idownloadpdf.pdf");
      if (gridStatus) gridStatus.textContent = `Downloaded A4 PDF containing ${receiptFiles.length} bill(s). 0 bytes uploaded.`;
    }

    if (gridExportBtn) {
      gridExportBtn.addEventListener("click", () => {
        window.StudioQuota.requireTask(exportBillsPdf);
      });
    }

    /* ======================================== MODE 2: STATEMENT PDF -> CSV */
    const stmtDrop = document.getElementById("stmtDropzone");
    const stmtInput = document.getElementById("stmtFileInput");
    const stmtTableWrap = document.getElementById("stmtTableWrap");
    const stmtTbody = document.getElementById("stmtTableBody");
    const stmtStatus = document.getElementById("stmtStatus");
    const stmtCsvBtn = document.getElementById("stmtDownloadCsvBtn");
    const stmtXlsBtn = document.getElementById("stmtDownloadXlsBtn");
    let extractedRows = [];
    let stmtBaseName = "statement";

    async function parseStatementPdf(file) {
      if (!file || !window.pdfjsLib) return;
      stmtBaseName = file.name.replace(/\.pdf$/i, "");
      if (stmtStatus) stmtStatus.textContent = "Extracting table rows locally in browser...";
      extractedRows = [];

      const buf = await file.arrayBuffer();
      const pdf = await window.pdfjsLib.getDocument({ data: buf }).promise;

      for (let p = 1; p <= pdf.numPages; p++) {
        const page = await pdf.getPage(p);
        const content = await page.getTextContent();
        const buckets = new Map();

        content.items.forEach((item) => {
          const text = (item.str || "").trim();
          if (!text) return;
          const x = Math.round(item.transform[4]);
          const y = Math.round(item.transform[5] / 5) * 5; // cluster same horizontal row
          if (!buckets.has(y)) buckets.set(y, []);
          buckets.get(y).push({ x, text });
        });

        const sortedYs = Array.from(buckets.keys()).sort((a, b) => b - a);
        sortedYs.forEach((y) => {
          const items = buckets.get(y).sort((a, b) => a.x - b.x);
          // Merge closely adjacent text fragments into columns
          const cols = [];
          items.forEach((it) => {
            if (!cols.length || it.x - cols[cols.length - 1].lastX > 22) {
              cols.push({ text: it.text, lastX: it.x + it.text.length * 4.5 });
            } else {
              cols[cols.length - 1].text += " " + it.text;
              cols[cols.length - 1].lastX = it.x + it.text.length * 4.5;
            }
          });
          if (cols.length >= 2) {
            extractedRows.push(cols.map((c) => c.text.trim()));
          }
        });
      }

      if (stmtTbody) {
        stmtTbody.innerHTML = extractedRows
          .slice(0, 80)
          .map(
            (row) =>
              `<tr>${row
                .slice(0, 7)
                .map((cell) => `<td>${cell.replace(/</g, "&lt;")}</td>`)
                .join("")}</tr>`
          )
          .join("");
      }

      if (stmtTableWrap) stmtTableWrap.hidden = extractedRows.length === 0;
      if (stmtCsvBtn) stmtCsvBtn.disabled = extractedRows.length === 0;
      if (stmtXlsBtn) stmtXlsBtn.disabled = extractedRows.length === 0;
      if (stmtStatus) {
        stmtStatus.textContent =
          extractedRows.length > 0
            ? `Extracted ${extractedRows.length} structured rows across ${pdf.numPages} page(s) — ready to export as CSV or Excel.`
            : "No selectable text table found (this PDF may be a scanned image). Scanned AI OCR arrives in Phase 2.";
      }
    }

    function toCsv(rows) {
      return rows
        .map((r) =>
          r.map((cell) => `"${String(cell || "").replace(/"/g, '""')}"`).join(",")
        )
        .join("\r\n");
    }

    if (stmtDrop) {
      stmtDrop.addEventListener("click", () => stmtInput && stmtInput.click());
      stmtDrop.addEventListener("dragover", (e) => {
        e.preventDefault();
        stmtDrop.classList.add("dragover");
      });
      stmtDrop.addEventListener("dragleave", () => stmtDrop.classList.remove("dragover"));
      stmtDrop.addEventListener("drop", (e) => {
        e.preventDefault();
        stmtDrop.classList.remove("dragover");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) parseStatementPdf(e.dataTransfer.files[0]);
      });
    }
    if (stmtInput) {
      stmtInput.addEventListener("change", () => {
        if (stmtInput.files && stmtInput.files[0]) parseStatementPdf(stmtInput.files[0]);
      });
    }

    if (stmtCsvBtn) {
      stmtCsvBtn.addEventListener("click", () => {
        if (!extractedRows.length) return;
        window.StudioQuota.requireTask(() => {
          const blob = new Blob(["\uFEFF" + toCsv(extractedRows)], {
            type: "text/csv;charset=utf-8",
          });
          window.StudioQuota.triggerBlobDownload(blob, `${stmtBaseName}_extracted.csv`);
        });
      });
    }

    if (stmtXlsBtn) {
      stmtXlsBtn.addEventListener("click", () => {
        if (!extractedRows.length) return;
        window.StudioQuota.requireTask(() => {
          const htmlTable =
            `<html><head><meta charset="utf-8"></head><body><table>` +
            extractedRows
              .map(
                (r) =>
                  `<tr>${r
                    .map((c) => `<td>${String(c).replace(/</g, "&lt;")}</td>`)
                    .join("")}</tr>`
              )
              .join("") +
            `</table></body></html>`;
          const blob = new Blob([htmlTable], { type: "application/vnd.ms-excel" });
          window.StudioQuota.triggerBlobDownload(blob, `${stmtBaseName}_extracted.xls`);
        });
      });
    }
  }

  document.addEventListener("DOMContentLoaded", initBillStudio);
})();
