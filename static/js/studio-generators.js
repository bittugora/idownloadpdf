/**
 * iDownloadPDF Instant Form-to-PDF Vector Document Generators
 * Supports: HRA Rent Receipt, Freelance/GST Invoice, Resignation Letter,
 * Medical/Casual Leave Application, and 1-Page Exam Revision Cheat-Sheet.
 * Runs 100% locally in the browser using pdf-lib.
 */
(function () {
  "use strict";

  function esc(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function safeAscii(text) {
    return String(text || "")
      .replace(/₹/g, "INR ")
      .replace(/€/g, "EUR ")
      .replace(/£/g, "GBP ")
      .replace(/[—–]/g, "-")
      .replace(/[“”]/g, '"')
      .replace(/[‘’]/g, "'")
      .replace(/[^\x20-\x7E\n]/g, " ");
  }

  function wrapLines(text, maxChars) {
    const paragraphs = safeAscii(text).split(/\r?\n/);
    const lines = [];
    paragraphs.forEach((para) => {
      const words = para.split(/\s+/).filter(Boolean);
      if (!words.length) {
        lines.push("");
        return;
      }
      let current = "";
      words.forEach((word) => {
        if (!current) {
          current = word;
        } else if ((current + " " + word).length <= maxChars) {
          current += " " + word;
        } else {
          lines.push(current);
          current = word;
        }
      });
      if (current) lines.push(current);
    });
    return lines;
  }

  function initGenerators() {
    const root = document.getElementById("docGeneratorsStudio");
    if (!root) return;

    const tabs = root.querySelectorAll("[data-gen-tab]");
    const panels = root.querySelectorAll("[data-gen-panel]");
    const previewEl = document.getElementById("genLivePreview");
    const downloadBtn = document.getElementById("genDownloadPdfBtn");
    let activeKey = root.dataset.defaultTemplate || "hra";

    function val(id) {
      const el = document.getElementById(id);
      return el ? el.value.trim() : "";
    }

    function switchTab(key) {
      activeKey = key;
      tabs.forEach((b) => b.classList.toggle("is-active", b.dataset.genTab === key));
      panels.forEach((p) => {
        p.hidden = p.dataset.genPanel !== key;
      });
      renderPreview();
    }

    function parseInvoiceItems() {
      const raw = val("invItems");
      return raw
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const parts = line.split("|").map((s) => s.trim());
          const desc = parts[0] || "Service";
          const qty = parseFloat(parts[1] || "1") || 1;
          const rate = parseFloat(parts[2] || "0") || 0;
          return { desc, qty, rate, total: qty * rate };
        });
    }

    function renderPreview() {
      if (!previewEl) return;

      if (activeKey === "hra") {
        const cur = val("hraCurrency") || "INR";
        const amt = parseFloat(val("hraAmount") || "18000") || 0;
        previewEl.innerHTML = `
          <div style="border-bottom: 3px solid #00b894; padding-bottom: 12px; margin-bottom: 16px; display:flex; justify-content:space-between; align-items:flex-end;">
            <div>
              <div style="font-size: 0.7rem; letter-spacing: 0.12em; text-transform: uppercase; color: #008f72; font-weight: 700;">HRA Tax Exemption Receipt</div>
              <h2 style="margin: 2px 0 0; font-size: 1.45rem; font-weight: 800;">RENT RECEIPT</h2>
            </div>
            <div style="text-align:right; font-size:0.78rem; color:#475569;">
              <div><strong>Receipt #:</strong> ${esc(val("hraReceiptNo") || "RR-2026-01")}</div>
              <div><strong>Date:</strong> ${esc(val("hraDate") || new Date().toISOString().slice(0, 10))}</div>
            </div>
          </div>
          <p style="font-size:0.9rem; line-height:1.7;">
            Received a sum of <strong>${esc(cur)} ${amt.toLocaleString()}</strong> from
            <strong>${esc(val("hraTenant") || "Aarav Sharma")}</strong> towards the monthly house rent of property situated at
            <strong>${esc(val("hraAddress") || "Flat 402, Emerald Residency, Bengaluru")}</strong> for the period
            <strong>${esc(val("hraPeriod") || "April 2026 - June 2026")}</strong>.
          </p>
          <div style="margin: 18px 0; padding: 12px 14px; background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; display:grid; grid-template-columns:1fr 1fr; gap:10px; font-size:0.8rem;">
            <div><strong>Landlord Name:</strong><br>${esc(val("hraLandlord") || "Rajesh Verma")}</div>
            <div><strong>Landlord PAN:</strong><br>${esc(val("hraPan") || "ABCDE1234F")}</div>
            <div><strong>Payment Mode:</strong><br>${esc(val("hraMode") || "Bank Transfer / UPI")}</div>
            <div><strong>Total Amount:</strong><br><strong style="color:#008f72;">${esc(cur)} ${amt.toLocaleString()}</strong></div>
          </div>
          <div style="margin-top: 38px; display:flex; justify-content:space-between; align-items:flex-end;">
            <div style="width:92px; height:62px; border:1px dashed #94a3b8; display:grid; place-items:center; font-size:0.68rem; color:#64748b; text-align:center;">Revenue<br>Stamp</div>
            <div style="text-align:right;">
              <div style="width:170px; border-top:1px solid #0f172a; padding-top:6px; font-size:0.78rem; font-weight:700;">Landlord Signature</div>
              <div style="font-size:0.74rem; color:#64748b;">${esc(val("hraLandlord") || "Rajesh Verma")}</div>
            </div>
          </div>
        `;
      } else if (activeKey === "invoice") {
        const cur = val("invCurrency") || "INR";
        const items = parseInvoiceItems();
        const subtotal = items.reduce((s, i) => s + i.total, 0);
        const taxPct = parseFloat(val("invTax") || "18") || 0;
        const taxAmt = subtotal * (taxPct / 100);
        const grand = subtotal + taxAmt;

        previewEl.innerHTML = `
          <div style="display:flex; justify-content:space-between; border-bottom:3px solid #0b5fff; padding-bottom:12px; margin-bottom:16px;">
            <div>
              <h2 style="margin:0; font-size:1.35rem; font-weight:800;">${esc(val("invFrom") || "Studio PixelCraft")}</h2>
              <div style="font-size:0.76rem; color:#475569;">${esc(val("invFromSub") || "GSTIN: 29ABCDE1234F1Z5 · hello@studio.in")}</div>
            </div>
            <div style="text-align:right;">
              <div style="font-size:1.15rem; font-weight:800; color:#0b5fff;">INVOICE</div>
              <div style="font-size:0.75rem; color:#475569;">#${esc(val("invNo") || "INV-2026-104")} · Due ${esc(val("invDue") || "Net 15")}</div>
            </div>
          </div>
          <div style="margin-bottom:14px; font-size:0.8rem;">
            <div style="font-size:0.68rem; text-transform:uppercase; color:#64748b; font-weight:700;">Billed To</div>
            <strong>${esc(val("invClient") || "Acme Technologies Pvt Ltd")}</strong><br>
            <span style="color:#475569;">${esc(val("invClientAddr") || "Indiranagar, Bengaluru, India")}</span>
          </div>
          <table style="width:100%; border-collapse:collapse; font-size:0.78rem; margin-bottom:14px;">
            <thead>
              <tr style="background:#f1f5f9; text-align:left;">
                <th style="padding:7px;">Description</th>
                <th style="padding:7px; text-align:right;">Qty</th>
                <th style="padding:7px; text-align:right;">Rate</th>
                <th style="padding:7px; text-align:right;">Total</th>
              </tr>
            </thead>
            <tbody>
              ${items
                .map(
                  (it) => `<tr style="border-bottom:1px solid #e2e8f0;">
                    <td style="padding:7px;">${esc(it.desc)}</td>
                    <td style="padding:7px; text-align:right;">${it.qty}</td>
                    <td style="padding:7px; text-align:right;">${esc(cur)} ${it.rate.toLocaleString()}</td>
                    <td style="padding:7px; text-align:right; font-weight:600;">${esc(cur)} ${it.total.toLocaleString()}</td>
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
          <div style="margin-left:auto; width:220px; font-size:0.8rem; display:grid; gap:4px;">
            <div style="display:flex; justify-content:space-between;"><span>Subtotal</span><strong>${esc(cur)} ${subtotal.toLocaleString()}</strong></div>
            <div style="display:flex; justify-content:space-between;"><span>Tax / GST (${taxPct}%)</span><strong>${esc(cur)} ${taxAmt.toFixed(2)}</strong></div>
            <div style="display:flex; justify-content:space-between; border-top:2px solid #0f172a; padding-top:6px; font-size:0.95rem;">
              <strong>Total Due</strong><strong style="color:#008f72;">${esc(cur)} ${grand.toFixed(2)}</strong>
            </div>
          </div>
          <div style="margin-top:20px; padding-top:10px; border-top:1px solid #e2e8f0; font-size:0.75rem; color:#475569;">
            <strong>Payment Notes:</strong> ${esc(val("invNotes") || "UPI: studio@upi · Bank transfer preferred within 15 days.")}
          </div>
        `;
      } else if (activeKey === "resignation") {
        const tone = val("resTone") || "grateful";
        const bodyMap = {
          formal: `Please accept this letter as formal notification that I am resigning from my position as ${val("resRole") || "Senior Engineer"} at ${val("resCompany") || "TechCorp Solutions"}. My final working day will be ${val("resLastDay") || "2027-01-20"}, in accordance with my notice period.`,
          grateful: `I am writing to formally resign from my role as ${val("resRole") || "Senior Engineer"} at ${val("resCompany") || "TechCorp Solutions"}, effective ${val("resLastDay") || "2027-01-20"}. Thank you sincerely for the opportunities, mentorship and growth I have experienced with the team.`,
          concise: `This letter serves as formal notice of my resignation as ${val("resRole") || "Senior Engineer"} at ${val("resCompany") || "TechCorp Solutions"}. My last day of employment will be ${val("resLastDay") || "2027-01-20"}.`,
        };
        previewEl.innerHTML = `
          <div style="margin-bottom:18px; font-size:0.8rem; color:#475569;">${esc(val("resDate") || new Date().toISOString().slice(0, 10))}</div>
          <div style="margin-bottom:16px; font-size:0.84rem;">
            <strong>To,</strong><br>${esc(val("resManager") || "Priya Mehta")}<br>${esc(val("resCompany") || "TechCorp Solutions")}
          </div>
          <h3 style="font-size:0.98rem; font-weight:800; margin-bottom:12px;">Subject: Resignation from the post of ${esc(val("resRole") || "Senior Engineer")}</h3>
          <p>Dear ${esc(val("resManager") || "Priya Mehta")},</p>
          <p>${esc(bodyMap[tone] || bodyMap.grateful)}</p>
          <p>During my remaining notice period, I am committed to documenting my workflows and ensuring a smooth, uninterrupted handover of all responsibilities.</p>
          <p style="margin-top:26px;">Sincerely,<br><strong>${esc(val("resName") || "Rohan Kapoor")}</strong><br><span style="font-size:0.78rem; color:#64748b;">${esc(val("resEmail") || "rohan@example.com")}</span></p>
        `;
      } else if (activeKey === "leave") {
        previewEl.innerHTML = `
          <div style="margin-bottom:14px; font-size:0.8rem; color:#475569;">${esc(new Date().toISOString().slice(0, 10))}</div>
          <div style="margin-bottom:14px; font-size:0.84rem;">
            <strong>To,</strong><br>${esc(val("lvRecipient") || "HR Manager / Head of Department")}<br>${esc(val("lvOrg") || "Apex University / Organization")}
          </div>
          <h3 style="font-size:0.98rem; font-weight:800; margin-bottom:12px;">Subject: Application for ${esc(val("lvType") || "Medical Leave")}</h3>
          <p>Respected Sir/Madam,</p>
          <p>I am writing to request <strong>${esc(val("lvType") || "Medical Leave")}</strong> from <strong>${esc(val("lvFrom") || "2026-12-22")}</strong> to <strong>${esc(val("lvTo") || "2026-12-25")}</strong> due to ${esc(val("lvReason") || "fever and doctor-advised rest")}.</p>
          <p>I will ensure any pending deliverables are coordinated smoothly and remain reachable for urgent queries at <strong>${esc(val("lvContact") || "+91 98765 00000")}</strong>.</p>
          <p style="margin-top:24px;">Thank you for your understanding.<br><br>Yours sincerely,<br><strong>${esc(val("lvName") || "Ananya Verma")}</strong><br><span style="font-size:0.78rem; color:#64748b;">${esc(val("lvId") || "ID / Roll No: EMP-204")}</span></p>
        `;
      } else if (activeKey === "revision") {
        const lines = (val("revNotes") || "").split(/\r?\n/).filter((l) => l.trim());
        const htmlNotes = lines
          .map((line) => {
            if (line.startsWith("##")) {
              return `<h4 style="margin:12px 0 4px; font-size:0.88rem; color:#008f72; border-bottom:1px solid #e2e8f0; padding-bottom:2px;">${esc(line.replace(/^##\s*/, ""))}</h4>`;
            }
            if (line.startsWith("-")) {
              return `<div style="padding-left:12px; font-size:0.8rem; margin-bottom:3px;">• ${esc(line.replace(/^-\s*/, ""))}</div>`;
            }
            return `<p style="font-size:0.8rem; margin:4px 0;">${esc(line)}</p>`;
          })
          .join("");
        previewEl.innerHTML = `
          <div style="border-bottom:3px solid #00b894; padding-bottom:10px; margin-bottom:12px;">
            <div style="font-size:0.68rem; text-transform:uppercase; letter-spacing:0.1em; color:#0b5fff; font-weight:700;">${esc(val("revExam") || "1-Page Quick Revision Sheet")}</div>
            <h2 style="margin:2px 0 0; font-size:1.35rem; font-weight:800;">${esc(val("revTitle") || "Physics — Optics & Wave Formulas")}</h2>
          </div>
          <div>${htmlNotes || "<p>Paste notes with ## headings and - bullet points...</p>"}</div>
        `;
      }
    }

    async function exportVectorPdf() {
      if (!window.PDFLib) return;
      const { PDFDocument, StandardFonts, rgb } = window.PDFLib;
      const doc = await PDFDocument.create();
      let page = doc.addPage([595.28, 841.89]); // A4
      const fontRegular = await doc.embedFont(StandardFonts.Helvetica);
      const fontBold = await doc.embedFont(StandardFonts.HelveticaBold);

      const emerald = rgb(0, 0.56, 0.45);
      const cobalt = rgb(0.04, 0.37, 0.95);
      const ink = rgb(0.06, 0.09, 0.16);
      const muted = rgb(0.35, 0.42, 0.52);
      const lineGrey = rgb(0.86, 0.89, 0.94);

      let y = 790;
      const left = 50;
      const ensureSpace = (needed = 40) => {
        if (y - needed < 55) {
          page = doc.addPage([595.28, 841.89]);
          y = 790;
        }
      };

      const drawParagraph = (text, size = 10.5, font = fontRegular, color = ink, maxChars = 84) => {
        wrapLines(text, maxChars).forEach((ln) => {
          ensureSpace(size + 8);
          if (ln) page.drawText(ln, { x: left, y, size, font, color });
          y -= size + 5;
        });
      };

      let filename = `idownloadpdf_${activeKey}.pdf`;

      if (activeKey === "hra") {
        filename = `HRA_Rent_Receipt_${(val("hraReceiptNo") || "2026").replace(/\W+/g, "_")}.pdf`;
        page.drawText("HRA TAX EXEMPTION RECEIPT", { x: left, y, size: 9, font: fontBold, color: emerald });
        y -= 24;
        page.drawText("RENT RECEIPT", { x: left, y, size: 22, font: fontBold, color: ink });
        page.drawText(safeAscii(`Receipt #: ${val("hraReceiptNo") || "RR-2026-01"}`), { x: 390, y: y + 10, size: 10, font: fontBold, color: ink });
        page.drawText(safeAscii(`Date: ${val("hraDate") || new Date().toISOString().slice(0, 10)}`), { x: 390, y: y - 5, size: 10, font: fontRegular, color: muted });
        y -= 14;
        page.drawLine({ start: { x: left, y }, end: { x: 545, y }, thickness: 2.5, color: emerald });
        y -= 28;

        const cur = val("hraCurrency") || "INR";
        const amt = (parseFloat(val("hraAmount") || "18000") || 0).toLocaleString();
        drawParagraph(
          `Received a sum of ${cur} ${amt} from ${val("hraTenant") || "Aarav Sharma"} towards the house rent of the property situated at ${val("hraAddress") || "Flat 402, Emerald Residency, Bengaluru"} for the period ${val("hraPeriod") || "April 2026 - June 2026"}.`,
          11.5,
          fontRegular,
          ink,
          78
        );
        y -= 16;
        page.drawRectangle({ x: left, y: y - 78, width: 495, height: 84, color: rgb(0.97, 0.98, 0.99), borderColor: lineGrey, borderWidth: 1 });
        page.drawText(safeAscii(`Landlord Name: ${val("hraLandlord") || "Rajesh Verma"}`), { x: left + 16, y: y - 22, size: 10.5, font: fontBold, color: ink });
        page.drawText(safeAscii(`Landlord PAN: ${val("hraPan") || "ABCDE1234F"}`), { x: left + 270, y: y - 22, size: 10.5, font: fontBold, color: ink });
        page.drawText(safeAscii(`Payment Mode: ${val("hraMode") || "Bank Transfer / UPI"}`), { x: left + 16, y: y - 50, size: 10.5, font: fontRegular, color: muted });
        page.drawText(safeAscii(`Amount Paid: ${cur} ${amt}`), { x: left + 270, y: y - 50, size: 11, font: fontBold, color: emerald });

        y -= 145;
        page.drawRectangle({ x: left, y: y - 50, width: 88, height: 58, borderColor: muted, borderWidth: 1 });
        page.drawText("Revenue", { x: left + 22, y: y - 18, size: 8.5, font: fontRegular, color: muted });
        page.drawText("Stamp", { x: left + 28, y: y - 32, size: 8.5, font: fontRegular, color: muted });

        page.drawLine({ start: { x: 380, y: y - 20 }, end: { x: 545, y: y - 20 }, thickness: 1, color: ink });
        page.drawText("Landlord Signature", { x: 410, y: y - 35, size: 9.5, font: fontBold, color: ink });
        page.drawText(safeAscii(val("hraLandlord") || "Rajesh Verma"), { x: 410, y: y - 49, size: 9, font: fontRegular, color: muted });
      } else if (activeKey === "invoice") {
        filename = `Invoice_${(val("invNo") || "INV-104").replace(/\W+/g, "_")}.pdf`;
        const cur = val("invCurrency") || "INR";
        const items = parseInvoiceItems();
        const subtotal = items.reduce((s, i) => s + i.total, 0);
        const taxPct = parseFloat(val("invTax") || "18") || 0;
        const taxAmt = subtotal * (taxPct / 100);
        const grand = subtotal + taxAmt;

        page.drawText(safeAscii(val("invFrom") || "Studio PixelCraft"), { x: left, y, size: 18, font: fontBold, color: ink });
        page.drawText("INVOICE", { x: 460, y, size: 18, font: fontBold, color: cobalt });
        y -= 16;
        page.drawText(safeAscii(val("invFromSub") || "GSTIN: 29ABCDE1234F1Z5"), { x: left, y, size: 9.5, font: fontRegular, color: muted });
        page.drawText(safeAscii(`#${val("invNo") || "INV-2026-104"} | Due ${val("invDue") || "Net 15"}`), { x: 390, y, size: 9.5, font: fontRegular, color: muted });
        y -= 14;
        page.drawLine({ start: { x: left, y }, end: { x: 545, y }, thickness: 2.5, color: cobalt });
        y -= 24;

        page.drawText("BILLED TO", { x: left, y, size: 8.5, font: fontBold, color: muted });
        y -= 15;
        page.drawText(safeAscii(val("invClient") || "Acme Technologies Pvt Ltd"), { x: left, y, size: 11.5, font: fontBold, color: ink });
        y -= 15;
        page.drawText(safeAscii(val("invClientAddr") || "Indiranagar, Bengaluru"), { x: left, y, size: 10, font: fontRegular, color: muted });
        y -= 28;

        // Table Header
        page.drawRectangle({ x: left, y: y - 6, width: 495, height: 24, color: rgb(0.95, 0.96, 0.98) });
        page.drawText("Description", { x: left + 8, y: y + 2, size: 9.5, font: fontBold, color: ink });
        page.drawText("Qty", { x: 330, y: y + 2, size: 9.5, font: fontBold, color: ink });
        page.drawText("Rate", { x: 385, y: y + 2, size: 9.5, font: fontBold, color: ink });
        page.drawText("Amount", { x: 470, y: y + 2, size: 9.5, font: fontBold, color: ink });
        y -= 24;

        items.forEach((it) => {
          ensureSpace(30);
          page.drawText(safeAscii(it.desc).slice(0, 44), { x: left + 8, y, size: 10, font: fontRegular, color: ink });
          page.drawText(String(it.qty), { x: 330, y, size: 10, font: fontRegular, color: ink });
          page.drawText(safeAscii(`${cur} ${it.rate.toLocaleString()}`), { x: 385, y, size: 10, font: fontRegular, color: ink });
          page.drawText(safeAscii(`${cur} ${it.total.toLocaleString()}`), { x: 470, y, size: 10, font: fontBold, color: ink });
          y -= 8;
          page.drawLine({ start: { x: left, y }, end: { x: 545, y }, thickness: 0.7, color: lineGrey });
          y -= 16;
        });

        y -= 10;
        page.drawText("Subtotal:", { x: 375, y, size: 10, font: fontRegular, color: muted });
        page.drawText(safeAscii(`${cur} ${subtotal.toLocaleString()}`), { x: 465, y, size: 10, font: fontBold, color: ink });
        y -= 16;
        page.drawText(`Tax / GST (${taxPct}%):`, { x: 375, y, size: 10, font: fontRegular, color: muted });
        page.drawText(safeAscii(`${cur} ${taxAmt.toFixed(2)}`), { x: 465, y, size: 10, font: fontBold, color: ink });
        y -= 12;
        page.drawLine({ start: { x: 370, y }, end: { x: 545, y }, thickness: 1.5, color: ink });
        y -= 18;
        page.drawText("Total Due:", { x: 375, y, size: 12, font: fontBold, color: ink });
        page.drawText(safeAscii(`${cur} ${grand.toFixed(2)}`), { x: 460, y, size: 12, font: fontBold, color: emerald });
        y -= 36;
        drawParagraph(`Payment Notes: ${val("invNotes") || "Bank transfer / UPI within 15 days."}`, 9.5, fontRegular, muted, 90);
      } else if (activeKey === "resignation") {
        filename = `Resignation_Letter_${(val("resName") || "Letter").replace(/\W+/g, "_")}.pdf`;
        const tone = val("resTone") || "grateful";
        const introMap = {
          formal: `Please accept this letter as formal notification that I am resigning from my position as ${val("resRole") || "Senior Engineer"} at ${val("resCompany") || "TechCorp Solutions"}. My final working day will be ${val("resLastDay") || "2027-01-20"}.`,
          grateful: `I am writing to formally resign from my role as ${val("resRole") || "Senior Engineer"} at ${val("resCompany") || "TechCorp Solutions"}, effective ${val("resLastDay") || "2027-01-20"}. Thank you sincerely for the opportunities and mentorship I have experienced with the team.`,
          concise: `This letter serves as formal notice of my resignation as ${val("resRole") || "Senior Engineer"} at ${val("resCompany") || "TechCorp Solutions"}. My last working day will be ${val("resLastDay") || "2027-01-20"}.`,
        };
        drawParagraph(val("resDate") || new Date().toISOString().slice(0, 10), 10, fontRegular, muted);
        y -= 10;
        drawParagraph(`To,\n${val("resManager") || "Priya Mehta"}\n${val("resCompany") || "TechCorp Solutions"}`, 11, fontBold, ink);
        y -= 10;
        drawParagraph(`Subject: Resignation from the post of ${val("resRole") || "Senior Engineer"}`, 11.5, fontBold, ink);
        y -= 8;
        drawParagraph(`Dear ${val("resManager") || "Priya Mehta"},`, 11, fontRegular, ink);
        y -= 6;
        drawParagraph(introMap[tone] || introMap.grateful, 11, fontRegular, ink, 82);
        y -= 6;
        drawParagraph("During my notice period, I am fully committed to documenting all ongoing projects and ensuring a smooth transition for the team.", 11, fontRegular, ink, 82);
        y -= 24;
        drawParagraph(`Sincerely,\n${val("resName") || "Rohan Kapoor"}\n${val("resEmail") || "rohan@example.com"}`, 11, fontBold, ink);
      } else if (activeKey === "leave") {
        filename = `Leave_Application_${(val("lvName") || "Application").replace(/\W+/g, "_")}.pdf`;
        drawParagraph(new Date().toISOString().slice(0, 10), 10, fontRegular, muted);
        y -= 10;
        drawParagraph(`To,\n${val("lvRecipient") || "HR Manager"}\n${val("lvOrg") || "Organization"}`, 11, fontBold, ink);
        y -= 10;
        drawParagraph(`Subject: Application for ${val("lvType") || "Medical Leave"}`, 11.5, fontBold, ink);
        y -= 8;
        drawParagraph("Respected Sir/Madam,", 11, fontRegular, ink);
        y -= 6;
        drawParagraph(
          `I am writing to kindly request ${val("lvType") || "Medical Leave"} from ${val("lvFrom") || "2026-12-22"} to ${val("lvTo") || "2026-12-25"} due to ${val("lvReason") || "doctor-advised rest"}.`,
          11,
          fontRegular,
          ink,
          82
        );
        y -= 6;
        drawParagraph(
          `I will ensure my responsibilities are covered and can be reached for urgent matters at ${val("lvContact") || "+91 98765 00000"}.`,
          11,
          fontRegular,
          ink,
          82
        );
        y -= 24;
        drawParagraph(`Yours sincerely,\n${val("lvName") || "Ananya Verma"}\n${val("lvId") || "EMP-204"}`, 11, fontBold, ink);
      } else if (activeKey === "revision") {
        filename = `Revision_Sheet_${(val("revTitle") || "Notes").replace(/\W+/g, "_")}.pdf`;
        page.drawText(safeAscii((val("revExam") || "1-PAGE REVISION SHEET").toUpperCase()), { x: left, y, size: 9, font: fontBold, color: cobalt });
        y -= 22;
        page.drawText(safeAscii(val("revTitle") || "Exam Revision Sheet"), { x: left, y, size: 19, font: fontBold, color: ink });
        y -= 12;
        page.drawLine({ start: { x: left, y }, end: { x: 545, y }, thickness: 2.5, color: emerald });
        y -= 22;

        const lines = (val("revNotes") || "").split(/\r?\n/);
        lines.forEach((raw) => {
          const ln = raw.trim();
          if (!ln) {
            y -= 6;
            return;
          }
          if (ln.startsWith("##")) {
            y -= 4;
            drawParagraph(ln.replace(/^##\s*/, ""), 12.5, fontBold, emerald, 76);
          } else if (ln.startsWith("-")) {
            drawParagraph(`* ${ln.replace(/^-\s*/, "")}`, 10.2, fontRegular, ink, 88);
          } else {
            drawParagraph(ln, 10.2, fontRegular, ink, 88);
          }
        });
      }

      const bytes = await doc.save();
      const blob = new Blob([bytes], { type: "application/pdf" });
      window.StudioQuota.triggerBlobDownload(blob, filename);
    }

    tabs.forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.genTab));
    });
    root.querySelectorAll("input, textarea, select").forEach((el) => {
      el.addEventListener("input", renderPreview);
      el.addEventListener("change", renderPreview);
    });
    if (downloadBtn) {
      downloadBtn.addEventListener("click", () => {
        window.StudioQuota.requireTask(exportVectorPdf);
      });
    }

    switchTab(activeKey);
  }

  document.addEventListener("DOMContentLoaded", initGenerators);
})();
