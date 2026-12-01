/* Motor ASCII del portfolio: fondo térmico (campo) y escenas de las herramientas (art).
   Sin dependencias. Un solo requestAnimationFrame compartido por todos los lienzos de la página.
   window.JOMAscii = { field(canvas, opts), art(canvas), refreshAll(), initAll(), page }              */
(function () {
  'use strict';
  var d = document, root = d.documentElement;
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var canHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  var RAMP = ' .:-=+*#%@';
  var CELL_ASPECT = 5 / 3;            /* alto / ancho de una celda de la rejilla de las escenas */
  var instances = [];

  /* ---------- utilidades ---------- */
  var probe = d.createElement('canvas'); probe.width = probe.height = 1;
  var pctx = probe.getContext('2d');
  function rgb(str) {
    var m = /^#([0-9a-f]{6})$/i.exec(str);
    if (m) { var n = parseInt(m[1], 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
    pctx.clearRect(0, 0, 1, 1); pctx.fillStyle = '#000'; pctx.fillStyle = str; pctx.fillRect(0, 0, 1, 1);
    var p = pctx.getImageData(0, 0, 1, 1).data; return [p[0], p[1], p[2]];
  }
  function css(el, name, fb) { var v = getComputedStyle(el).getPropertyValue(name).trim(); return v || fb; }
  function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
  function col(c) { return 'rgb(' + Math.round(c[0]) + ',' + Math.round(c[1]) + ',' + Math.round(c[2]) + ')'; }
  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  function hash(n) { var x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
  function monoFont() { return css(root, '--font-mono', 'monospace'); }

  /* ---------- reloj compartido ---------- */
  var items = [], raf = 0;
  function wake() { if (!raf && !d.hidden) raf = requestAnimationFrame(tick); }
  function tick(now) {
    raf = 0; var any = false;
    for (var i = 0; i < items.length; i++) {
      var it = items[i]; if (!it.active) continue; any = true;
      if (now >= it.next) { it.next = now + 1000 / it.fps - 4; it.draw(now); }
    }
    if (any) raf = requestAnimationFrame(tick);
  }
  d.addEventListener('visibilitychange', wake);
  function register(it) { items.push(it); return it; }
  function unregister(it) { var k = items.indexOf(it); if (k > -1) items.splice(k, 1); }
  function watchSize(cv, fn) {
    var pend = false, go = function () { if (pend) return; pend = true; requestAnimationFrame(function () { pend = false; fn(); }); };
    if ('ResizeObserver' in window) { var ro = new ResizeObserver(go); ro.observe(cv); return function () { ro.disconnect(); }; }
    window.addEventListener('resize', go); return function () { window.removeEventListener('resize', go); };
  }
  function watchView(cv, it) {
    if (!('IntersectionObserver' in window)) { it.active = !reduce; wake(); return function () {}; }
    var io = new IntersectionObserver(function (es) { var on = es[es.length - 1].isIntersecting; it.on = on; it.active = on && !reduce; if (on && it.onEnter) it.onEnter(); wake(); }, { threshold: 0.05 });
    io.observe(cv); return function () { io.disconnect(); };
  }

  /* ======================================================================
     CAMPO TÉRMICO
     ====================================================================== */
  function field(cv, opts) {
    opts = opts || {};
    var ctx = cv.getContext('2d'), W = 0, H = 0, dpr = 1, cw = 12, ch = 18, cols = 0, rows = 0;
    var heat = new Float32Array(0), rings = [], k = 1, lastT = 0;
    var atlas = null, sw = 0, sh = 0, stops = [], sprites = 0;
    var LIFE = 3200, SPEED = 0.17;
    var narrow = window.matchMedia('(max-width: 40rem)');

    function palette() {
      stops = [];
      for (var i = 0; i < 5; i++) stops.push(rgb(css(cv, '--heat-' + i, i ? '#888888' : '#000000')));
    }
    function buildAtlas() {
      sw = Math.max(1, Math.round(cw * dpr)); sh = Math.max(1, Math.round(ch * dpr));
      atlas = d.createElement('canvas'); atlas.width = sw * 10; atlas.height = sh;
      var a = atlas.getContext('2d');
      a.font = '400 ' + (cw / 0.6 * dpr) + 'px ' + monoFont(); a.textAlign = 'center'; a.textBaseline = 'middle';
      for (var l = 1; l < 10; l++) {
        var pos = l / 9 * 4, lo = Math.min(3, Math.floor(pos)), c = mix(stops[lo], stops[lo + 1], pos - lo);
        a.fillStyle = col(c); a.fillText(RAMP.charAt(l), l * sw + sw / 2, sh / 2 + dpr * 0.5);
      }
    }
    function size() {
      var r = cv.getBoundingClientRect(); if (!r.width || !r.height) return;
      dpr = Math.min(2, window.devicePixelRatio || 1);
      if (narrow.matches) { cw = 10; ch = 16; } else { cw = 12; ch = 18; }
      W = r.width; H = r.height; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cols = Math.ceil(W / cw); rows = Math.ceil(H / ch); heat = new Float32Array(cols * rows);
      palette(); buildAtlas(); draw(performance.now());
    }

    /* ondas lentas + fuente circular que deriva: una mancha tarda 20-30 s en cruzar */
    var KA = [0.0085 * 0.944, 0.0085 * 0.330], KB = [-0.0062 * 0.371, 0.0062 * 0.928], KC = [0.011 * 0.8, -0.011 * 0.6];
    function draw(now) {
      if (!W || !atlas) return;
      var t = reduce ? 18 : now / 1000;
      var dt = lastT ? Math.min(0.25, (now - lastT) / 1000) : 0.05; lastT = now;
      var dec = Math.exp(-dt / 0.55), i, j, q, n = cols * rows;
      for (i = 0; i < n; i++) heat[i] *= dec;
      rings = rings.filter(function (r) { return now - r.t < LIFE; });
      var bx = W * (0.5 + 0.36 * Math.sin(t * 0.07)), by = H * (0.5 + 0.34 * Math.sin(t * 0.053 + 1.3)), inv = 1 / (2 * 380 * 380);
      ctx.clearRect(0, 0, W, H);
      for (j = 0; j < rows; j++) {
        var py = (j + 0.5) * ch;
        for (i = 0; i < cols; i++) {
          var px = (i + 0.5) * cw;
          var v = (Math.sin(px * KA[0] + py * KA[1] + t * 0.5) + Math.sin(px * KB[0] + py * KB[1] - t * 0.38) + Math.sin(px * KC[0] + py * KC[1] + t * 0.33)) / 3;
          var ddx = px - bx, ddy = py - by;
          var h = 0.5 + 0.55 * v + 0.3 * Math.exp(-(ddx * ddx + ddy * ddy) * inv);
          h = h < 0 ? 0 : Math.pow(h > 1 ? 1 : h, 2.4) * 0.72;
          h += heat[j * cols + i];
          for (q = 0; q < rings.length; q++) {
            var r = rings[q], age = (now - r.t) / LIFE, rad = (now - r.t) * SPEED, rx = px - r.x, ry = py - r.y;
            var u = (Math.sqrt(rx * rx + ry * ry) - rad) / 46;
            h += Math.exp(-u * u) * (1 - age) * r.amp;
          }
          var lv = (clamp(h, 0, 1) * k * 10) | 0; if (lv > 9) lv = 9;
          if (lv > 0) ctx.drawImage(atlas, lv * sw, 0, sw, sh, i * cw, j * ch, cw, ch);
        }
      }
    }

    function local(e) { var r = cv.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top, w: r.width, h: r.height }; }
    function deposit(x, y, amp) {
      var ci = Math.floor(x / cw), cj = Math.floor(y / ch), R = 6;
      for (var j = cj - R; j <= cj + R; j++) for (var i = ci - R; i <= ci + R; i++) {
        if (i < 0 || j < 0 || i >= cols || j >= rows) continue;
        var dx = (i + 0.5) * cw - x, dy = (j + 0.5) * ch - y, g = Math.exp(-(dx * dx + dy * dy) / (2 * 54 * 54));
        var idx = j * cols + i; heat[idx] = Math.min(1, heat[idx] + g * amp);
      }
    }
    var it = register({ fps: 20, next: 0, active: false, on: false, draw: draw });
    function pulse(x, y, amp) {
      if (reduce) return;
      rings.push({ x: x, y: y, t: performance.now(), amp: amp || 1 }); if (rings.length > 9) rings.shift();
      it.active = true; wake();
    }
    var target = opts.events || window, lastMove = 0;
    /* sobre texto el ratón no calienta el campo: el fondo sigue, pero no compite con la lectura */
    var overText = function (el) {
      for (var n = 0; el && el.nodeType === 1 && n < 5; el = el.parentNode, n++) {
        if (/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) return true;
        for (var c = el.firstChild; c; c = c.nextSibling) if (c.nodeType === 3 && /\S/.test(c.nodeValue)) return true;
      }
      return false;
    };
    var onMove = function (e) {
      if (reduce || !canHover || !it.on || overText(e.target)) return;
      var n = performance.now(); if (n - lastMove < 30) return; lastMove = n;
      var p = local(e); if (p.x < 0 || p.y < 0 || p.x > p.w || p.y > p.h) return; deposit(p.x, p.y, 0.5);
    };
    var onDown = function (e) {
      if (reduce || overText(e.target)) return;
      if (!opts.onButtons && e.target && e.target.closest && e.target.closest('a,button,input,select,textarea,summary,label,[role=button],dialog,.nav')) return;
      var p = local(e); if (p.x < 0 || p.y < 0 || p.x > p.w || p.y > p.h) return; pulse(p.x, p.y, 1);
    };
    target.addEventListener('pointermove', onMove); target.addEventListener('pointerdown', onDown);
    var stopSize = watchSize(cv, size), stopView = watchView(cv, it);
    size();
    var api = {
      setIntensity: function (v) { k = clamp(v, 0, 1); if (reduce) draw(performance.now()); },
      pulse: pulse,
      refresh: function () { palette(); buildAtlas(); draw(performance.now()); },
      destroy: function () { unregister(it); stopSize(); stopView(); target.removeEventListener('pointermove', onMove); target.removeEventListener('pointerdown', onDown); var x = instances.indexOf(api); if (x > -1) instances.splice(x, 1); }
    };
    instances.push(api); return api;
  }

  /* ======================================================================
     ESCENAS DE HERRAMIENTAS
     Se describen en una rejilla de 48 x 18 (coordenadas «gruesas»), pero se dibujan en una rejilla
     fina K veces más densa en cada dirección (K = 3 o 5 según el tamaño): las líneas, campos y ondas
     salen con mucho más detalle. Los textos y los marcadores se dibujan aparte, a tamaño legible.
     ====================================================================== */
  var COLS = 48, ROWS = 18, SOFT = 0, INK = 1, ACC = 2;

  function Grid() { this.resize(1); }
  Grid.prototype.resize = function (k) {
    this.k = k; this.s = 1 / k; this.o = (k - 1) / 2; this.w = COLS * k; this.h = ROWS * k;
    this.c = new Array(this.w * this.h); this.l = new Uint8Array(this.w * this.h); this.lab = [];
  };
  Grid.prototype.clear = function () { for (var i = 0; i < this.c.length; i++) this.c[i] = ''; this.lab.length = 0; };
  /* un carácter en la rejilla fina; x, y en coordenadas gruesas (admite decimales) */
  Grid.prototype.put = function (x, y, c, lv) {
    if (!c || c === ' ') return;
    x = Math.round(x * this.k + this.o); y = Math.round(y * this.k + this.o);
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return;
    var i = y * this.w + x; this.c[i] = c; this.l[i] = lv;
  };
  /* recorre todas las celdas finas con sus coordenadas gruesas */
  Grid.prototype.each = function (fn) {
    var k = this.k, o = this.o, i, j;
    for (j = 0; j < this.h; j++) for (i = 0; i < this.w; i++) fn((i - o) / k, (j - o) / k);
  };
  /* rellena por completo las celdas gruesas [x, x+w) x [y, y+h) */
  Grid.prototype.fill = function (x, y, w, h, c, lv) {
    var k = this.k, i, j;
    for (j = Math.round(y * k); j < Math.round((y + h) * k); j++) for (i = Math.round(x * k); i < Math.round((x + w) * k); i++) {
      if (i < 0 || j < 0 || i >= this.w || j >= this.h) continue;
      var n = j * this.w + i; this.c[n] = c; this.l[n] = lv;
    }
  };
  /* texto y marcadores: a tamaño de celda gruesa, para que se lean */
  Grid.prototype.str = function (x, y, s, lv) { for (var i = 0; i < s.length; i++) if (s.charAt(i) !== ' ') this.lab.push(x + i, y, s.charAt(i), lv); };
  Grid.prototype.mark = function (x, y, c, lv) { this.lab.push(x, y, c, lv); };
  Grid.prototype.slope = function (dx, dy) {
    var ay = Math.abs(dy * CELL_ASPECT), ax = Math.abs(dx);
    if (ay < ax * 0.4) return '-'; if (ax < ay * 0.4) return '|'; return (dx * dy > 0) ? '\\' : '/';
  };
  Grid.prototype.line = function (x0, y0, x1, y1, lv, ch) {
    var c = ch || this.slope(x1 - x0, y1 - y0);
    var n = Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) * this.k) || 1;
    for (var s = 0; s <= n; s++) this.put(x0 + (x1 - x0) * s / n, y0 + (y1 - y0) * s / n, c, lv);
  };
  Grid.prototype.box = function (x, y, w, h, lv) {
    var r = x + w - 1, b = y + h - 1;
    this.line(x, y, r, y, lv, '-'); this.line(x, b, r, b, lv, '-');
    this.line(x, y, x, b, lv, '|'); this.line(r, y, r, b, lv, '|');
    this.put(x, y, '+', lv); this.put(r, y, '+', lv); this.put(x, b, '+', lv); this.put(r, b, '+', lv);
  };
  function dist(dx, dy) { return Math.sqrt(dx * dx + dy * dy * CELL_ASPECT * CELL_ASPECT); }
  function fmt(n) { var s = String(Math.round(n)), o = ''; for (var i = 0; i < s.length; i++) { if (i && (s.length - i) % 3 === 0) o += '.'; o += s.charAt(i); } return o; }
  function easeOut(x) { x = clamp(x, 0, 1); return 1 - Math.pow(1 - x, 3); }

  /* cubo alámbrico en proyección ortográfica, girando sobre el eje vertical */
  function cube(g, cx, cy, R, ang, elev, accent) {
    var V = [], i, ca = Math.cos(ang), sa = Math.sin(ang), ce = Math.cos(elev), se = Math.sin(elev);
    for (i = 0; i < 8; i++) {
      var x = (i & 1) ? 1 : -1, y = (i & 2) ? 1 : -1, z = (i & 4) ? 1 : -1;
      var xr = x * ca + z * sa, zr = -x * sa + z * ca, yr = y * ce - zr * se, zz = y * se + zr * ce;
      V.push({ x: cx + R * xr, y: cy - R * yr / CELL_ASPECT, z: zz });
    }
    var E = [];
    for (i = 0; i < 8; i++) for (var b = 1; b < 8; b <<= 1) if (!(i & b)) E.push([i, i | b]);
    /* aristas traseras primero, delanteras encima */
    E.sort(function (p, q) { return (V[p[0]].z + V[p[1]].z) - (V[q[0]].z + V[q[1]].z); });
    var front = -1, best = -9;
    for (i = 0; i < E.length; i++) { var a = V[E[i][0]], c = V[E[i][1]]; if (Math.abs(a.x - c.x) < 0.6 && (a.z + c.z) > best) { best = a.z + c.z; front = i; } }
    for (i = 0; i < E.length; i++) {
      var A = V[E[i][0]], B = V[E[i][1]], zm = (A.z + B.z) / 2, back = zm < 0;
      g.line(A.x, A.y, B.x, B.y, (i === front && accent) ? ACC : (back ? SOFT : INK), back ? '.' : null);
    }
    for (i = 0; i < 8; i++) g.mark(V[i].x, V[i].y, '+', V[i].z < 0 ? SOFT : INK);
  }

  var SCENES = {
    'forja': function (g, t) {
      var tpl = ['{{tipo}} en', '[a|b|c] con', 'luz {{hora}}', 'patio [a|b]', '{{n}} piezas'], i, j;
      g.box(2, 2, 16, 14, INK);
      for (i = 0; i < tpl.length; i++) g.str(4, 4 + i * 2, tpl[i], i === 2 ? INK : SOFT);
      g.str(20, 8, '--->', ACC);
      var tt = t % 15;
      for (j = 0; j < 3; j++) for (i = 0; i < 4; i++) {
        var n = j * 4 + i, x0 = 24 + i * 6, y0 = 2 + j * 5, ph = tt - 0.4 - n * 0.9, st = ph < 0 || tt > 14 ? 0 : Math.min(4, Math.floor(ph * 1.4) + 1);
        g.box(x0, y0, 5, 4, st ? INK : SOFT);
        if (st) g.fill(x0 + 1, y0 + 1, 3, 2, '.:+#'.charAt(st - 1), st < 4 ? ACC : INK);
      }
    },
    'ondas-de-lora': function (g, t) {
      var E = [[12, 9], [35, 9]];
      g.each(function (x, y) {
        var v = 0, k;
        for (k = 0; k < 2; k++) { var r = dist(x - E[k][0], y - E[k][1]); v += Math.sin(r * 0.62 - t * 3) / (1 + r / 16); }
        var n = 0.5 + v * 0.32;
        if (n > 0.6) g.put(x, y, '.:-=+*#'.charAt(Math.min(6, Math.floor((n - 0.6) / 0.4 * 7))), n > 0.8 ? INK : SOFT);
      });
      var p = (t * 0.45) % 1, hx = 12 + 23 * p, xi;
      for (xi = 14; xi <= 33; xi += g.s) g.put(xi, 9 - 6 * Math.sin(Math.PI * (xi - 12) / 23), '.', SOFT);
      g.mark(hx, 9 - 6 * Math.sin(Math.PI * (hx - 12) / 23), '*', ACC);
      g.mark(12, 9, '@', INK); g.mark(35, 9, '@', INK);
    },
    'modelo-cerezales': function (g, t) {
      var bld = [[17, 5, 6, 6], [31, 9, 7, 6]], s, x, b;
      for (s = 0; s < 15; s++) {
        var y0 = 2 + s, sp = 2.2 + (s % 3) * 0.8;
        for (x = 0; x < COLS; x += g.s) {
          var y = y0, inside = false;
          for (b = 0; b < bld.length; b++) {
            var B = bld[b], cx = B[0] + B[2] / 2, cy = B[1] + B[3] / 2, dy0 = y0 - cy, side = dy0 < 0 ? -1 : 1, sig = B[2] * 0.8 + 2;
            y += side * Math.max(0, B[3] / 2 + 2 - Math.abs(dy0)) * Math.exp(-(x - cx) * (x - cx) / (2 * sig * sig));
            if (x >= B[0] - 0.5 && x < B[0] + B[2] - 0.5 && y >= B[1] - 0.5 && y < B[1] + B[3] - 0.5) inside = true;
          }
          if (inside) continue;
          var ph = (((x - t * sp) % 6) + 6) % 6, c = ph < 3 ? '~' : ph < 4.5 ? '-' : ph < 5.5 ? '=' : ' ';
          g.put(x, y, c, s === 6 ? ACC : (s % 2 ? SOFT : INK));
        }
      }
      for (b = 0; b < bld.length; b++) {
        var Bd = bld[b], r = Bd[0] + Bd[2] - 1, bt = Bd[1] + Bd[3] - 1;
        g.line(Bd[0], Bd[1], Bd[0], bt, INK, '['); g.line(r, Bd[1], r, bt, INK, ']');
        g.line(Bd[0], Bd[1], r, Bd[1], INK, '='); g.line(Bd[0], bt, r, bt, INK, '=');
      }
    },
    'modelo-curueno-porma': function (g, t) {
      var x, dy, V = [[8, 12], [20, 3], [31, 15], [42, 6]], i;
      for (x = 0; x < COLS; x += g.s) {
        var yc = 3 + x * 0.26;
        for (dy = -2; dy <= 2; dy += g.s) {
          var yy = yc + dy, off = Math.abs(dy); if (off > 1.8) continue;
          var ph = (((x + 2 * yy - t * 4) % 5) + 5) % 5;
          g.put(x, yy, ph < 0.6 ? '-' : '~', off > 1.1 ? SOFT : INK);
        }
      }
      for (i = 0; i < V.length; i++) g.mark(V[i][0], V[i][1], ['o', 'O', 'o', '.'][Math.floor((t * 1.4 + i) % 4)], INK);
      var bc = 3 + 26 * 0.26, r0 = bc - 3;
      g.line(26, r0, 26, r0 + 6, ACC, '|'); g.mark(26, r0, '+', ACC); g.mark(26, r0 + 6, '+', ACC);
    },
    'estanque-de-piedras': function (g, t) {
      var S = [[10, 12, 1], [24, 6, 0.8], [37, 12, 0.6]], tt = t % 9, i;
      g.each(function (x, y) {
        var best = 0, win = -1;
        for (var q = 0; q < 3; q++) {
          var loc = ((tt - q * 3) % 9 + 9) % 9, age = (loc - 0.5) / 5.5; if (age < 0 || age > 1) continue;
          var u = (dist(x - S[q][0], y - S[q][1]) - age * 30) / 2.2, v = Math.exp(-u * u) * (1 - age) * S[q][2];
          if (v > best) { best = v; win = q; }
        }
        if (best > 0.1) g.put(x, y, best > 0.75 ? '#' : best > 0.55 ? '*' : best > 0.35 ? '+' : best > 0.2 ? '=' : '-', best < 0.2 ? SOFT : (win === 0 ? ACC : INK));
      });
      for (i = 0; i < 3; i++) {
        var l2 = ((tt - i * 3) % 9 + 9) % 9;
        if (l2 < 0.5) g.mark(S[i][0], S[i][1] - (0.5 - l2) * 22, 'o', INK);
        else if (l2 < 1.6) g.mark(S[i][0], S[i][1], '@', i === 0 ? ACC : INK);
        else g.mark(S[i][0], S[i][1], 'o', i === 0 ? ACC : INK);
      }
    },
    'campo-de-niveles': function (g, t) {
      var a1 = 1 + 0.15 * Math.sin(t * 0.5), a2 = 0.8 + 0.12 * Math.sin(t * 0.37 + 1), N = 7;
      g.each(function (x, y) {
        var d1 = dist(x - 17, y - 10), d2 = dist(x - 34, y - 6);
        var F = a1 * Math.exp(-d1 * d1 / (2 * 100)) + a2 * Math.exp(-d2 * d2 / (2 * 40));
        var q = F * N, b = Math.floor(q), fr = q - b;
        if (b >= 1 && fr < 0.12) g.put(x, y, '.:-=+*#'.charAt(Math.min(6, b - 1)), b === 4 ? ACC : (b > 4 ? INK : SOFT));
      });
    },
    'agente-facturas': function (g, t) {
      var i, tt = t % 13, REF = ['F-214', 'F-215', 'F-219', 'F-223', 'F-230'], AMT = ['1.240,50', '865,00', '3.912,75', '204,30', '12.480,00'], LEN = [8, 10, 6, 9, 7, 10];
      g.box(3, 1, 14, 16, INK); g.line(5, 3, 11, 3, INK, '=');
      for (i = 0; i < 6; i++) g.line(5, 5 + i * 2, 4 + LEN[i], 5 + i * 2, SOFT, '-');
      var hp = (tt * 6) % 6; g.str(20, 8, '---->', ACC); g.mark(20 + hp * 0.8, 8, '*', ACC);
      g.box(28, 2, 19, 14, INK); g.str(30, 3, 'Ref', SOFT); g.str(38, 3, 'Importe', SOFT);
      g.line(29, 4, 45, 4, SOFT, '-');
      for (i = 0; i < 5; i++) {
        var st = 1.5 + i * 1.7, n = Math.floor((tt - st) * 16); if (n <= 0 || tt > 12) continue;
        var s1 = REF[i].substr(0, Math.min(5, n)), s2 = AMT[i].substr(0, Math.max(0, n - 5)), act = n < 5 + AMT[i].length;
        g.str(30, 6 + i * 2, s1, INK); g.str(45 - AMT[i].length, 6 + i * 2, s2, act ? ACC : INK);
      }
    },
    'visor-ifc': function (g, t) { cube(g, 24, 9, 9, t * 0.7, 0.42, true); },
    'ifc-bc3': function (g, t) {
      var tt = t % 8, T = [12480, 8350, 3912, 1204, 640], i, sum = 0;
      cube(g, 10, 9, 5.2, t * 0.5, 0.42, true);
      g.str(19, 9, '---->', ACC);
      g.box(28, 1, 19, 16, INK);
      for (i = 0; i < 5; i++) {
        var v = tt > 7.4 ? 0 : T[i] * easeOut((tt - 0.3 - i * 0.35) / 1.8); sum += v;
        g.str(30, 4 + i * 2, '0' + (i + 1) + '.0' + (i + 1), SOFT); g.str(36, 4 + i * 2, '--', SOFT);
        if (v > 0) { var s = fmt(v); g.str(45 - s.length, 4 + i * 2, s, INK); }
      }
      g.line(29, 14, 45, 14, SOFT, '-');
      if (sum > 0) { var ts = fmt(sum); g.str(45 - ts.length, 15, ts, ACC); }
    },
    'arquiviz': function (g, t) {
      var ph = (t / 10) % 1, al = Math.PI * (1 - ph), sx = 24 + 22 * Math.cos(al), sy = 14 - 11 * Math.sin(al), bx = 14, i;
      cube(g, bx, 10.5, 5, t * 0.25 + 0.6, 0.5, false);
      for (i = 0; i < COLS; i += 2 * g.s) g.put(i, 15, '.', SOFT);
      for (i = 0; i <= 24; i += g.s * 2) g.put(24 + 22 * Math.cos(Math.PI * i / 24), 14 - 11 * Math.sin(Math.PI * i / 24), '.', SOFT);
      var side = bx - sx < 0 ? -1 : 1, L = 3 + 14 * Math.pow(1 - Math.sin(al), 1.2), x0 = bx + side * 4;
      for (i = 0; i <= L; i += g.s) { var xx = x0 + side * i; g.put(xx, 15, '/', INK); g.put(xx, 16, '/', SOFT); }
      g.mark(sx, sy, 'O', ACC);
      for (i = 0; i < 8; i++) { var a = i * Math.PI / 4 + t * 0.6; g.put(sx + Math.cos(a) * 1.6, sy + Math.sin(a) * 1.6 / CELL_ASPECT, '.', ACC); }
    },
    /* JOM Code: ventana con proyectos a la izquierda y un chat que se escribe solo */
    'jom-code': function (g, t) {
      var tt = t % 12, i, PRO = [6, 8, 5, 7], active = Math.floor(t / 12) % 4;
      g.box(2, 1, 44, 16, INK); g.str(4, 2, 'JOM', INK); g.str(8, 2, 'Code', SOFT);
      g.line(3, 3, 44, 3, SOFT, '-'); g.line(14, 4, 14, 15, SOFT, '|');
      for (i = 0; i < 4; i++) g.line(4, 5 + i * 2, 3 + PRO[i], 5 + i * 2, i === active ? ACC : SOFT, i === active ? '=' : '-');
      var Q = '> hola', A = ['Leo la carpeta.', 'Cambio dos archivos.', 'Listo.'];
      var nq = Math.floor(clamp((tt - 0.4) * 10, 0, Q.length));
      if (nq) g.str(43 - Q.length, 5, Q.substr(0, nq), INK);
      if (tt > 1.6) g.str(17, 7, 'Read  ./', ACC);
      for (i = 0; i < A.length; i++) {
        var st = 2.4 + i * 2.6, n = Math.floor((tt - st) * 14); if (n <= 0 || tt > 11.4) continue;
        g.str(17, 9 + i * 2, A[i].substr(0, n), i === A.length - 1 ? INK : SOFT);
        if (n < A[i].length && Math.floor(t * 3) % 2) g.mark(17 + n, 9 + i * 2, '#', ACC);
      }
    },
    /* Mapa 3D: un relieve que se levanta, gira despacio y recibe un volumen */
    'mapa-3d': function (g, t) {
      var tt = t % 12, up = easeOut(tt / 2.4) * (1 - easeOut((tt - 11) / 1)), a = 0.6 + t * 0.12, ca = Math.cos(a), sa = Math.sin(a), n = 15, i, j, P = [];
      var alt = function (x, y) { return 3.4 * Math.exp(-((x - 0.45) * (x - 0.45) + (y + 0.35) * (y + 0.35)) / 0.16) + 2.2 * Math.exp(-((x + 0.5) * (x + 0.5) + (y - 0.4) * (y - 0.4)) / 0.1) + 0.5 * Math.sin(x * 5) * Math.cos(y * 4); };
      var pr = function (x, y, z) { var u = x * ca - y * sa, v = x * sa + y * ca; return [24 + u * 17, 11 + v * 4.2 - z * 1.5]; };
      for (j = 0; j < n; j++) for (i = 0; i < n; i++) { var x = i / (n - 1) * 2 - 1, y = j / (n - 1) * 2 - 1; P.push(pr(x, y, alt(x, y) * up)); }
      for (j = 0; j < n; j++) for (i = 0; i < n; i++) {
        var p = P[j * n + i];
        if (i < n - 1) g.line(p[0], p[1], P[j * n + i + 1][0], P[j * n + i + 1][1], j % 7 === 0 ? INK : SOFT);
        if (j < n - 1) g.line(p[0], p[1], P[(j + 1) * n + i][0], P[(j + 1) * n + i][1], i % 7 === 0 ? INK : SOFT);
      }
      if (tt > 3 && tt < 11) {
        var dz = 7 * (1 - easeOut((tt - 3) / 1.1)), c = [[-0.16, -0.12], [0.16, -0.12], [0.16, 0.12], [-0.16, 0.12]], z0 = alt(0, 0) + dz, b, h;
        for (i = 0; i < 4; i++) {
          b = pr(c[i][0], c[i][1], z0); h = pr(c[i][0], c[i][1], z0 + 1.9); var q = c[(i + 1) % 4], b2 = pr(q[0], q[1], z0), h2 = pr(q[0], q[1], z0 + 1.9);
          g.line(b[0], b[1], b2[0], b2[1], ACC, '#'); g.line(h[0], h[1], h2[0], h2[1], ACC, '#'); g.line(b[0], b[1], h[0], h[1], ACC, '#');
        }
      }
    }
  };

  function art(cv) {
    var name = cv.getAttribute('data-art'), scene = SCENES[name]; if (!scene || cv._jomArt) return null;
    cv._jomArt = true;
    var ctx = cv.getContext('2d'), W = 0, H = 0, dpr = 1, cw = 0, ch = 0, fw = 0, fh = 0, g = new Grid(), colors = [], font = '', fontFine = '';
    var hx = -99, hy = -99, born = 0, started = false, STATIC_T = 3.2;
    function palette() {
      colors = [rgb(css(cv, '--color-soft', '#777')), rgb(css(cv, '--color-ink', '#000')), rgb(css(cv, '--color-accent-line', '#06f'))].map(col);
      font = '400 ' + Math.min(cw / 0.6, ch * 0.9) + 'px ' + monoFont();
      fontFine = '400 ' + Math.min(fw / 0.6, fh * 0.9) + 'px ' + monoFont();
    }
    function size() {
      var r = cv.getBoundingClientRect(); if (!r.width || !r.height) return;
      dpr = Math.min(2, window.devicePixelRatio || 1); W = r.width; H = r.height; cw = W / COLS; ch = H / ROWS;
      /* densidad de la rejilla fina: impar para que cada celda caiga exacta */
      var k = W >= 560 ? 5 : W >= 220 ? 3 : 1;
      if (k !== g.k) g.resize(k);
      fw = W / g.w; fh = H / g.h;
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      palette(); draw(performance.now());
    }
    function draw(now) {
      if (!W) return;
      var tt = reduce ? STATIC_T : (started ? (now - born) / 1000 : 0), x, y, i, age = reduce ? 9999 : now - born, k = g.k, o = g.o;
      g.clear(); scene(g, tt);
      ctx.clearRect(0, 0, W, H); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      var by = [[], [], []];
      for (y = 0; y < g.h; y++) for (x = 0; x < g.w; x++) {
        i = y * g.w + x; var c = g.c[i]; if (!c) continue;
        var lv = g.l[i], gx = (x - o) / k, gy = (y - o) / k;
        if (started && age < 700 && age < gx * 11 + hash(i) * 160) { c = RAMP.charAt(1 + Math.floor(hash(i + now * 0.01) * 8)); lv = SOFT; }
        else if (canHover && !reduce && dist(gx - hx, gy - hy) < 5.5) lv = ACC;
        by[lv].push(x, y, c);
      }
      ctx.font = fontFine;
      for (var l = 0; l < 3; l++) {
        if (!by[l].length) continue; ctx.fillStyle = colors[l];
        for (i = 0; i < by[l].length; i += 3) ctx.fillText(by[l][i + 2], (by[l][i] + 0.5) * fw, (by[l][i + 1] + 0.5) * fh + fh * 0.04);
      }
      /* textos y marcadores a tamaño legible */
      if (g.lab.length && !(started && age < 700)) {
        ctx.font = font;
        for (i = 0; i < g.lab.length; i += 4) {
          var lx = g.lab[i], ly = g.lab[i + 1], ll = g.lab[i + 3];
          if (canHover && !reduce && dist(lx - hx, ly - hy) < 5.5) ll = ACC;
          ctx.fillStyle = colors[ll]; ctx.fillText(g.lab[i + 2], (lx + 0.5) * cw, (ly + 0.5) * ch + ch * 0.04);
        }
      }
    }
    var it = register({ fps: 12, next: 0, active: false, on: false, draw: draw, onEnter: function () { if (!started) { started = true; born = performance.now(); } } });
    cv.addEventListener('pointermove', function (e) { if (!canHover || reduce) return; var r = cv.getBoundingClientRect(); hx = (e.clientX - r.left) / r.width * COLS - 0.5; hy = (e.clientY - r.top) / r.height * ROWS - 0.5; });
    cv.addEventListener('pointerleave', function () { hx = hy = -99; });
    var stopSize = watchSize(cv, size), stopView = watchView(cv, it);
    size();
    var api = {
      refresh: function () { palette(); draw(performance.now()); },
      destroy: function () { unregister(it); stopSize(); stopView(); var x = instances.indexOf(api); if (x > -1) instances.splice(x, 1); }
    };
    instances.push(api); return api;
  }


  /* ---------- fondo de la página ---------- */
  function page() {
    if (api.page || d.querySelector('canvas.field') || d.body.hasAttribute('data-no-field')) return;
    var cv = d.createElement('canvas'); cv.className = 'field'; cv.setAttribute('aria-hidden', 'true'); d.body.insertBefore(cv, d.body.firstChild);
    var f = field(cv, {}); api.page = f;
    if (d.querySelector('main.one')) { f.setIntensity(parseFloat(css(root, '--field-steady', '.85')) || 0.85); return; }
    var head = d.querySelector('.hero, .page-head'), reading = parseFloat(css(root, '--field-reading', '.3')) || 0.3, ticking = false;
    function upd() {
      ticking = false; if (!head) return f.setIntensity(1);
      var end = head.getBoundingClientRect().bottom + window.scrollY, y = window.scrollY;
      var tn = clamp((y - end * 0.3) / (end * 0.7 || 1), 0, 1); f.setIntensity(1 - tn * (1 - reading));
    }
    window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(upd); } }, { passive: true });
    window.addEventListener('resize', upd); upd();
  }

  function refreshAll() { for (var i = 0; i < instances.length; i++) instances[i].refresh(); }
  function initAll() { var a = d.querySelectorAll('canvas.ascii-art[data-art]'); for (var i = 0; i < a.length; i++) art(a[i]); }

  var api = window.JOMAscii = { field: field, art: art, refreshAll: refreshAll, initAll: initAll, page: null };
  d.addEventListener('modechange', refreshAll);
  function boot() { page(); initAll(); }
  if (d.readyState === 'loading') d.addEventListener('DOMContentLoaded', boot); else boot();
})();
