/* Used directly by standalone HTML and by the app to enhance script-free frames. */
(() => {
  const documents = new WeakSet();
  let nextHint = 0;
  function observeDocument(doc) {
    if (!doc?.body || documents.has(doc)) return;
    documents.add(doc);
    const regions = new Map(), frames = new WeakSet();
    const resize = new ResizeObserver(entries => {
      for (const entry of entries) {
        const region = entry.target.closest('.pdf-table-scroll');
        region?.updateTableOverflow?.();
      }
    });
    function scan() {
      for (const [region, table] of regions) {
        if (region.isConnected) continue;
        resize.unobserve(region);
        resize.unobserve(table);
        regions.delete(region);
      }
      doc.querySelectorAll('.pdf-table-scroll').forEach(region => {
        if (regions.has(region)) return;
        const table = region.querySelector('table');
        if (!table) return;
        regions.set(region, table);
        const hint = doc.createElement('p');
        hint.className = 'pdf-table-scroll-hint';
        do { hint.id = `pdf-table-scroll-hint-${++nextHint}`; } while (doc.getElementById(hint.id));
        hint.textContent = 'Scroll horizontally to view all columns.';
        hint.hidden = true;
        region.before(hint);
        const label = region.getAttribute('aria-label') || 'Data table';
        region.updateTableOverflow = () => {
          const overflowing = region.scrollWidth > region.clientWidth + 1;
          hint.hidden = !overflowing;
          if (overflowing) {
            region.tabIndex = 0;
            region.setAttribute('role', 'region');
            region.setAttribute('aria-label', label);
            region.setAttribute('aria-describedby', hint.id);
          } else {
            region.removeAttribute('tabindex');
            region.removeAttribute('role');
            region.removeAttribute('aria-label');
            region.removeAttribute('aria-describedby');
          }
        };
        resize.observe(region);
        resize.observe(table);
        region.updateTableOverflow();
      });
      // Frames retain their existing script-free sandbox and CSP. Only this
      // trusted parent reads and enhances their same-origin display document.
      doc.querySelectorAll('iframe').forEach(frame => {
        if (!frames.has(frame)) {
          frames.add(frame);
          frame.addEventListener('load', () => {
            try { observeDocument(frame.contentDocument); } catch { /* Cross-origin frames are left alone. */ }
          });
        }
        try { observeDocument(frame.contentDocument); } catch { /* Cross-origin frames are left alone. */ }
      });
    }
    let queued = false;
    const mutations = new MutationObserver(() => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; scan(); });
    });
    mutations.observe(doc.body, {childList: true, subtree: true});
    doc.defaultView?.addEventListener('pagehide', event => {
      if (!event.persisted) { mutations.disconnect(); resize.disconnect(); }
    });
    scan();
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => observeDocument(document), {once: true});
  } else observeDocument(document);
})();
