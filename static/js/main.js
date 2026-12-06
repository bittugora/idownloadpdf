/** Shared interaction helpers for both page shells. */
(function () {
  'use strict';

  const overlayPattern = /(modal|overlay|processing)/i;

  function isVisible(element) {
    if (!element || element.hidden) return false;
    const style = window.getComputedStyle(element);
    return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0';
  }

  // Only overlay *roots* count. Matching every element whose id contains
  // "modal" (e.g. #shareModalTitle) used to lock page scrolling permanently.
  const OVERLAY_SELECTOR =
    '[role="dialog"], dialog, .modal, .overlay, .processing-overlay, [id$="Modal"], [id$="modal"]';

  function isOverlayRoot(element) {
    const parent = element.parentElement;
    return !(parent && parent.closest(OVERLAY_SELECTOR));
  }

  function visibleOverlays() {
    return [...document.querySelectorAll(OVERLAY_SELECTOR)].filter(
      (element) => isVisible(element) && isOverlayRoot(element)
    );
  }

  function syncScrollLock() {
    document.documentElement.classList.toggle('has-open-overlay', visibleOverlays().length > 0);
  }

  function prepareDialogs() {
    document.querySelectorAll(OVERLAY_SELECTOR).forEach((dialog) => {
      if (!dialog.hasAttribute('aria-modal')) dialog.setAttribute('aria-modal', 'true');
      if (!dialog.hasAttribute('tabindex')) dialog.setAttribute('tabindex', '-1');
    });
    syncScrollLock();
  }

  function closeOverlay(overlay) {
    if (!overlay || overlay.classList.contains('processing-overlay') || /processing/i.test(overlay.id || '')) return;
    // The monetisation unlock window is intentionally non-dismissible.
    if (overlay.id === 'paywallModal' || overlay.dataset.locked === 'true') return;
    const closeButton = overlay.querySelector('[data-modal-close], [data-close-overlay], .btn-close, .modal-close');
    if (closeButton) {
      closeButton.click();
      return;
    }
    overlay.hidden = true;
    overlay.style.display = 'none';
    overlay.setAttribute('aria-hidden', 'true');
    syncScrollLock();
  }

  /* ------------------------------------------------------- footer toggle */
  function initFooterToggle() {
    const toggle = document.getElementById('footerToggle');
    if (!toggle) return;
    const root = document.documentElement;
    const label = toggle.querySelector('.footer-toggle__label');

    const footer = document.getElementById('siteFooter');
    const apply = (collapsed, persist) => {
      root.classList.toggle('footer-collapsed', collapsed);
      toggle.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
      toggle.title = collapsed ? 'Expand footer' : 'Minimize footer';
      if (label) label.textContent = collapsed ? 'Expand footer' : 'Minimize footer';
      if (persist) {
        try {
          localStorage.setItem('olp-footer-collapsed', collapsed ? '1' : '0');
        } catch (error) {
          /* private mode */
        }
      }
      if (!collapsed && persist && footer) {
        // Expanding at the bottom of the page grows the document downwards;
        // bring the start of the full footer into view so no links appear
        // "missing" below the viewport.
        requestAnimationFrame(() => {
          const header = document.querySelector('.site-header');
          const offset = (header ? header.offsetHeight : 0) + 14;
          const target = footer.getBoundingClientRect().top + window.scrollY - offset;
          const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          window.scrollTo({ top: Math.max(0, target), behavior: reduced ? 'auto' : 'smooth' });
        });
      }
    };

    apply(root.classList.contains('footer-collapsed'), false);
    toggle.addEventListener('click', () => {
      apply(!root.classList.contains('footer-collapsed'), true);
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    prepareDialogs();
    initFooterToggle();
  });

  // Inline tool scripts toggle display directly; observe those changes so a
  // dismissed popup never leaves the document locked on mobile.
  if (window.MutationObserver) {
    new MutationObserver(syncScrollLock).observe(document.documentElement, {
      subtree: true,
      attributes: true,
      attributeFilter: ['class', 'style', 'hidden', 'aria-hidden']
    });
  }

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const overlays = visibleOverlays().filter(
      (overlay) => overlay.id !== 'paywallModal' && overlay.dataset.locked !== 'true'
    );
    if (overlays.length) closeOverlay(overlays[overlays.length - 1]);
  });

  document.addEventListener('click', (event) => {
    const target = event.target.closest('[data-modal-close], [data-close-overlay]');
    if (!target) return;
    const overlay = target.closest('.modal, [role="dialog"], [id*="Modal"], [id*="modal"], .overlay');
    if (overlay) closeOverlay(overlay);
  });
})();
