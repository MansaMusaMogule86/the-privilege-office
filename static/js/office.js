/* Office desk: sign-in, request workflow updates and internal notes.
   The access key is verified server-side; only an HMAC-signed session cookie is returned.
   Every mutation carries the CSRF token issued with the session. */
(() => {
  'use strict';

  const $ = (selector, root = document) => root.querySelector(selector);

  $('#office-login')?.addEventListener('submit', async (event) => {
    // With JavaScript enabled the key is sent as JSON so it never appears in the URL or history.
    event.preventDefault();
    const form = event.currentTarget;
    const status = $('#login-status');
    if (!form.reportValidity()) return;
    if (status) status.textContent = 'Checking access…';
    try {
      const response = await fetch('/api/office/login', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: form.elements.password.value }),
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.detail || 'Access denied.');
      }
      window.location.replace('/office');
    } catch (error) {
      if (status) status.textContent = error.message;
    }
  });

  $('#office-logout')?.addEventListener('click', async () => {
    await fetch('/api/office/logout', { method: 'POST', credentials: 'same-origin' });
    window.location.reload();
  });

  const detail = $('.admin-detail[data-enquiry]');
  if (detail) {
    const reference = detail.dataset.enquiry;
    const csrf = detail.dataset.csrf || '';
    const fieldValue = (name) => $(`[data-office-field="${name}"]`, detail)?.value ?? '';

    $('[data-office-save]', detail)?.addEventListener('click', async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        const response = await fetch(`/api/office/enquiries/${encodeURIComponent(reference)}`, {
          method: 'PATCH', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            csrf,
            status: fieldValue('status'),
            priority: fieldValue('priority'),
            assigned_to: fieldValue('assigned_to'),
            supplier: fieldValue('supplier'),
            budget: fieldValue('budget'),
          }),
        });
        if (!response.ok) {
          const payload = await response.json().catch(() => ({}));
          throw new Error(payload.detail || 'Update failed.');
        }
        window.location.reload();
      } catch (error) {
        window.alert(error.message);
      } finally {
        button.disabled = false;
      }
    });

    $('[data-office-note]', detail)?.addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const status = $('.form-status', form);
      if (!form.reportValidity()) return;
      if (status) status.textContent = 'Saving note…';
      try {
        const response = await fetch(`/api/office/enquiries/${encodeURIComponent(reference)}/notes`, {
          method: 'POST', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ csrf, body: form.elements.body.value.trim() }),
        });
        if (!response.ok) {
          const payload = await response.json().catch(() => ({}));
          throw new Error(payload.detail || 'Could not save the note.');
        }
        window.location.reload();
      } catch (error) {
        if (status) status.textContent = error.message;
      }
    });
  }

  document.querySelectorAll('.admin__filters select').forEach(select => {
    select.addEventListener('change', () => select.closest('form')?.submit());
  });
})();
