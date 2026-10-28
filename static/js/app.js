(() => {
  'use strict';
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const search = $('#global-search');
  const dialog = $('#request-dialog');
  let lastFocus = null;
  const setOverlay = (element, opened) => {
    if (!element) return;
    element.classList.toggle('open', opened);
    element.setAttribute('aria-hidden', String(!opened));
    document.body.style.overflow = (search?.classList.contains('open') || dialog?.classList.contains('open')) ? 'hidden' : '';
    if (!opened && lastFocus?.focus) lastFocus.focus();
  };
  $$('[data-search-open]').forEach(btn => btn.addEventListener('click', () => {
    lastFocus = btn;
    setOverlay(search, true);
    setTimeout(() => $('#global-search-input')?.focus(), 20);
  }));
  $$('[data-search-close]').forEach(btn => btn.addEventListener('click', () => setOverlay(search, false)));
  search?.addEventListener('click', e => { if (e.target === search) setOverlay(search, false); });
  const openRequest = (itemId = '', name = '', category = 'concierge') => {
    lastFocus = document.activeElement;
    const form = $('#quick-enquiry');
    form?.reset();
    if (form) {
      form.elements.item.value = name;
      form.elements.category.value = category;
      form.elements.message.value = name ? `Please help me arrange ${name}.` : '';
      $('.form-status', form).textContent = '';
    }
    setOverlay(dialog, true);
    setTimeout(() => form?.elements.name.focus(), 25);
  };
  $$('[data-open-request]').forEach(btn => btn.addEventListener('click', () => openRequest()));
  $$('[data-request-item]').forEach(btn => btn.addEventListener('click', () => openRequest(btn.dataset.requestItem || '', btn.dataset.requestName || '', btn.dataset.requestCategory || 'concierge')));
  $('#float-concierge')?.addEventListener('click', () => openRequest());
  $$('[data-dialog-close]').forEach(btn => btn.addEventListener('click', () => setOverlay(dialog, false)));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { setOverlay(search, false); setOverlay(dialog, false); }
    if (e.key === '/' && !['INPUT','TEXTAREA'].includes(document.activeElement?.tagName)) {
      e.preventDefault(); setOverlay(search, true); $('#global-search-input')?.focus();
    }
  });
  const mobile = $('#mobile-nav');
  const toggle = $('[data-mobile-toggle]');
  toggle?.addEventListener('click', () => {
    mobile.hidden = !mobile.hidden;
    toggle.setAttribute('aria-expanded', String(!mobile.hidden));
  });
  const collect = form => {
    const values = Object.fromEntries(new FormData(form).entries());
    return {
      name: (values.name || '').trim(), email: (values.email || '').trim(), phone: (values.phone || '').trim(),
      category: values.category || 'concierge',item: values.item || '',destination: values.destination || 'Dubai',
      date: values.date || '', guests: values.guests || '',message: (values.message || '').trim(),
      website: values.website || '',consent: !!values.consent
    };
  };
  const postEnquiry = async (form, payload) => {
    const status = $('.form-status', form);
    const button = $('[type=submit]', form);
    button.disabled = true;
    if (status) status.textContent = 'Sending your private request…';
    try {
      const response = await fetch('/api/enquiries', {method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify(payload)});
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.detail || result.error || 'Your request could not be saved.');
      status.textContent = `Request ${result.reference || ''} received. Our office will review your details. This is not a confirmed booking.`;
      status.style.color = '#d4ba83';
      form.reset();
    } catch (err) {
      if (status) {status.textContent = String(err.message || err);status.style.color = '#ea958a';}
    } finally {button.disabled = false;}
  };
  ['#quick-enquiry','#page-enquiry'].forEach(id => {
    $(id)?.addEventListener('submit', async e => {
      e.preventDefault();
      const form = e.currentTarget;
      if (!form.reportValidity()) return;
      await postEnquiry(form, collect(form));
    });
  });
  $('#air-request')?.addEventListener('submit', e => {
    e.preventDefault();
    const form=e.currentTarget;
    if(!form.reportValidity())return;
    const v=Object.fromEntries(new FormData(form).entries());
    openRequest('','',form.dataset.airMode==='jets'?'jets':'flights');
    $('#quick-enquiry').elements.message.value=`${form.dataset.airMode==='jets'?'Private jet charter':'Flight travel'} enquiry: ${v.from} to ${v.to}. Departure: ${v.depart}. Return: ${v.return||'One-way/flexible'}. Passengers: ${v.passengers}. Preference: ${v.class}. Please provide verified options and a quote.`;
  });
  $('#visa-enquiry')?.addEventListener('submit', e => {
    e.preventDefault();
    const f = e.currentTarget;
    const v = Object.fromEntries(new FormData(f).entries());
    const message = `Visa guidance requested. Nationality: ${v.nationality}. Residence: ${v.residence}. Destination: ${v.destination}. Purpose: ${v.purpose}. Date: ${v.traveldate || 'Flexible'}.`;
    openRequest('', '', 'visas');
    const form = $('#quick-enquiry');
    form.elements.destination.value = ['Dubai','Sri Lanka','Morocco'].includes(v.destination) ? v.destination : 'Other destination';
    form.elements.message.value = message;
  });
  $('#photo-input')?.addEventListener('change', async e => {
    const file = e.target.files?.[0];
    const out = $('#photo-readout');
    const canvas = $('#photo-canvas');
    if (!file) return;
    if (!['image/jpeg','image/png','image/webp'].includes(file.type) || file.size > 8_000_000) {
      out.textContent='Please select a JPEG, PNG or WebP photo under 8 MB.';return;
    }
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const ctx = canvas.getContext('2d');
      ctx.clearRect(0,0,400,400);
      const scale=Math.max(400/image.width,400/image.height);
      const w=image.width*scale,h=image.height*scale;
      ctx.drawImage(image,(400-w)/2,(400-h)/2,w,h);
      canvas.hidden=false;
      $('#photo-drop').style.display='none';
      out.innerHTML=`Original image: <strong>${image.width} × ${image.height} px</strong>. Square framing preview created locally. Cropping, AI editing and background replacement may be prohibited by the destination authority. This preview is not certified. <button type="button" id="retake-photo" style="background:none;color:#c9a96c;border:0;text-decoration:underline;padding-left:8px">Choose another</button>`;
      $('#retake-photo').onclick=()=>{canvas.hidden=true;$('#photo-drop').style.display='flex';e.target.value='';out.textContent='';};
      URL.revokeObjectURL(url);
    };
    image.onerror=()=>{out.textContent='Unable to open this image.';URL.revokeObjectURL(url);};
    image.src=url;
  });
  $('#office-login')?.addEventListener('submit', async e => {
    e.preventDefault();
    const status=$('#login-status');status.textContent='Checking access…';
    try {
      const r=await fetch('/api/office/login',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:e.currentTarget.elements.password.value})});
      if(!r.ok)throw new Error('Access denied.');location.reload();
    } catch(err){status.textContent=err.message;}
  });
  $('#office-logout')?.addEventListener('click', async()=>{await fetch('/api/office/logout',{method:'POST',credentials:'same-origin'});location.reload();});
  $$('[data-enquiry-status]').forEach(s=>s.addEventListener('change',async()=>{
    const r=await fetch(`/api/office/enquiries/${encodeURIComponent(s.dataset.enquiryStatus)}`,{method:'PATCH',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({status:s.value})});
    if (!r.ok) alert('Unable to update status.');
  }));
})();
