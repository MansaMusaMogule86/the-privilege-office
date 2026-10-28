/* Concierge desk: deterministic parsing, client review, then submission. */
(() => {
  'use strict';

  const form = document.querySelector('[data-concierge-form]');
  if (!form) return;

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const review = $('[data-concierge-review]', form);
  const status = $('[data-concierge-status]', form);
  const submitStatus = $('[data-concierge-submit-status]', form);
  const brief = form.elements.brief;
  const EXAMPLE = 'I need a private villa in Sri Lanka, flights from Dubai for four people, airport transfers '
    + 'and a yacht for Saturday with a budget of AED 25,000.';

  $('[data-concierge-example]')?.addEventListener('click', () => {
    brief.value = EXAMPLE;
    brief.focus();
  });

  const chipBlock = (title, entries) => {
    if (!entries?.length) return '';
    return `<div class="review-block"><p class="eyebrow">${title}</p><div class="chip-row">${
      entries.map(entry => `<span class="chip chip--static">${entry.value ?? entry}</span>`).join('')}</div></div>`;
  };

  let parsed = null;

  const renderReview = (structure) => {
    if (!review) return;
    review.removeAttribute('hidden');
    const setValue = (name, value) => {
      const field = form.elements[name];
      if (!field || value === undefined || value === null || value === '') return;
      if (field.type === 'date' && !/^\d{4}-\d{2}-\d{2}$/.test(String(value))) return;
      field.value = value;
    };
    setValue('destination', structure.destination);
    setValue('departure', structure.dates?.departure);
    setValue('return', structure.dates?.return);
    setValue('travellers', structure.travellers?.count);
    setValue('budget', structure.budget?.label);
    if (structure.services?.length) setValue('category', structure.services[0].category);

    $$('[data-concierge-services] input', form).forEach(box => {
      box.checked = Boolean(structure.services?.some(service => service.category === box.value));
    });

    const fill = (selector, title, entries) => {
      const target = $(selector, form);
      if (target) target.innerHTML = chipBlock(title, entries || []);
    };
    fill('[data-concierge-preferences]', 'Preferences detected', structure.preferences);
    fill('[data-concierge-requirements]', 'Requirements detected', structure.special_requirements);

    const followups = $('[data-concierge-followups]', form);
    if (followups) {
      followups.innerHTML = structure.followups?.length
        ? `<div class="review-block review-block--ask"><p class="eyebrow">Still useful to know</p>
           <ul class="note-list">${structure.followups.map(item => `<li>${item}</li>`).join('')}</ul></div>`
        : '';
    }
    const editable = $('[data-concierge-unmatched]', form);
    if (editable) {
      editable.innerHTML = structure.editable?.length
        ? `<div class="review-block"><p class="eyebrow">Carried from your wording</p>
           <ul class="note-list">${structure.editable.map(item => `<li>${item}</li>`).join('')}</ul></div>`
        : '';
    }
    review.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  $('[data-concierge-parse]', form)?.addEventListener('click', async () => {
    const text = brief.value.trim();
    if (text.length < 8) {
      if (status) status.textContent = 'Add a little more detail so we can structure the request.';
      brief.focus();
      return;
    }
    if (status) status.textContent = 'Structuring your request…';
    try {
      const response = await fetch('/api/concierge/parse', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      if (!response.ok) throw new Error('The desk could not read that request.');
      const payload = await response.json();
      parsed = payload.structure;
      if (status) status.textContent = 'Review the details below, correct anything, then submit.';
      renderReview(parsed);
    } catch (error) {
      if (status) status.textContent = `${error.message} You can still submit the brief as written.`;
      if (review) review.removeAttribute('hidden');
    }
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const destination = form.elements.destination.value || 'Other destination';
    const travellers = form.elements.travellers.value || '';
    const budget = form.elements.budget.value || '';
    const services = $$('[data-concierge-services] input:checked', form).map(box => ({
      category: box.value, label: box.parentElement.textContent.trim(),
    }));
    const arrival = form.elements.departure.value;
    const departure = form.elements.return.value;
    const message = [
      brief.value.trim(),
      '',
      'Confirmed by the client on the concierge desk:',
      `- Destination: ${destination}`,
      `- Dates: ${arrival || 'flexible'}${departure ? ` to ${departure}` : ''}`,
      `- Travellers: ${travellers || 'not stated'}`,
      `- Services: ${services.map(service => service.label).join(', ') || 'to be discussed'}`,
      budget ? `- Indicative budget: ${budget}` : '',
    ].filter(Boolean).join('\n');

    const payload = {
      name: form.elements.name.value.trim(),
      email: form.elements.email.value.trim(),
      phone: form.elements.phone.value.trim(),
      category: services[0]?.category || form.elements.category.value || 'concierge',
      item: services.map(service => service.label).join(' + ').slice(0, 180),
      destination,
      date: form.elements.preferred_date.value || arrival || '',
      guests: travellers,
      budget,
      message,
      consent: form.elements.consent.checked,
      website: form.elements.website.value,
      route: '/concierge',
      structured: {
        parsed,
        services: services.map(service => service.category),
        destination, travellers, budget, arrival, departure,
      },
    };

    if (!form.reportValidity()) return;
    const button = $('[type="submit"]', form);
    if (button) button.disabled = true;
    if (submitStatus) submitStatus.textContent = 'Sending to the office…';
    try {
      const response = await fetch('/api/enquiries', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.detail || result.error || 'We could not submit that request.');
      if (submitStatus) {
        submitStatus.innerHTML = `Received. Your reference is <strong>${result.reference}</strong>. An advisor
          will review the request and return with options and terms.`;
      }
      form.reset();
      if (review) review.setAttribute('hidden', '');
    } catch (error) {
      if (submitStatus) {
        submitStatus.textContent = `${error.message} You can also email bookings@theprivilegeoffice.com.`;
      }
    } finally {
      if (button) button.disabled = false;
    }
  });
})();

