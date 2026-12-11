/* Медлюкс — site interactions. No dependencies. */
(function () {
  'use strict';
  var d = document, w = window;
  var CFG = w.MEDLUKS || {};
  var reduceMotion = w.matchMedia && w.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (s, c) { return (c || d).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || d).querySelectorAll(s)); };
  d.documentElement.classList.add('js');

  /* ---------- header: scrolled state + mobile CTA bar ---------- */
  var header = $('.site-header'), mbar = $('.mbar');
  var onScroll = function () {
    var y = w.scrollY || 0;
    if (header) header.classList.toggle('is-scrolled', y > 8);
    if (mbar) mbar.classList.toggle('is-visible', y > 360);
  };
  w.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  /* ---------- desktop mega menus ---------- */
  $$('.nav__item[data-menu]').forEach(function (item) {
    var btn = $('.nav__link', item), timer;
    var open = function () { clearTimeout(timer); closeAll(item); item.classList.add('is-open'); btn.setAttribute('aria-expanded', 'true'); };
    var close = function () { item.classList.remove('is-open'); btn.setAttribute('aria-expanded', 'false'); };
    item.addEventListener('mouseenter', function () { if (w.matchMedia('(hover: hover)').matches) open(); });
    item.addEventListener('mouseleave', function () { timer = setTimeout(close, 160); });
    btn.addEventListener('click', function (e) {
      e.preventDefault();
      item.classList.contains('is-open') ? close() : open();
    });
    item.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { close(); btn.focus(); }
    });
    item.addEventListener('focusout', function (e) {
      if (!item.contains(e.relatedTarget)) close();
    });
  });
  function closeAll(except) {
    $$('.nav__item.is-open').forEach(function (i) {
      if (i !== except) { i.classList.remove('is-open'); var b = $('.nav__link', i); if (b) b.setAttribute('aria-expanded', 'false'); }
    });
  }
  d.addEventListener('click', function (e) { if (!e.target.closest('.nav__item')) closeAll(); });

  /* ---------- mobile drawer ---------- */
  var drawer = $('#drawer'), burger = $('.burger');
  function setDrawer(open) {
    if (!drawer) return;
    drawer.classList.toggle('is-open', open);
    drawer.setAttribute('aria-hidden', open ? 'false' : 'true');
    if (burger) burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    d.body.classList.toggle('no-scroll', open);
    if (open) { var f = $('.close-btn', drawer); if (f) f.focus(); } else if (burger) burger.focus();
  }
  if (burger) burger.addEventListener('click', function () { setDrawer(true); });
  $$('[data-drawer-close]').forEach(function (el) { el.addEventListener('click', function () { setDrawer(false); }); });
  d.addEventListener('keydown', function (e) { if (e.key === 'Escape' && drawer && drawer.classList.contains('is-open')) setDrawer(false); });
  if (drawer) $$('a', drawer).forEach(function (a) { a.addEventListener('click', function () { if (a.getAttribute('href').charAt(0) !== '#') return; setDrawer(false); }); });

  /* ---------- open-now status (Europe/Kyiv) ---------- */
  function kyivNow() {
    try {
      var parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Kyiv', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date());
      var o = {}; parts.forEach(function (p) { o[p.type] = p.value; });
      var days = { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6, Sun: 0 };
      return { day: days[o.weekday], min: (parseInt(o.hour, 10) % 24) * 60 + parseInt(o.minute, 10) };
    } catch (e) { var n = new Date(); return { day: n.getDay(), min: n.getHours() * 60 + n.getMinutes() }; }
  }
  var now = kyivNow();
  $$('[data-schedule]').forEach(function (el) {
    var s; try { s = JSON.parse(el.getAttribute('data-schedule')); } catch (e) { return; }
    var today = s[String(now.day)];
    var open = today && now.min >= today[0] && now.min < today[1];
    var fmt = function (m) { return Math.floor(m / 60) + ':' + ('0' + (m % 60)).slice(-2); };
    el.classList.toggle('is-open', !!open);
    var label = el.getAttribute('data-label') ? el.getAttribute('data-label') + ': ' : '';
    if (open) el.textContent = label + 'відчинено до ' + fmt(today[1]);
    else {
      var next = null;
      for (var i = 0; i < 7; i++) {
        var dd = (now.day + i) % 7, t = s[String(dd)];
        if (t && (i > 0 || now.min < t[0])) { next = { i: i, t: t }; break; }
      }
      var dn = ['у неділю', 'у понеділок', 'у вівторок', 'у середу', 'у четвер', 'у пʼятницю', 'у суботу'];
      var compact = el.hasAttribute('data-compact');
      var when = !next ? '' : (next.i === 0 ? (compact ? '' : 'сьогодні ') : next.i === 1 ? 'завтра ' : dn[(now.day + next.i) % 7] + ' ') + 'о ' + fmt(next.t[0]);
      el.textContent = label + 'зачинено' + (when ? (compact ? ', відкриємось ' : ' · відкриємось ') + when : '');
    }
  });

  /* ---------- hero video: load only when worth it ---------- */
  $$('video[data-src]').forEach(function (v) {
    var conn = navigator.connection || {};
    var small = w.matchMedia('(max-width: 640px)').matches;
    if (reduceMotion || conn.saveData || /2g/.test(conn.effectiveType || '') || small) return;
    var load = function () {
      var src = d.createElement('source'); src.src = v.getAttribute('data-src'); src.type = 'video/mp4';
      v.appendChild(src); v.load();
      var p = v.play(); if (p && p.catch) p.catch(function () {});
      var t = v.parentNode.querySelector('.video-toggle'); if (t) t.hidden = false;
    };
    if ('IntersectionObserver' in w) {
      var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { io.disconnect(); load(); } }); });
      io.observe(v);
    } else load();
  });
  $$('.video-toggle').forEach(function (b) {
    b.addEventListener('click', function () {
      var v = b.parentNode.querySelector('video'); if (!v) return;
      if (v.paused) { v.play(); b.classList.remove('is-paused'); b.setAttribute('aria-label', 'Зупинити відео'); }
      else { v.pause(); b.classList.add('is-paused'); b.setAttribute('aria-label', 'Відтворити відео'); }
    });
  });

  /* ---------- reveal on scroll + counters ---------- */
  if ('IntersectionObserver' in w && !reduceMotion) {
    var ro = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.classList.add('is-in'); ro.unobserve(e.target);
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    $$('.reveal').forEach(function (el) { ro.observe(el); });
    var co = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (!e.isIntersecting) return; co.unobserve(e.target);
        var el = e.target, end = parseInt(el.getAttribute('data-count'), 10), suffix = el.getAttribute('data-suffix') || '', t0 = null;
        var step = function (ts) {
          if (!t0) t0 = ts; var k = Math.min(1, (ts - t0) / 1400); k = 1 - Math.pow(1 - k, 3);
          el.textContent = Math.round(end * k) + suffix; if (k < 1) requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
      });
    }, { threshold: 0.6 });
    $$('[data-count]').forEach(function (el) { co.observe(el); });
  } else {
    $$('.reveal').forEach(function (el) { el.classList.add('is-in'); });
  }

  /* ---------- tabs (generic) ---------- */
  $$('[role="tablist"]').forEach(function (list) {
    var tabs = $$('[role="tab"]', list);
    var select = function (tab, focus) {
      tabs.forEach(function (t) {
        var on = t === tab; t.setAttribute('aria-selected', on ? 'true' : 'false'); t.tabIndex = on ? 0 : -1;
        var p = d.getElementById(t.getAttribute('aria-controls')); if (p) p.hidden = !on;
      });
      if (focus) tab.focus();
    };
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(t); });
      t.addEventListener('keydown', function (e) {
        var k = e.key, n = null;
        if (k === 'ArrowRight' || k === 'ArrowDown') n = tabs[(i + 1) % tabs.length];
        if (k === 'ArrowLeft' || k === 'ArrowUp') n = tabs[(i - 1 + tabs.length) % tabs.length];
        if (k === 'Home') n = tabs[0]; if (k === 'End') n = tabs[tabs.length - 1];
        if (n) { e.preventDefault(); select(n, true); }
      });
    });
  });

  /* ---------- horizontal rails ---------- */
  $$('[data-rail]').forEach(function (wrap) {
    var rail = $('.team-rail', wrap), prev = $('[data-rail-prev]', wrap), next = $('[data-rail-next]', wrap);
    if (!rail) return;
    var upd = function () {
      if (prev) prev.disabled = rail.scrollLeft < 8;
      if (next) next.disabled = rail.scrollLeft + rail.clientWidth > rail.scrollWidth - 8;
    };
    var by = function (dir) { rail.scrollBy({ left: dir * rail.clientWidth * .8, behavior: reduceMotion ? 'auto' : 'smooth' }); };
    if (prev) prev.addEventListener('click', function () { by(-1); });
    if (next) next.addEventListener('click', function () { by(1); });
    rail.addEventListener('scroll', upd, { passive: true }); w.addEventListener('resize', upd); upd();
  });

  /* ---------- lightbox ---------- */
  var lb = $('#lightbox');
  if (lb && lb.showModal) {
    var lbImg = $('img', lb), lbCount = $('.lightbox__count', lb), group = [], idx = 0;
    var show = function (i) {
      idx = (i + group.length) % group.length; var a = group[idx];
      lbImg.src = a.getAttribute('href'); lbImg.alt = ($('img', a) || {}).alt || '';
      lbCount.textContent = (idx + 1) + ' / ' + group.length;
    };
    $$('[data-lightbox]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        group = $$('[data-lightbox="' + a.getAttribute('data-lightbox') + '"]');
        show(group.indexOf(a)); lb.showModal();
      });
    });
    $('.lightbox__prev', lb).addEventListener('click', function () { show(idx - 1); });
    $('.lightbox__next', lb).addEventListener('click', function () { show(idx + 1); });
    $('.lightbox__close', lb).addEventListener('click', function () { lb.close(); });
    lb.addEventListener('click', function (e) { if (e.target === lb || e.target.classList.contains('lightbox__inner')) lb.close(); });
    lb.addEventListener('keydown', function (e) { if (e.key === 'ArrowRight') show(idx + 1); if (e.key === 'ArrowLeft') show(idx - 1); });
    var tx = 0;
    lb.addEventListener('touchstart', function (e) { tx = e.touches[0].clientX; }, { passive: true });
    lb.addEventListener('touchend', function (e) { var dx = e.changedTouches[0].clientX - tx; if (Math.abs(dx) > 50) show(idx + (dx < 0 ? 1 : -1)); });
  }

  /* ---------- maps: load on demand ---------- */
  $$('[data-map]').forEach(function (box) {
    var btn = $('button', box);
    if (btn) btn.addEventListener('click', function () {
      var f = d.createElement('iframe');
      f.src = box.getAttribute('data-map'); f.loading = 'lazy'; f.title = box.getAttribute('data-title') || 'Мапа';
      f.referrerPolicy = 'no-referrer-when-downgrade'; f.allowFullscreen = true;
      box.innerHTML = ''; box.appendChild(f);
    });
  });

  /* ---------- price search + category spy ---------- */
  var ps = $('#price-search');
  if (ps) {
    var cats = $$('.price-cat'), empty = $('.price-empty');
    var norm = function (s) { return s.toLowerCase().replace(/[’'ʼ`]/g, '').replace(/\s+/g, ' ').trim(); };
    cats.forEach(function (c) { $$('tbody tr', c).forEach(function (tr) { var td = tr.cells[0]; td.setAttribute('data-raw', td.textContent); }); });
    ps.addEventListener('input', function () {
      var q = norm(ps.value), any = false;
      cats.forEach(function (c) {
        var catHit = q && norm($('h2', c).textContent).indexOf(q) > -1, n = 0;
        $$('tbody tr', c).forEach(function (tr) {
          var td = tr.cells[0], raw = td.getAttribute('data-raw'), hit = !q || catHit || norm(raw).indexOf(q) > -1;
          tr.classList.toggle('is-hidden', !hit); if (hit) n++;
          if (q && hit && !catHit) {
            var i = norm(raw).indexOf(q);
            td.innerHTML = i > -1 ? esc(raw.slice(0, i)) + '<mark>' + esc(raw.slice(i, i + q.length)) + '</mark>' + esc(raw.slice(i + q.length)) : esc(raw);
          } else td.textContent = raw;
        });
        c.hidden = n === 0; if (n) any = true;
      });
      if (empty) empty.classList.toggle('is-visible', !any);
    });
    var navLinks = $$('.price-nav a');
    if ('IntersectionObserver' in w && navLinks.length) {
      var spy = new IntersectionObserver(function (es) {
        es.forEach(function (e) {
          if (!e.isIntersecting) return;
          navLinks.forEach(function (a) {
            var on = a.getAttribute('href') === '#' + e.target.id; a.classList.toggle('is-active', on);
            if (on && a.parentNode.scrollWidth > a.parentNode.clientWidth) a.parentNode.scrollTo({ left: a.offsetLeft - 20, behavior: 'smooth' });
          });
        });
      }, { rootMargin: '-30% 0px -60% 0px' });
      cats.forEach(function (c) { spy.observe(c); });
    }
  }
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  /* ---------- team filter ---------- */
  var tf = $('[data-team-filter]');
  if (tf) {
    var chips = $$('.chip', tf);
    chips.forEach(function (ch) {
      ch.addEventListener('click', function () {
        var f = ch.getAttribute('data-filter');
        chips.forEach(function (c) { c.setAttribute('aria-pressed', c === ch ? 'true' : 'false'); });
        $$('.team-group').forEach(function (g) { g.hidden = f !== 'all' && g.getAttribute('data-group') !== f; });
        var top = $('#team-top'); if (top && w.scrollY > top.offsetTop) top.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth' });
      });
    });
  }

  /* ==========================================================================
     Booking: modal + forms
     ========================================================================== */
  var modal = $('#booking');
  var DOCTORS = CFG.doctors || {};

  function fillDoctors(form, branch, preset) {
    var sel = form.querySelector('select[name="doctor"]'); if (!sel) return;
    var list = DOCTORS[branch] || [];
    sel.innerHTML = '<option value="">Будь-який лікар / не знаю</option>' + list.map(function (n) {
      return '<option' + (n === preset ? ' selected' : '') + '>' + esc(n) + '</option>';
    }).join('');
  }
  function fillServices(form, branch, preset) {
    var sel = form.querySelector('select[name="service"]'); if (!sel) return;
    var list = (CFG.services || {})[branch] || [];
    sel.innerHTML = '<option value="">Оберіть напрям</option>' + list.map(function (n) {
      return '<option' + (n === preset ? ' selected' : '') + '>' + esc(n) + '</option>';
    }).join('');
  }
  function setBranch(form, branch, svc, doc) {
    var r = form.querySelector('input[name="branch"][value="' + branch + '"]');
    if (r && r.type === 'radio') r.checked = true;
    else { var h = form.querySelector('input[type="hidden"][name="branch"]'); if (h) h.value = branch; }
    fillServices(form, branch, svc); fillDoctors(form, branch, doc);
    var alt = form.querySelector('[data-branch-phone]');
    if (alt && CFG.phones && CFG.phones[branch]) { alt.href = CFG.phones[branch].href; alt.textContent = CFG.phones[branch].label; }
  }
  $$('form[data-lead]').forEach(function (form) {
    var b0 = (form.querySelector('input[name="branch"]:checked') || form.querySelector('input[type="hidden"][name="branch"]') || {}).value || 'medpractice';
    setBranch(form, b0, form.getAttribute('data-service') || '', form.getAttribute('data-doctor') || '');
    $$('input[name="branch"]', form).forEach(function (r) { r.addEventListener('change', function () { setBranch(form, r.value); }); });
    var phone = form.querySelector('input[name="phone"]');
    if (phone) {
      phone.addEventListener('focus', function () { if (!phone.value) phone.value = '+380 '; });
      phone.addEventListener('blur', function () { if (phone.value.replace(/\D/g, '') === '380') phone.value = ''; });
      phone.addEventListener('input', function () { phone.value = formatPhone(phone.value); });
    }
    form.addEventListener('submit', function (e) { e.preventDefault(); submitLead(form); });
  });

  function formatPhone(v) {
    var digits = v.replace(/\D/g, '');
    if (!digits) return /\+/.test(v) ? '+' : '';
    if (digits.length < 3 && '380'.indexOf(digits) === 0) return '+' + digits;
    if (digits.indexOf('380') !== 0) {
      if (digits.charAt(0) === '0') digits = '38' + digits; else if (digits.slice(0, 2) === '80') digits = '3' + digits; else digits = '380' + digits;
    }
    var rest = digits.slice(3).replace(/^0+/, '');
    // повторно введений код країни (+380 вже підставлено): 38067… → 67…
    if (/^380?/.test(rest) && rest.length > 9) rest = rest.replace(/^380?/, '').replace(/^0+/, '');
    rest = rest.slice(0, /^38/.test(rest) ? 12 : 9);
    var r = '+380';
    if (rest.length) r += ' ' + rest.slice(0, 2);
    if (rest.length > 2) r += ' ' + rest.slice(2, 5);
    if (rest.length > 5) r += ' ' + rest.slice(5, 7);
    if (rest.length > 7) r += ' ' + rest.slice(7);
    return r;
  }
  function validate(form) {
    var ok = true;
    $$('.field', form).forEach(function (f) { f.classList.remove('is-invalid'); });
    var name = form.querySelector('[name="name"]'), phone = form.querySelector('[name="phone"]');
    if (name && name.value.trim().length < 2) { name.closest('.field').classList.add('is-invalid'); ok = false; }
    if (phone && phone.value.replace(/\D/g, '').length !== 12) { phone.closest('.field').classList.add('is-invalid'); ok = false; }
    if (!ok) { var first = form.querySelector('.is-invalid input'); if (first) first.focus(); }
    return ok;
  }
  function submitLead(form) {
    if (!validate(form)) return;
    if (form.querySelector('.hp input') && form.querySelector('.hp input').value) return; // bot
    var fd = new FormData(form), data = {};
    fd.forEach(function (v, k) { data[k] = v; });
    var branch = data.branch || 'medpractice';
    data.branch_name = branch === 'dentistry' ? 'Стоматологія' : 'Медична практика';
    data.page = location.href; data.page_title = d.title; data.sent_at = new Date().toISOString();
    try {
      var u = new URLSearchParams(location.search);
      ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'gclid', 'fbclid'].forEach(function (k) { if (u.get(k)) data[k] = u.get(k); });
    } catch (e) {}
    var btn = form.querySelector('[type="submit"]'); btn.setAttribute('aria-busy', 'true');
    var done = function (delivered) {
      btn.removeAttribute('aria-busy');
      showSuccess(data, delivered);
      form.reset(); setBranch(form, branch);
      try { w.dataLayer = w.dataLayer || []; w.dataLayer.push({ event: 'lead_submit', branch: branch, delivered: delivered }); } catch (e) {}
    };
    if (CFG.leadEndpoint) {
      fetch(CFG.leadEndpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data), mode: CFG.leadMode || 'cors' })
        .then(function (r) { if (!r.ok && r.type !== 'opaque') throw new Error(r.status); done(true); })
        .catch(function () { done(false); });
    } else {
      setTimeout(function () { done(false); }, 400);
    }
  }
  function showSuccess(data, delivered) {
    var target = modal;
    if (!target) return;
    if (!target.open) openModal({});
    target.classList.add('is-success');
    var ok = $('[data-success="ok"]', target), fb = $('[data-success="fallback"]', target);
    if (ok) ok.hidden = !delivered; if (fb) fb.hidden = delivered;
    var branch = data.branch || 'medpractice', ph = (CFG.phones || {})[branch];
    $$('[data-success-phone]', target).forEach(function (a) { if (ph) { a.href = ph.href; $('span', a).textContent = ph.label; } });
    var vb = $('[data-success-viber]', target);
    if (vb && CFG.viber && CFG.viber[branch]) {
      var msg = 'Запис на прийом (' + data.branch_name + '). ' + data.name + ', ' + data.phone + (data.service ? '. Напрям: ' + data.service : '') + (data.doctor ? '. Лікар: ' + data.doctor : '') + (data.comment ? '. ' + data.comment : '');
      vb.href = CFG.viber[branch] + '&draft=' + encodeURIComponent(msg);
    }
  }
  function openModal(opts) {
    if (!modal) return;
    modal.classList.remove('is-success');
    var form = $('form', modal);
    var branch = opts.branch || (d.body.getAttribute('data-branch') || 'medpractice');
    setBranch(form, branch, opts.service || '', opts.doctor || '');
    var more = $('.form__more', form); if (more) more.open = !!(opts.service || opts.doctor);
    var title = $('#booking-title', modal);
    if (title) title.textContent = opts.doctor ? 'Запис до лікаря' : 'Запис на прийом';
    var sub = $('#booking-sub', modal);
    if (sub) sub.textContent = opts.doctor ? opts.doctor + (opts.role ? ' · ' + opts.role : '') : 'Залиште номер — адміністратор зателефонує, підбере зручний час і лікаря.';
    if (modal.showModal) modal.showModal(); else modal.setAttribute('open', '');
    setTimeout(function () { var n = form.querySelector('[name="name"]'); if (n && !('ontouchstart' in w)) n.focus(); }, 60);
  }
  if (modal) {
    $$('[data-modal-close]', modal).forEach(function (b) { b.addEventListener('click', function () { modal.close(); }); });
    modal.addEventListener('click', function (e) {
      var r = modal.getBoundingClientRect();
      if (e.target === modal && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)) modal.close();
    });
  }
  d.addEventListener('click', function (e) {
    var t = e.target.closest('[data-book]');
    if (t) {
      e.preventDefault();
      openModal({ branch: t.getAttribute('data-branch'), service: t.getAttribute('data-service'), doctor: t.getAttribute('data-doctor'), role: t.getAttribute('data-role') });
      return;
    }
    var c = e.target.closest('[data-call]');
    if (c) { var cs = $('#call-sheet'); if (cs && cs.showModal) { e.preventDefault(); cs.showModal(); } }
  });
  var cs = $('#call-sheet');
  if (cs) {
    $$('[data-modal-close]', cs).forEach(function (b) { b.addEventListener('click', function () { cs.close(); }); });
    cs.addEventListener('click', function (e) { if (e.target === cs) cs.close(); });
  }
  if (/[#&]book\b/.test(location.hash)) openModal({});
})();
