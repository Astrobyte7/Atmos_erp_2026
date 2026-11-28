/* ATMOS ERP - dependency free SVG charts ----------------------------------
   Works offline. Every chart auto-initialises from:
     <div class="chart-host" data-chart-type="donut"
          data-chart='[{"label":"CBG","value":42.1,"colour":"#4E9A2F"}]'
          data-unit="Cr" data-height="200"></div>
--------------------------------------------------------------------------- */
(function () {
  'use strict';

  var NS = 'http://www.w3.org/2000/svg';
  var PALETTE = ['#1B4F8F', '#4E9A2F', '#7A5CC4', '#C4762F', '#2E8B92',
                 '#C0392B', '#D89A16', '#5B6B80', '#4B7BB5', '#8FB84E'];

  function el(name, attrs, text) {
    var n = document.createElementNS(NS, name);
    for (var k in attrs) {
      if (attrs[k] !== null && attrs[k] !== undefined) n.setAttribute(k, attrs[k]);
    }
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function svgRoot(w, h) {
    var s = el('svg', {
      viewBox: '0 0 ' + w + ' ' + h,
      preserveAspectRatio: 'xMidYMid meet',
      class: 'chart', width: '100%', height: h
    });
    return s;
  }

  function fmt(n) {
    if (n === null || n === undefined || isNaN(n)) return '0';
    var a = Math.abs(n);
    if (a >= 1000) return (Math.round(n * 10) / 10).toLocaleString('en-IN');
    if (a >= 100) return Math.round(n).toString();
    if (a >= 10) return (Math.round(n * 10) / 10).toString();
    return (Math.round(n * 100) / 100).toString();
  }

  function niceTop(max) {
    if (max <= 0) return 1;
    var mag = Math.pow(10, Math.floor(Math.log(max) / Math.LN10));
    var norm = max / mag;
    var step = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10;
    return step * mag;
  }

  function truncate(s, n) {
    s = String(s);
    return s.length > n ? s.slice(0, n - 1) + '…' : s;
  }

  /* ---------------- Vertical bars ---------------- */
  function bar(host, data, opts) {
    opts = opts || {};
    var W = 640, H = opts.height || 220;
    var rot = opts.rotate !== false;
    var padL = rot ? 62 : 42, padR = 12, padT = 14, padB = rot ? 52 : 30;
    var s = svgRoot(W, H);
    if (!data.length) { host.appendChild(empty(W, H)); return; }

    var vals = data.map(function (d) { return +d.value || 0; });
    var top = niceTop(Math.max.apply(null, vals) || 1);
    var iw = W - padL - padR, ih = H - padT - padB;
    var step = iw / data.length;
    var bw = Math.min(step * 0.58, 44);

    for (var g = 0; g <= 4; g++) {
      var y = padT + ih - (ih * g / 4);
      s.appendChild(el('line', { x1: padL, y1: y, x2: W - padR, y2: y, class: 'grid-line' }));
      s.appendChild(el('text', {
        x: padL - 7, y: y + 3.5, 'text-anchor': 'end', class: 'val'
      }, fmt(top * g / 4)));
    }

    data.forEach(function (d, i) {
      var v = +d.value || 0;
      var h = Math.max(v / top * ih, v > 0 ? 2 : 0);
      var x = padL + step * i + (step - bw) / 2;
      var y = padT + ih - h;
      var r = el('rect', {
        x: x, y: y, width: bw, height: h, rx: 2,
        fill: d.colour || opts.colour || PALETTE[i % PALETTE.length],
        class: 'bar-r'
      });
      r.appendChild(el('title', {}, d.label + ': ' + fmt(v) + (opts.unit ? ' ' + opts.unit : '')));
      s.appendChild(r);
      if (v > 0) {
        s.appendChild(el('text', {
          x: x + bw / 2, y: y - 5, 'text-anchor': 'middle', class: 'val'
        }, fmt(v)));
      }
      var lbl = el('text', {
        x: x + bw / 2, y: padT + ih + 15, 'text-anchor': opts.rotate === false ? 'middle' : 'end',
        class: 'lbl'
      }, truncate(d.label, 16));
      if (opts.rotate !== false) {
        lbl.setAttribute('transform', 'rotate(-32 ' + (x + bw / 2) + ' ' + (padT + ih + 15) + ')');
      }
      s.appendChild(lbl);
    });

    s.appendChild(el('line', {
      x1: padL, y1: padT + ih, x2: W - padR, y2: padT + ih, class: 'axis-line'
    }));
    host.appendChild(s);
  }

  /* ---------------- Grouped bars (two series) ---------------- */
  function grouped(host, data, opts) {
    opts = opts || {};
    var W = 640, H = opts.height || 220;
    var padL = 42, padR = 12, padT = 14, padB = 40;
    var s = svgRoot(W, H);
    if (!data.length) { host.appendChild(empty(W, H)); return; }

    var all = [];
    data.forEach(function (d) { all.push(+d.value || 0, +d.value2 || 0); });
    var top = niceTop(Math.max.apply(null, all) || 1);
    var iw = W - padL - padR, ih = H - padT - padB;
    var step = iw / data.length;
    var bw = Math.min(step * 0.28, 22);
    var c1 = opts.colour || '#1B4F8F', c2 = opts.colour2 || '#4E9A2F';

    for (var g = 0; g <= 4; g++) {
      var y = padT + ih - (ih * g / 4);
      s.appendChild(el('line', { x1: padL, y1: y, x2: W - padR, y2: y, class: 'grid-line' }));
      s.appendChild(el('text', { x: padL - 7, y: y + 3.5, 'text-anchor': 'end', class: 'val' },
        fmt(top * g / 4)));
    }

    data.forEach(function (d, i) {
      [[+d.value || 0, c1, opts.label1 || 'Series 1', -bw * 0.55],
       [+d.value2 || 0, c2, opts.label2 || 'Series 2', bw * 0.55]].forEach(function (p) {
        var h = Math.max(p[0] / top * ih, p[0] > 0 ? 2 : 0);
        var x = padL + step * i + step / 2 + p[3] - bw / 2;
        var r = el('rect', {
          x: x, y: padT + ih - h, width: bw, height: h, rx: 2, fill: p[1], class: 'bar-r'
        });
        r.appendChild(el('title', {}, p[2] + ' - ' + d.label + ': ' + fmt(p[0])));
        s.appendChild(r);
      });
      s.appendChild(el('text', {
        x: padL + step * i + step / 2, y: padT + ih + 15,
        'text-anchor': 'middle', class: 'lbl'
      }, truncate(d.label, 10)));
    });

    s.appendChild(el('line', { x1: padL, y1: padT + ih, x2: W - padR, y2: padT + ih, class: 'axis-line' }));
    host.appendChild(s);
    host.appendChild(legendEl([
      { label: opts.label1 || 'Series 1', colour: c1 },
      { label: opts.label2 || 'Series 2', colour: c2 }
    ]));
  }

  /* ---------------- Horizontal bars ---------------- */
  function hbar(host, data, opts) {
    opts = opts || {};
    var rowH = opts.rowHeight || 26;
    var W = 640, H = Math.max(data.length * rowH + 16, 60);
    var padL = opts.labelWidth || 180, padR = 44;
    var s = svgRoot(W, H);
    if (!data.length) { host.appendChild(empty(W, 90)); return; }

    var top = opts.max || niceTop(Math.max.apply(null, data.map(function (d) {
      return +d.value || 0;
    })) || 1);
    var iw = W - padL - padR;

    data.forEach(function (d, i) {
      var y = 8 + i * rowH;
      var v = +d.value || 0;
      var w = Math.max(v / top * iw, v > 0 ? 2 : 0);
      s.appendChild(el('text', {
        x: padL - 10, y: y + rowH / 2 + 1, 'text-anchor': 'end', class: 'lbl'
      }, truncate(d.label, 30)));
      s.appendChild(el('rect', {
        x: padL, y: y + rowH / 2 - 6, width: iw, height: 12, rx: 3, fill: '#EDF1F7'
      }));
      var r = el('rect', {
        x: padL, y: y + rowH / 2 - 6, width: w, height: 12, rx: 3,
        fill: d.colour || opts.colour || PALETTE[i % PALETTE.length], class: 'bar-r'
      });
      r.appendChild(el('title', {}, d.label + ': ' + fmt(v) + (opts.unit ? ' ' + opts.unit : '')));
      s.appendChild(r);
      s.appendChild(el('text', {
        x: padL + iw + 8, y: y + rowH / 2 + 4, class: 'val'
      }, fmt(v) + (opts.suffix || '')));
    });
    host.appendChild(s);
  }

  /* ---------------- Donut ---------------- */
  function donut(host, data, opts) {
    opts = opts || {};
    data = data.filter(function (d) { return (+d.value || 0) > 0; });
    var size = opts.size || 190;
    var s = svgRoot(size, size);
    if (!data.length) { host.appendChild(empty(size, size)); return; }

    var total = data.reduce(function (a, d) { return a + (+d.value || 0); }, 0);
    var cx = size / 2, cy = size / 2, R = size / 2 - 6, r = R * (opts.thickness || 0.58);
    var angle = -Math.PI / 2;

    data.forEach(function (d, i) {
      var frac = (+d.value || 0) / total;
      var sweep = frac * Math.PI * 2;
      var a2 = angle + sweep;
      var big = sweep > Math.PI ? 1 : 0;
      // A single segment covering the whole circle has no arc to draw:
      // a stroked circle gives a clean ring where a path would self-close
      // into a filled disc.
      if (frac > 0.999) {
        var ring = el('circle', {
          cx: cx, cy: cy, r: (R + r) / 2,
          fill: 'none',
          stroke: d.colour || PALETTE[i % PALETTE.length],
          'stroke-width': R - r,
          class: 'bar-r'
        });
        ring.appendChild(el('title', {}, d.label + ': ' + fmt(d.value) + ' (100%)'));
        s.appendChild(ring);
        angle = a2;
        return;
      }

      var path = 'M ' + (cx + R * Math.cos(angle)) + ' ' + (cy + R * Math.sin(angle)) +
             ' A ' + R + ' ' + R + ' 0 ' + big + ' 1 ' +
             (cx + R * Math.cos(a2)) + ' ' + (cy + R * Math.sin(a2)) +
             ' L ' + (cx + r * Math.cos(a2)) + ' ' + (cy + r * Math.sin(a2)) +
             ' A ' + r + ' ' + r + ' 0 ' + big + ' 0 ' +
             (cx + r * Math.cos(angle)) + ' ' + (cy + r * Math.sin(angle)) + ' Z';

      var p = el('path', {
        d: path, fill: d.colour || PALETTE[i % PALETTE.length],
        stroke: '#fff', 'stroke-width': 1.5, class: 'bar-r'
      });
      p.appendChild(el('title', {}, d.label + ': ' + fmt(d.value) +
        ' (' + Math.round(frac * 100) + '%)'));
      s.appendChild(p);
      angle = a2;
    });

    s.appendChild(el('text', {
      x: cx, y: cy - 2, 'text-anchor': 'middle',
      style: 'font-family:IBM Plex Mono,monospace;font-size:20px;font-weight:600;fill:#13294B'
    }, opts.centre !== undefined ? opts.centre : fmt(total)));
    s.appendChild(el('text', {
      x: cx, y: cy + 14, 'text-anchor': 'middle',
      style: 'font-family:IBM Plex Sans Condensed,sans-serif;font-size:9px;' +
             'letter-spacing:.14em;text-transform:uppercase;fill:#6B7C93'
    }, (opts.centreLabel || 'TOTAL').toUpperCase()));

    // Lock the intrinsic size: width:100% on an SVG with a square viewBox
    // scales height with it, which overflowed narrow cards.
    s.setAttribute('width', size);
    s.setAttribute('height', size);
    s.style.width = size + 'px';
    s.style.height = size + 'px';
    s.style.maxWidth = '100%';

    var wrap = document.createElement('div');
    wrap.className = 'donut-wrap';
    var chartBox = document.createElement('div');
    chartBox.style.flex = '0 1 ' + size + 'px';
    chartBox.style.maxWidth = size + 'px';
    chartBox.style.minWidth = '0';
    chartBox.appendChild(s);
    wrap.appendChild(chartBox);
    wrap.appendChild(legendEl(data.map(function (d, i) {
      return {
        label: d.label, colour: d.colour || PALETTE[i % PALETTE.length],
        value: fmt(d.value) + (opts.unit ? ' ' + opts.unit : ''), extra: d.extra
      };
    })));
    host.appendChild(wrap);
  }

  /* ---------------- Line / area ---------------- */
  function line(host, data, opts) {
    opts = opts || {};
    var W = 640, H = opts.height || 200;
    var padL = 40, padR = 14, padT = 14, padB = 32;
    var s = svgRoot(W, H);
    if (!data.length) { host.appendChild(empty(W, H)); return; }

    var vals = data.map(function (d) { return +d.value || 0; });
    var top = niceTop(Math.max.apply(null, vals) || 1);
    var iw = W - padL - padR, ih = H - padT - padB;
    var stepX = data.length > 1 ? iw / (data.length - 1) : 0;
    var colour = opts.colour || '#1B4F8F';

    for (var g = 0; g <= 4; g++) {
      var y = padT + ih - (ih * g / 4);
      s.appendChild(el('line', { x1: padL, y1: y, x2: W - padR, y2: y, class: 'grid-line' }));
      s.appendChild(el('text', { x: padL - 7, y: y + 3.5, 'text-anchor': 'end', class: 'val' },
        fmt(top * g / 4)));
    }

    var pts = data.map(function (d, i) {
      return [padL + stepX * i, padT + ih - (+d.value || 0) / top * ih];
    });
    var dPath = pts.map(function (p, i) {
      return (i ? 'L ' : 'M ') + p[0].toFixed(1) + ' ' + p[1].toFixed(1);
    }).join(' ');

    var gid = 'grad' + Math.random().toString(36).slice(2, 8);
    var defs = el('defs', {});
    var lg = el('linearGradient', { id: gid, x1: 0, y1: 0, x2: 0, y2: 1 });
    lg.appendChild(el('stop', { offset: '0%', 'stop-color': colour, 'stop-opacity': .22 }));
    lg.appendChild(el('stop', { offset: '100%', 'stop-color': colour, 'stop-opacity': 0 }));
    defs.appendChild(lg);
    s.appendChild(defs);

    s.appendChild(el('path', {
      d: dPath + ' L ' + pts[pts.length - 1][0] + ' ' + (padT + ih) +
         ' L ' + pts[0][0] + ' ' + (padT + ih) + ' Z',
      fill: 'url(#' + gid + ')'
    }));
    s.appendChild(el('path', {
      d: dPath, fill: 'none', stroke: colour, 'stroke-width': 2,
      'stroke-linejoin': 'round', 'stroke-linecap': 'round'
    }));

    pts.forEach(function (p, i) {
      var c = el('circle', { cx: p[0], cy: p[1], r: 3, fill: '#fff', stroke: colour, 'stroke-width': 2 });
      c.appendChild(el('title', {}, data[i].label + ': ' + fmt(data[i].value)));
      s.appendChild(c);
      if (i % Math.ceil(data.length / 8) === 0 || i === data.length - 1) {
        s.appendChild(el('text', {
          x: p[0], y: padT + ih + 15, 'text-anchor': 'middle', class: 'lbl'
        }, truncate(data[i].label, 8)));
      }
    });

    s.appendChild(el('line', { x1: padL, y1: padT + ih, x2: W - padR, y2: padT + ih, class: 'axis-line' }));
    host.appendChild(s);
  }

  /* ---------------- Shared bits ---------------- */
  function empty(w, h) {
    var s = svgRoot(w, h);
    s.appendChild(el('text', {
      x: w / 2, y: h / 2, 'text-anchor': 'middle', class: 'lbl'
    }, 'Nothing to plot yet'));
    return s;
  }

  function legendEl(items) {
    var d = document.createElement('div');
    d.className = 'legend';
    items.forEach(function (it) {
      var row = document.createElement('div');
      row.className = 'legend-item';
      var sw = document.createElement('i');
      sw.style.background = it.colour;
      row.appendChild(sw);
      var txt = document.createElement('div');
      txt.innerHTML = it.label +
        (it.value !== undefined ? ' <b>' + it.value + '</b>' : '') +
        (it.extra ? ' <span>' + it.extra + '</span>' : '');
      row.appendChild(txt);
      d.appendChild(row);
    });
    return d;
  }

  var TYPES = { bar: bar, hbar: hbar, donut: donut, line: line, grouped: grouped };

  function render(host) {
    var raw = host.getAttribute('data-chart');
    if (!raw) return;
    var data;
    try { data = JSON.parse(raw); } catch (e) { return; }
    var type = host.getAttribute('data-chart-type') || 'bar';
    var opts = {
      unit: host.getAttribute('data-unit') || '',
      suffix: host.getAttribute('data-suffix') || '',
      height: parseInt(host.getAttribute('data-height'), 10) || undefined,
      size: parseInt(host.getAttribute('data-size'), 10) || undefined,
      colour: host.getAttribute('data-colour') || undefined,
      colour2: host.getAttribute('data-colour2') || undefined,
      label1: host.getAttribute('data-label1') || undefined,
      label2: host.getAttribute('data-label2') || undefined,
      centreLabel: host.getAttribute('data-centre-label') || undefined,
      centre: host.getAttribute('data-centre') || undefined,
      labelWidth: parseInt(host.getAttribute('data-label-width'), 10) || undefined,
      max: parseFloat(host.getAttribute('data-max')) || undefined,
      rowHeight: parseInt(host.getAttribute('data-row-height'), 10) || undefined,
      rotate: host.getAttribute('data-rotate') !== 'false'
    };
    host.innerHTML = '';
    (TYPES[type] || bar)(host, data, opts);
  }

  function initAll() {
    document.querySelectorAll('.chart-host').forEach(render);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAll);
  } else {
    initAll();
  }

  window.AtmosCharts = { render: render, initAll: initAll, palette: PALETTE };
})();
