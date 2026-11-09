/* Zoomable image viewer for menus and galleries.
 * Any element with data-zoom-src opens it; elements sharing data-zoom-group can be stepped through.
 * Wheel / pinch / buttons / keyboard zoom, drag to pan, double-click or double-tap to toggle zoom. */
(() => {
  'use strict';
  const dialog = document.getElementById('zoomer');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  const stage = dialog.querySelector('[data-zoom-stage]');
  const img = dialog.querySelector('[data-zoom-img]');
  const title = dialog.querySelector('#zoomer-title');
  const level = dialog.querySelector('[data-zoom-level]');
  const full = dialog.querySelector('[data-zoom-full]');
  const prev = dialog.querySelector('[data-zoom-action="prev"]');
  const next = dialog.querySelector('[data-zoom-action="next"]');
  const MIN = 1, MAX = 6;
  let scale = 1, x = 0, y = 0, group = [], index = 0, opener = null;
  const pointers = new Map();
  let pinchStart = null, dragStart = null, lastTap = 0;

  const clampPan = () => {
    const box = stage.getBoundingClientRect();
    const w = img.offsetWidth * scale, h = img.offsetHeight * scale;
    const maxX = Math.max(0, (w - box.width) / 2), maxY = Math.max(0, (h - box.height) / 2);
    x = Math.min(maxX, Math.max(-maxX, x));
    y = Math.min(maxY, Math.max(-maxY, y));
  };
  const apply = () => {
    clampPan();
    img.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
    level.textContent = `${Math.round(scale * 100)}%`;
    stage.classList.toggle('is-zoomed', scale > 1);
  };
  const zoomTo = (target, cx, cy) => {
    const box = stage.getBoundingClientRect();
    const next = Math.min(MAX, Math.max(MIN, target));
    const ox = (cx ?? box.left + box.width / 2) - (box.left + box.width / 2);
    const oy = (cy ?? box.top + box.height / 2) - (box.top + box.height / 2);
    x = ox - (ox - x) * (next / scale);
    y = oy - (oy - y) * (next / scale);
    scale = next;
    if (scale === MIN) { x = 0; y = 0; }
    apply();
  };
  const reset = () => { scale = 1; x = 0; y = 0; apply(); };

  const show = (i) => {
    index = (i + group.length) % group.length;
    const el = group[index];
    const src = el.dataset.zoomSrc;
    reset();
    img.src = src;
    img.alt = el.dataset.zoomTitle || el.getAttribute('alt') || '';
    title.textContent = el.dataset.zoomTitle || '';
    full.href = src;
    prev.hidden = next.hidden = group.length < 2;
  };
  const open = (el) => {
    opener = el;
    const name = el.dataset.zoomGroup;
    group = name ? Array.from(document.querySelectorAll(`[data-zoom-group="${CSS.escape(name)}"]`)) : [el];
    show(Math.max(0, group.indexOf(el)));
    dialog.showModal();
    document.documentElement.classList.add('zoomer-open');
  };
  const close = () => { if (dialog.open) dialog.close(); };

  dialog.addEventListener('close', () => {
    document.documentElement.classList.remove('zoomer-open');
    img.removeAttribute('src');
    if (opener && document.contains(opener)) opener.focus({ preventScroll: true });
  });

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-zoom-src]');
    if (!trigger || dialog.contains(trigger)) return;
    event.preventDefault();
    event.stopPropagation();
    open(trigger);
  }, true);

  dialog.addEventListener('click', (event) => {
    const action = event.target.closest('[data-zoom-action]')?.dataset.zoomAction;
    if (action === 'in') zoomTo(scale * 1.5);
    else if (action === 'out') zoomTo(scale / 1.5);
    else if (action === 'fit') reset();
    else if (action === 'close') close();
    else if (action === 'prev') show(index - 1);
    else if (action === 'next') show(index + 1);
    else if (event.target === dialog || (event.target === stage && scale === 1)) close();
  });

  dialog.addEventListener('keydown', (event) => {
    if (event.key === '+' || event.key === '=') { zoomTo(scale * 1.5); event.preventDefault(); }
    else if (event.key === '-' || event.key === '_') { zoomTo(scale / 1.5); event.preventDefault(); }
    else if (event.key === '0') { reset(); event.preventDefault(); }
    else if (event.key === 'ArrowRight' && scale === 1 && group.length > 1) show(index + 1);
    else if (event.key === 'ArrowLeft' && scale === 1 && group.length > 1) show(index - 1);
    else if (scale > 1 && event.key.startsWith('Arrow')) {
      const step = 60;
      if (event.key === 'ArrowLeft') x += step;
      if (event.key === 'ArrowRight') x -= step;
      if (event.key === 'ArrowUp') y += step;
      if (event.key === 'ArrowDown') y -= step;
      apply(); event.preventDefault();
    }
  });

  stage.addEventListener('wheel', (event) => {
    event.preventDefault();
    zoomTo(scale * (event.deltaY < 0 ? 1.2 : 1 / 1.2), event.clientX, event.clientY);
  }, { passive: false });

  stage.addEventListener('dblclick', (event) => {
    zoomTo(scale > 1 ? 1 : 2.5, event.clientX, event.clientY);
  });

  stage.addEventListener('pointerdown', (event) => {
    if (event.target.closest('button')) return;
    stage.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      pinchStart = { dist: Math.hypot(a.x - b.x, a.y - b.y), scale };
      dragStart = null;
    } else if (pointers.size === 1) {
      dragStart = { x: event.clientX - x, y: event.clientY - y };
      if (event.pointerType === 'touch') {
        const now = Date.now();
        if (now - lastTap < 300) { zoomTo(scale > 1 ? 1 : 2.5, event.clientX, event.clientY); dragStart = null; }
        lastTap = now;
      }
    }
  });
  stage.addEventListener('pointermove', (event) => {
    if (!pointers.has(event.pointerId)) return;
    pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.size === 2 && pinchStart) {
      const [a, b] = [...pointers.values()];
      const dist = Math.hypot(a.x - b.x, a.y - b.y);
      zoomTo(pinchStart.scale * (dist / pinchStart.dist), (a.x + b.x) / 2, (a.y + b.y) / 2);
    } else if (dragStart && scale > 1) {
      x = event.clientX - dragStart.x;
      y = event.clientY - dragStart.y;
      apply();
    }
  });
  const release = (event) => {
    pointers.delete(event.pointerId);
    if (pointers.size < 2) pinchStart = null;
    if (pointers.size === 0) dragStart = null;
  };
  stage.addEventListener('pointerup', release);
  stage.addEventListener('pointercancel', release);
  img.addEventListener('load', apply);
  window.addEventListener('resize', () => { if (dialog.open) apply(); });
})();
