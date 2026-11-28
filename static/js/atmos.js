/* ATMOS ERP - interface behaviour ------------------------------------------ */
(function () {
  'use strict';

  /* ---------- Modals ---------- */
  window.openModal = function (id, preset) {
    var el = document.getElementById(id);
    if (!el) return;
    var form = el.querySelector('form');
    if (form) {
      form.reset();
      // clear hidden id so the form creates instead of edits
      var hid = form.querySelector('input[name="id"]');
      if (hid) hid.value = '';
      if (preset) {
        Object.keys(preset).forEach(function (k) {
          var f = form.querySelector('[name="' + k + '"]');
          if (!f) return;
          if (f.type === 'checkbox') f.checked = !!preset[k];
          else f.value = preset[k] === null || preset[k] === undefined ? '' : preset[k];
        });
      }
      var titleEl = el.querySelector('[data-modal-title]');
      if (titleEl) {
        titleEl.textContent = (preset && preset.id)
          ? titleEl.dataset.editTitle || titleEl.textContent
          : titleEl.dataset.newTitle || titleEl.textContent;
      }
    }
    el.classList.add('open');
    document.body.style.overflow = 'hidden';
    var first = el.querySelector('input:not([type=hidden]), select, textarea');
    if (first) setTimeout(function () { first.focus(); }, 60);
  };

  window.closeModal = function (id) {
    var el = id ? document.getElementById(id) : document.querySelector('.modal-bg.open');
    if (!el) return;
    el.classList.remove('open');
    document.body.style.overflow = '';
  };

  /* Edit helper: fills a form from a data-row JSON blob */
  window.editRow = function (modalId, json) {
    var data = typeof json === 'string' ? JSON.parse(json) : json;
    openModal(modalId, data);
  };

  document.addEventListener('click', function (e) {
    if (e.target.classList && e.target.classList.contains('modal-bg')) closeModal();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { closeModal(); closeAllPops(); }
  });

  /* ---------- Popovers ---------- */
  function closeAllPops() {
    document.querySelectorAll('.pop.open').forEach(function (p) { p.classList.remove('open'); });
  }
  window.togglePop = function (id, ev) {
    if (ev) ev.stopPropagation();
    var el = document.getElementById(id);
    var wasOpen = el && el.classList.contains('open');
    closeAllPops();
    if (el && !wasOpen) el.classList.add('open');
  };
  document.addEventListener('click', closeAllPops);
  document.querySelectorAll('.pop').forEach(function (p) {
    p.addEventListener('click', function (e) { e.stopPropagation(); });
  });

  /* ---------- Mobile rail ---------- */
  window.toggleRail = function () {
    var r = document.querySelector('.rail');
    if (r) r.classList.toggle('open');
  };

  /* ---------- Flash auto-dismiss ---------- */
  document.querySelectorAll('.flash').forEach(function (f) {
    setTimeout(function () {
      f.style.transition = 'opacity .3s, transform .3s';
      f.style.opacity = '0';
      f.style.transform = 'translateX(16px)';
      setTimeout(function () { f.remove(); }, 320);
    }, 6000);
  });

  /* ---------- Confirm before destructive submit ---------- */
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      if (!window.confirm(f.dataset.confirm)) e.preventDefault();
    });
  });

  /* ---------- Live table filter ---------- */
  document.querySelectorAll('[data-filter-table]').forEach(function (input) {
    input.addEventListener('input', function () {
      var table = document.querySelector(input.dataset.filterTable);
      if (!table) return;
      var q = input.value.toLowerCase().trim();
      var shown = 0;
      table.querySelectorAll('tbody tr').forEach(function (tr) {
        var hit = tr.textContent.toLowerCase().indexOf(q) !== -1;
        tr.style.display = hit ? '' : 'none';
        if (hit) shown++;
      });
      var counter = document.querySelector(input.dataset.counter || '#row-count');
      if (counter) counter.textContent = shown;
    });
  });

  /* ---------- Sortable tables ---------- */
  document.querySelectorAll('table.data thead th.sortable').forEach(function (th) {
    th.addEventListener('click', function () {
      var table = th.closest('table');
      var tbody = table.querySelector('tbody');
      var idx = Array.prototype.indexOf.call(th.parentNode.children, th);
      var asc = th.dataset.dir !== 'asc';
      th.parentNode.querySelectorAll('th').forEach(function (o) {
        o.dataset.dir = '';
        o.textContent = o.textContent.replace(/ [▲▼]$/, '');
      });
      th.dataset.dir = asc ? 'asc' : 'desc';
      th.textContent = th.textContent.replace(/ [▲▼]$/, '') + (asc ? ' ▲' : ' ▼');

      var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
      rows.sort(function (a, b) {
        var x = (a.children[idx] || {}).innerText || '';
        var y = (b.children[idx] || {}).innerText || '';
        var nx = parseFloat(x.replace(/[^0-9.\-]/g, ''));
        var ny = parseFloat(y.replace(/[^0-9.\-]/g, ''));
        var both = !isNaN(nx) && !isNaN(ny) && x.match(/\d/) && y.match(/\d/);
        if (both) return asc ? nx - ny : ny - nx;
        return asc ? x.localeCompare(y) : y.localeCompare(x);
      });
      rows.forEach(function (r) { tbody.appendChild(r); });
    });
  });

  /* ---------- Auto-submit filter forms ---------- */
  document.querySelectorAll('form[data-autosubmit] select, form[data-autosubmit] input[type=date]')
    .forEach(function (el) {
      el.addEventListener('change', function () { el.form.submit(); });
    });

  /* ---------- Task status quick change ---------- */
  window.setTaskStatus = function (id, status, el) {
    fetch('/tasks/' + id + '/status/' + encodeURIComponent(status), { method: 'POST' })
      .then(function (r) { return r.json(); })
      .then(function () { window.location.reload(); })
      .catch(function () { if (el) el.disabled = false; });
  };

  /* ---------- Notifications read ---------- */
  window.markRead = function () {
    fetch('/admin/notifications/read', { method: 'POST' })
      .then(function () {
        var pip = document.querySelector('#bell .pip');
        if (pip) pip.remove();
      });
  };

  /* ---------- Print ---------- */
  window.printPage = function () { window.print(); };

  /* ---------- Progress bar reveal ---------- */
  requestAnimationFrame(function () {
    document.querySelectorAll('.prog .bar i[data-w]').forEach(function (i) {
      i.style.width = i.dataset.w + '%';
    });
  });
})();

/* =========================================================================
   Command palette, global shortcuts and small niceties
   ========================================================================= */
(function () {
  'use strict';

  var bg = document.getElementById('cmdk');
  var input = document.getElementById('cmdk-q');
  var list = document.getElementById('cmdk-list');
  if (!bg || !input || !list) return;

  var items = [];      // flat list of selectable rows
  var sel = 0;
  var timer = null;
  var lastTerm = null;

  var ICONS = {
    layers: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    package: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
    'map-pin': '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
    tool: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>',
    'shopping-cart': '<circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>',
    truck: '<rect x="1" y="3" width="15" height="13"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/>',
    'file-text': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    'check-square': '<polyline points="9 11 12 14 22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    bell: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    'trending-up': '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    grid: '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/>',
    search: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>'
  };

  function svg(name) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" ' +
           'stroke-linecap="round" stroke-linejoin="round">' + (ICONS[name] || ICONS.grid) + '</svg>';
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function highlight(text, term) {
    var safe = esc(text);
    if (!term) return safe;
    var i = safe.toLowerCase().indexOf(term.toLowerCase());
    if (i === -1) return safe;
    return safe.slice(0, i) + '<mark>' + safe.slice(i, i + term.length) +
           '</mark>' + safe.slice(i + term.length);
  }

  window.openCmdk = function () {
    bg.classList.add('open');
    document.body.style.overflow = 'hidden';
    input.value = '';
    lastTerm = null;
    renderNav('');
    setTimeout(function () { input.focus(); }, 40);
  };

  function closeCmdk() {
    bg.classList.remove('open');
    document.body.style.overflow = '';
  }

  /* ---- default view: jump to a module ---- */
  function renderNav(term) {
    var nav = (window.ATMOS_NAV || []).filter(function (n) {
      if (!term) return true;
      var t = term.toLowerCase();
      return n.label.toLowerCase().indexOf(t) !== -1 ||
             n.code.toLowerCase().indexOf(t) !== -1 ||
             n.group.toLowerCase().indexOf(t) !== -1;
    });
    var html = '';
    if (nav.length) {
      html += '<div class="cmdk-group">Go to</div>';
      nav.forEach(function (n) {
        html += '<a class="cmdk-item" href="' + n.url + '">' + svg('grid') +
                '<span class="t">' + highlight(n.label, term) +
                '<small>' + esc(n.group) + '</small></span>' +
                '<span class="code">' + esc(n.code) + '</span></a>';
      });
    }
    if (term && term.length >= 2) {
      html += '<div class="cmdk-group">Records</div>' +
              '<div class="cmdk-none" style="padding:18px">Searching…</div>';
    } else if (!nav.length) {
      html += '<div class="cmdk-none">Nothing matches that.</div>';
    }
    list.innerHTML = html;
    collect();
  }

  function renderResults(term, data) {
    var nav = (window.ATMOS_NAV || []).filter(function (n) {
      var t = term.toLowerCase();
      return n.label.toLowerCase().indexOf(t) !== -1 || n.code.toLowerCase().indexOf(t) !== -1;
    });
    var html = '';
    if (nav.length) {
      html += '<div class="cmdk-group">Go to</div>';
      nav.forEach(function (n) {
        html += '<a class="cmdk-item" href="' + n.url + '">' + svg('grid') +
                '<span class="t">' + highlight(n.label, term) +
                '<small>' + esc(n.group) + '</small></span>' +
                '<span class="code">' + esc(n.code) + '</span></a>';
      });
    }
    (data.groups || []).forEach(function (g) {
      html += '<div class="cmdk-group">' + esc(g.label) + '</div>';
      g.hits.forEach(function (h) {
        html += '<a class="cmdk-item" href="' + h.url + '">' + svg(g.icon) +
                '<span class="t">' + highlight(h.title, term) +
                '<small>' + esc(h.subtitle) + '</small></span>' +
                (h.code ? '<span class="code">' + esc(h.code) + '</span>' : '') + '</a>';
      });
    });
    if (!html) {
      html = '<div class="cmdk-none">No match for &ldquo;' + esc(term) + '&rdquo;.</div>';
    } else {
      html += '<div class="cmdk-group">&nbsp;</div>' +
              '<a class="cmdk-item" href="/search/?q=' + encodeURIComponent(term) + '">' +
              svg('search') + '<span class="t">See all results for &ldquo;' + esc(term) +
              '&rdquo;<small>Open the full search page</small></span></a>';
    }
    list.innerHTML = html;
    collect();
  }

  function collect() {
    items = Array.prototype.slice.call(list.querySelectorAll('.cmdk-item'));
    sel = 0;
    paint();
  }

  function paint() {
    items.forEach(function (el, i) {
      el.classList.toggle('sel', i === sel);
      if (i === sel) el.scrollIntoView({ block: 'nearest' });
    });
  }

  input.addEventListener('input', function () {
    var term = input.value.trim();
    clearTimeout(timer);
    if (term.length < 2) { renderNav(term); return; }
    renderNav(term);
    timer = setTimeout(function () {
      if (term === lastTerm) return;
      lastTerm = term;
      fetch('/search/api?q=' + encodeURIComponent(term))
        .then(function (r) { return r.json(); })
        .then(function (d) { if (input.value.trim() === term) renderResults(term, d); })
        .catch(function () { renderNav(term); });
    }, 180);
  });

  bg.addEventListener('mousedown', function (e) { if (e.target === bg) closeCmdk(); });

  document.addEventListener('keydown', function (e) {
    var open = bg.classList.contains('open');
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target.tagName || ''));

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      open ? closeCmdk() : openCmdk();
      return;
    }
    if (e.key === '/' && !typing && !open) { e.preventDefault(); openCmdk(); return; }
    if (!open) return;

    if (e.key === 'Escape') { e.preventDefault(); closeCmdk(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(sel + 1, items.length - 1); paint(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(sel - 1, 0); paint(); }
    else if (e.key === 'Enter' && items[sel]) { e.preventDefault(); window.location.href = items[sel].href; }
  });

  /* ---- back to top ---- */
  var top = document.getElementById('to-top');
  if (top) {
    window.addEventListener('scroll', function () {
      top.classList.toggle('show', window.scrollY > 420);
    }, { passive: true });
  }

  /* ---- busy state on submit, so double-clicks cannot double-post ---- */
  document.querySelectorAll('form').forEach(function (f) {
    f.addEventListener('submit', function () {
      if (f.dataset.confirm) return;           // confirm dialogs handle their own flow
      var btn = f.querySelector('button[type=submit].btn-primary, button[type=submit].btn-green');
      if (btn) setTimeout(function () { btn.classList.add('is-busy'); }, 0);
    });
  });
})();

/* =========================================================================
   Auto table filter - any table big enough to need one gets a filter box
   in its card header, with a live match count.
   ========================================================================= */
(function () {
  'use strict';

  document.querySelectorAll('.card').forEach(function (card) {
    var table = card.querySelector('table.data');
    if (!table) return;
    var head = card.querySelector('.card-head');
    var body = table.querySelector('tbody');
    if (!head || !body) return;
    if (head.querySelector('.tbl-filter')) return;
    var rows = body.querySelectorAll('tr');
    if (rows.length < 8) return;                 // not worth the clutter

    var wrap = document.createElement('div');
    wrap.className = 'tbl-filter';
    wrap.innerHTML =
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round"><circle cx="11" cy="11" r="8"/>' +
      '<line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>' +
      '<input type="search" placeholder="Filter ' + rows.length + ' rows…" aria-label="Filter table">' +
      '<span class="n"></span>';
    head.appendChild(wrap);

    var input = wrap.querySelector('input');
    var count = wrap.querySelector('.n');

    input.addEventListener('input', function () {
      var q = input.value.toLowerCase().trim();
      var shown = 0;
      rows.forEach(function (tr) {
        var hit = !q || tr.textContent.toLowerCase().indexOf(q) !== -1;
        tr.style.display = hit ? '' : 'none';
        if (hit) shown++;
      });
      count.textContent = q ? shown + ' of ' + rows.length : '';
      count.classList.toggle('none', q && shown === 0);
    });
  });
})();

/* =========================================================================
   Lightweight toast, used by inline updates that save without a page reload
   ========================================================================= */
(function () {
  'use strict';
  var stack = document.querySelector('.flash-stack');

  window.toast = function (message, kind) {
    if (!stack) {
      stack = document.createElement('div');
      stack.className = 'flash-stack';
      document.body.appendChild(stack);
    }
    var el = document.createElement('div');
    el.className = 'flash ' + (kind || 'success');
    el.innerHTML =
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" ' +
      'stroke-linecap="round" stroke-linejoin="round">' +
      '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>' +
      '</svg><span></span>';
    el.querySelector('span').textContent = message;
    stack.appendChild(el);
    setTimeout(function () {
      el.style.transition = 'opacity .3s, transform .3s';
      el.style.opacity = '0';
      el.style.transform = 'translateX(16px)';
      setTimeout(function () { el.remove(); }, 320);
    }, 2600);
  };
})();
