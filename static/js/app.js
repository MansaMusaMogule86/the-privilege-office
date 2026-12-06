/* The Privilege Office — progressive enhancement.
   Vanilla JS only: nothing here is required for the site to work, and every control degrades to a
   plain link or form submission. */
(() => {
  'use strict';

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const state = { lastFocus: null };

  /* ---------------------------------------------------------------- overlays */
  const lockScroll = () => {
    const anyOpen = $$('.overlay.is-open').length > 0 || !(document.getElementById('mobile-nav')?.hidden ?? true);
    document.documentElement.classList.toggle('is-locked', anyOpen);
  };

  const openOverlay = (element, focusSelector) => {
    if (!element) return;
    state.lastFocus = document.activeElement;
    element.classList.add('is-open');
    element.setAttribute('aria-hidden', 'false');
    element.inert = false;
    lockScroll();
    if (focusSelector) window.setTimeout(() => $(focusSelector)?.focus(), 60);
  };

  const closeOverlay = (element) => {
    if (!element) return;
    // inert keeps the closed dialog's controls out of the tab order even if CSS fails to load.
    element.inert = true;
    element.classList.remove('is-open');
    element.setAttribute('aria-hidden', 'true');
    lockScroll();
    if (state.lastFocus?.focus) state.lastFocus.focus();
  };

  /* ------------------------------------------------------------ header + menu */
  const header = $('#site-header');
  let ticking = false;
  const onScroll = () => {
    if (ticking) return;
    ticking = true;
    window.requestAnimationFrame(() => {
      header?.classList.toggle('is-condensed', window.scrollY > 40);
      if (!reduced) {
        $$('[data-parallax]').forEach(el => {
          const speed = parseFloat(el.dataset.parallax) || 0.1;
          const rect = el.getBoundingClientRect();
          if (rect.bottom < -200 || rect.top > window.innerHeight + 200) return;
          el.style.transform = `translate3d(0, ${(rect.top * speed).toFixed(2)}px, 0)`;
        });
      }
      ticking = false;
    });
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  const closeMegas = (except) => {
    $$('[data-mega]').forEach(panel => {
      if (panel === except) return;
      panel.hidden = true;
      panel.classList.remove('is-open');
    });
    $$('.main-nav__item.has-mega').forEach(item => item.classList.remove('is-active'));
  };

  $$('.main-nav__item.has-mega').forEach(item => {
    const link = $('a', item);
    const panel = link?.dataset.nav ? $(`[data-mega="${link.dataset.nav}"]`) : null;
    if (!panel) return;
    let timer = null;
    const show = () => {
      window.clearTimeout(timer);
      closeMegas(panel);
      panel.hidden = false;
      window.requestAnimationFrame(() => panel.classList.add('is-open'));
      item.classList.add('is-active');
    };
    const hide = () => {
      timer = window.setTimeout(() => {
        panel.classList.remove('is-open');
        item.classList.remove('is-active');
        window.setTimeout(() => { if (!panel.classList.contains('is-open')) panel.hidden = true; }, 180);
      }, 160);
    };
    item.addEventListener('mouseenter', show);
    item.addEventListener('mouseleave', hide);
    item.addEventListener('focusin', show);
    item.addEventListener('focusout', event => { if (!item.contains(event.relatedTarget)) hide(); });
    panel.addEventListener('mouseenter', show);
    panel.addEventListener('mouseleave', hide);
    link.addEventListener('keydown', event => {
      if (event.key === 'ArrowDown') { event.preventDefault(); show(); $('a', panel)?.focus(); }
    });
  });

  const picker = $('[data-picker]');
  if (picker) {
    const trigger = $('.destination-picker__trigger', picker);
    const menu = $('.destination-picker__menu', picker);
    trigger?.addEventListener('click', event => {
      event.stopPropagation();
      menu.hidden = !menu.hidden;
      trigger.setAttribute('aria-expanded', String(!menu.hidden));
    });
    document.addEventListener('click', () => {
      if (!menu.hidden) { menu.hidden = true; trigger.setAttribute('aria-expanded', 'false'); }
    });
    menu?.addEventListener('click', event => event.stopPropagation());
  }

  const mobileNav = $('#mobile-nav');
  const toggleMobile = (open) => {
    if (!mobileNav) return;
    state.lastFocus = document.activeElement;
    mobileNav.hidden = !open;
    mobileNav.classList.toggle('is-open', open);
    $('[data-mobile-toggle]')?.setAttribute('aria-expanded', String(open));
    lockScroll();
    if (open) window.setTimeout(() => $('a, button', mobileNav)?.focus(), 80);
    else if (state.lastFocus?.focus) state.lastFocus.focus();
  };
  $('[data-mobile-toggle]')?.addEventListener('click', () => toggleMobile(mobileNav.hidden));
  $$('[data-mobile-close]').forEach(button => button.addEventListener('click', () => toggleMobile(false)));

  /* --------------------------------------------------------------- search */
  const searchOverlay = $('#search-overlay');
  const searchInput = $('#search-input');
  const searchResults = $('[data-search-results]');
  let searchTimer = null;

  const openSearch = () => openOverlay(searchOverlay, '#search-input');
  $$('[data-search-open]').forEach(button => button.addEventListener('click', openSearch));
  $$('[data-search-close]').forEach(button => button.addEventListener('click', () => closeOverlay(searchOverlay)));

  const renderResults = (results, query) => {
    if (!searchResults) return;
    if (!results.length) {
      searchResults.innerHTML = `<p class="search-sheet__empty">Nothing matched “${query}”.
        <a href="/request">Ask our office to source it →</a></p>`;
      return;
    }
    searchResults.innerHTML = results.map(item => `
      <a class="search-result" href="${item.url}">
        <span class="search-result__media"><img src="${item.image}" alt="" loading="lazy"></span>
        <span class="search-result__body">
          <span class="search-result__type">${item.label}</span>
          <strong>${item.name}</strong>
          <span class="search-result__meta">${item.hint || item.location}</span>
        </span>
        <span class="search-result__go" aria-hidden="true">↗</span>
      </a>`).join('');
  };

  searchInput?.addEventListener('input', event => {
    const query = event.target.value.trim();
    window.clearTimeout(searchTimer);
    if (!searchResults) return;
    if (query.length < 2) { searchResults.innerHTML = ''; return; }
    searchTimer = window.setTimeout(async () => {
      try {
        const response = await fetch(`/api/search?limit=6&q=${encodeURIComponent(query)}`);
        if (!response.ok) throw new Error('search failed');
        renderResults((await response.json()).results || [], query);
      } catch (error) {
        searchResults.innerHTML = `<p class="search-sheet__empty">Live search is unavailable.
          <a href="/search?q=${encodeURIComponent(query)}">Open the full search page →</a></p>`;
      }
    }, 220);
  });

  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      closeOverlay(searchOverlay);
      closeOverlay($('#request-overlay'));
      closeMegas();
      if (mobileNav && !mobileNav.hidden) toggleMobile(false);
      if (picker) $('.destination-picker__menu', picker).hidden = true;
    }
    if (event.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
      event.preventDefault();
      openSearch();
    }
    if (event.key === 'Tab' && mobileNav && !mobileNav.hidden) {
      const focusable = $$('a, button, input, select, textarea', mobileNav);
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });

  /* ------------------------------------------------------- request dialog */
  const dialog = $('#request-overlay');
  const dialogForm = $('#quick-enquiry');

  const fillDialog = (item, name, category, destination) => {
    if (!dialogForm) return;
    dialogForm.reset();
    delete dialogForm.dataset.requestId;
    const status = $('.form-status', dialogForm);
    if (status) status.textContent = '';
    // elements.item is the collection's item() method, not the field, so look the field up by name.
    const itemField = dialogForm.querySelector('[name="item"]');
    if (itemField) itemField.value = item || '';
    if (dialogForm.elements.category && category) {
      const match = Array.from(dialogForm.elements.category.options)
        .find(option => option.value === category);
      if (match) dialogForm.elements.category.value = match.value;
    }
    if (dialogForm.elements.destination && destination) {
      const match = Array.from(dialogForm.elements.destination.options)
        .find(option => option.value === destination || option.text === destination);
      if (match) dialogForm.elements.destination.value = match.value;
    }
    if (dialogForm.elements.message && name) {
      dialogForm.elements.message.value = `Please help me arrange ${name}.`;
    }
    const success = $('[data-form-success]', dialogForm);
    if (success) success.setAttribute('hidden', '');
  };

  $$('[data-open-request]').forEach(button => button.addEventListener('click', () => {
    fillDialog('', '', 'concierge', '');
    openOverlay(dialog, '[name="name"]');
  }));
  $$('[data-request-item]').forEach(button => button.addEventListener('click', () => {
    fillDialog(button.dataset.requestName || '', button.dataset.requestName || '',
               button.dataset.requestCategory || 'concierge', button.dataset.requestDestination || '');
    openOverlay(dialog, '[name="name"]');
  }));
  $$('[data-request-close]').forEach(button => button.addEventListener('click', () => closeOverlay(dialog)));
  $('#concierge-fab')?.addEventListener('click', () => {
    fillDialog('', '', 'concierge', '');
    openOverlay(dialog, '[name="name"]');
  });

  const collect = (form) => {
    const values = Object.fromEntries(new FormData(form).entries());
    return {
      name: (values.name || '').trim(),
      email: (values.email || '').trim(),
      phone: (values.phone || '').trim(),
      category: values.category || 'concierge',
      item: values.item || '',
      destination: values.destination || 'Dubai',
      date: values.date || '',
      guests: values.guests || '',
      budget: values.budget || '',
      message: (values.message || '').trim(),
      website: values.website || '',
      consent: Boolean(values.consent),
      route: window.location.pathname,
      // One key per request attempt, kept across retries so a double tap or lost response cannot duplicate it.
      request_id: form.dataset.requestId ||= (crypto.randomUUID ? crypto.randomUUID()
        : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`),
    };
  };

  const submitEnquiry = async (form) => {
    const status = $('.form-status', form);
    const success = $('[data-form-success]', form);
    const button = $('[type="submit"]', form);
    if (!form.reportValidity()) {
      form.classList.add('was-validated');
      return;
    }
    if (status) status.textContent = 'Sending your private request…';
    if (button) button.disabled = true;
    try {
      const response = await fetch('/api/enquiries', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(collect(form)),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail || payload.error || 'We could not send that request.');
      if (status) status.textContent = `Received. Your reference is ${payload.reference}.`;
      if (success) {
        const reference = $('[data-reference]', success);
        if (reference) reference.textContent = payload.reference;
        success.removeAttribute('hidden');
      }
      form.reset();
      delete form.dataset.requestId;
      form.classList.remove('was-validated');
    } catch (error) {
      if (status) status.textContent = `${error.message} You can also email bookings@theprivilegeoffice.com.`;
    } finally {
      if (button) button.disabled = false;
    }
  };

  $$('[data-enquiry-form]').forEach(form => {
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (['air-request', 'visa-enquiry'].includes(form.id)) return;
      submitEnquiry(form);
    });
  });

  $('#air-request')?.addEventListener('submit', event => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(new FormData(form).entries());
    const jets = form.dataset.airMode === 'jets';
    fillDialog('', '', jets ? 'jets' : 'flights', 'Dubai');
    const message = [
      `${jets ? 'Private jet charter' : 'Flight travel'} enquiry: ${values.from} to ${values.to}.`,
      `Departure ${values.depart}${values.return ? `, returning ${values.return}` : ' (one way / flexible)'}.`,
      `Passengers: ${values.passengers}. Preference: ${values.class}.`,
      values.notes ? `Notes: ${values.notes}.` : '',
      'Please confirm options, terms and total price in writing.',
    ].filter(Boolean).join(' ');
    if (dialogForm?.elements.message) dialogForm.elements.message.value = message;
    if (dialogForm?.elements.date) dialogForm.elements.date.value = values.depart || '';
    if (dialogForm?.elements.guests) dialogForm.elements.guests.value = values.passengers || '';
    openOverlay(dialog, '[name="name"]');
  });

  $('#visa-enquiry')?.addEventListener('submit', event => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const values = Object.fromEntries(new FormData(form).entries());
    fillDialog('', '', 'visas', ['Dubai', 'Sri Lanka', 'Morocco'].includes(values.destination)
      ? values.destination : 'Other destination');
    const message = [
      'Visa and mobility guidance requested.',
      `Nationality: ${values.nationality}. Residence: ${values.residence}.`,
      `Destination: ${values.destination}. Purpose: ${values.purpose}.`,
      `Travel date: ${values.traveldate || 'flexible'}. Travellers: ${values.travellers || 1}.`,
      values.notes ? `Notes: ${values.notes}.` : '',
    ].filter(Boolean).join(' ');
    if (dialogForm?.elements.message) dialogForm.elements.message.value = message;
    if (dialogForm?.elements.date) dialogForm.elements.date.value = values.traveldate || '';
    if (dialogForm?.elements.guests) dialogForm.elements.guests.value = values.travellers || '';
    openOverlay(dialog, '[name="name"]');
  });

  /* ---------------------------------------------------------------- gallery */
  $$('[data-gallery]').forEach(gallery => {
    const stageFrames = $$('.gallery__frame', gallery);
    const thumbs = $$('[data-gallery-thumb]', gallery);
    const counter = $('[data-gallery-index]', gallery);
    if (!stageFrames.length) return;
    let index = 0;
    const show = (next) => {
      index = (next + stageFrames.length) % stageFrames.length;
      stageFrames.forEach((frame, position) => {
        const active = position === index;
        frame.classList.toggle('is-active', active);
        frame.hidden = !active;
        frame.setAttribute('aria-hidden', String(!active));
      });
      thumbs.forEach((thumb, position) => {
        thumb.classList.toggle('is-active', position === index);
        thumb.setAttribute('aria-selected', String(position === index));
      });
      if (counter) counter.textContent = String(index + 1);
    };
    thumbs.forEach((thumb, position) => thumb.addEventListener('click', () => show(position)));
    $$('[data-gallery-step]', gallery).forEach(button => button.addEventListener('click', () => {
      show(index + Number(button.dataset.galleryStep));
    }));
    gallery.setAttribute('tabindex', '0');
    gallery.addEventListener('keydown', event => {
      if (event.key === 'ArrowRight') show(index + 1);
      if (event.key === 'ArrowLeft') show(index - 1);
    });
  });

  /* ---------------------------------------------------------------- filters */
  $$('[data-filters] select').forEach(select => select.addEventListener('change', () => {
    select.closest('form')?.submit();
  }));

  /* ---------------------------------------------------------------- reveals */
  const revealTargets = $$('.section-head, .card, .category-card, .split__media, .story, .pillar, .trust, ' +
                           '.checklist, .journal-card, .destination-row, .mini-card');
  if (!reduced && revealTargets.length && 'IntersectionObserver' in window) {
    revealTargets.forEach(el => el.classList.add('will-reveal'));
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('has-revealed');
        observer.unobserve(entry.target);
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.06 });
    revealTargets.forEach(el => observer.observe(el));
    // Safety net: never leave content hidden if observation is interrupted (print, find-in-page, etc.).
    const revealAll = () => revealTargets.forEach(el => el.classList.add('has-revealed'));
    window.setTimeout(revealAll, 4000);
    window.addEventListener('beforeprint', revealAll);
  }

  /* ------------------------------------------------------------- accordions */
  $$('[data-accordion]').forEach(group => {
    $$('details', group).forEach(detail => detail.addEventListener('toggle', () => {
      if (!detail.open) return;
      $$('details[open]', group).forEach(other => { if (other !== detail) other.open = false; });
    }));
  });

  /* ----------------------------------------------------------------- share */
  $$('[data-share]').forEach(button => button.addEventListener('click', async () => {
    const title = button.dataset.share || document.title;
    const url = new URL(button.dataset.shareUrl || window.location.pathname, window.location.origin).toString();
    const status = button.closest('aside, div')?.querySelector('.form-status');
    try {
      if (navigator.share) {
        await navigator.share({ title, url });
        return;
      }
      await navigator.clipboard.writeText(url);
      if (status) status.textContent = 'Link copied to clipboard.';
      else button.textContent = 'Link copied';
    } catch (error) {
      if (status) status.textContent = url;
    }
  }));

  /* -------------------------------------------------------- photo workspace */
  const photoInput = $('#photo-input');
  photoInput?.addEventListener('change', event => {
    const file = event.target.files?.[0];
    const readout = $('#photo-readout');
    const canvas = $('#photo-canvas');
    const checks = $('#photo-checks');
    const drop = $('#photo-drop');
    if (!file || !canvas || !readout) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 8_000_000) {
      readout.textContent = 'Please choose a JPEG, PNG or WebP photograph under 8 MB.';
      return;
    }
    const objectUrl = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const size = 420;
      const context = canvas.getContext('2d');
      context.clearRect(0, 0, size, size);
      const scale = Math.max(size / image.width, size / image.height);
      const width = image.width * scale;
      const height = image.height * scale;
      context.drawImage(image, (size - width) / 2, (size - height) / 2, width, height);
      canvas.hidden = false;
      drop?.setAttribute('hidden', '');
      const shortest = Math.min(image.width, image.height);
      const verdict = shortest >= 600 ? 'Suitable for most specifications'
        : 'Below the minimum size for most specifications';
      readout.innerHTML = `Original image <strong>${image.width} × ${image.height} px</strong>. Square framing is
        previewed locally in your browser: nothing was uploaded and no facial features were altered.
        <button type="button" class="text-action" id="retake-photo">Choose another</button>`;
      if (checks) {
        checks.hidden = false;
        $('[data-check="resolution"]', checks).textContent = `${image.width} × ${image.height} px`;
        $('[data-check="edge"]', checks).textContent = `${shortest} px`;
        $('[data-check="aspect"]', checks).textContent = (image.width / image.height).toFixed(2);
        $('[data-check="guidance"]', checks).textContent = verdict;
      }
      $('#retake-photo')?.addEventListener('click', () => {
        canvas.hidden = true;
        if (checks) checks.hidden = true;
        drop?.removeAttribute('hidden');
        photoInput.value = '';
        readout.textContent = '';
      });
      URL.revokeObjectURL(objectUrl);
    };
    image.onerror = () => {
      readout.textContent = 'That image could not be opened. Try a different file.';
      URL.revokeObjectURL(objectUrl);
    };
    image.src = objectUrl;
  });
})();
