/* Portfolio de Jesús Ortiz Muñoz: idioma, aparición al desplazar, filtro de proyectos y visor de láminas. */
(function () {
  'use strict';
  var root = document.documentElement, lang = 'es';
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  var UI = { es: { close: 'Cerrar', prev: 'Anterior', next: 'Siguiente', copy: 'Copiar', copied: 'Copiado' }, en: { close: 'Close', prev: 'Previous', next: 'Next', copy: 'Copy', copied: 'Copied' } };

  function applyLang(l) {
    lang = l; root.lang = l; store('jom-lang', l);
    document.querySelectorAll('[data-es]').forEach(function (el) { el.textContent = el.getAttribute('data-' + l); });
    document.querySelectorAll('[data-alt-es]').forEach(function (el) { el.setAttribute('alt', el.getAttribute('data-alt-' + l)); });
    document.querySelectorAll('[data-aria-es]').forEach(function (el) { el.setAttribute('aria-label', el.getAttribute('data-aria-' + l)); });
    var t = document.querySelector('title[data-en]'); if (t) document.title = t.getAttribute('data-' + l);
    var md = document.querySelector('meta[name="description"][data-en]'); if (md) md.setAttribute('content', md.getAttribute('data-' + l));
    var lb = document.getElementById('lbClose'); if (lb) { lb.textContent = UI[l].close; document.getElementById('lbPrev').setAttribute('aria-label', UI[l].prev); document.getElementById('lbNext').setAttribute('aria-label', UI[l].next); }
    var lg = document.getElementById('lang'); if (lg) lg.textContent = l === 'es' ? 'EN' : 'ES';
    document.dispatchEvent(new CustomEvent('langchange'));
  }
  if (store('jom-lang') === 'en') applyLang('en'); else { var lg0 = document.getElementById('lang'); if (lg0) lg0.textContent = 'EN'; }
  var lgb = document.getElementById('lang');
  if (lgb) lgb.addEventListener('click', function () { applyLang(lang === 'es' ? 'en' : 'es'); });

  /* modo claro (blanco, gris y azul) / oscuro (negro y rojo térmico).
     Por defecto sigue al modo del dispositivo o del navegador, también si cambia con la página abierta.
     El botón solo guarda la elección cuando es distinta de la del dispositivo; si coincide, vuelve a seguirlo. */
  var tb = document.getElementById('theme'), mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null;
  var sys = function () { return mq && mq.matches ? 'light' : 'dark'; };
  function themeUI() {
    var dark = root.getAttribute('data-mode') !== 'arquitectura';
    if (tb) tb.setAttribute('aria-pressed', dark ? 'true' : 'false');
    var m = document.querySelector('meta[name="theme-color"]');
    if (m) m.setAttribute('content', getComputedStyle(root).getPropertyValue('--color-paper').trim());
  }
  function applyTheme(t, save) {
    root.setAttribute('data-mode', t === 'light' ? 'arquitectura' : 'software');
    if (save) { if (t === sys()) { try { localStorage.removeItem('jom-theme'); } catch (e) {} } else store('jom-theme', t); }
    themeUI();
    document.dispatchEvent(new CustomEvent('modechange'));
  }
  themeUI();
  if (tb) tb.addEventListener('click', function () { applyTheme(root.getAttribute('data-mode') === 'arquitectura' ? 'dark' : 'light', true); });
  var onSys = function () { var s = store('jom-theme'); if (s !== 'light' && s !== 'dark') applyTheme(sys()); };
  if (mq) { if (mq.addEventListener) mq.addEventListener('change', onSys); else if (mq.addListener) mq.addListener(onSys); }

  /* aparición al desplazar */
  var items = Array.prototype.slice.call(document.querySelectorAll('.reveal'));
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }); }, { rootMargin: '0px 0px -8% 0px' });
    items.forEach(function (el) { io.observe(el); });
  } else items.forEach(function (el) { el.classList.add('in'); });

  /* filtro de proyectos */
  var cases = Array.prototype.slice.call(document.querySelectorAll('.case'));
  document.querySelectorAll('.tab').forEach(function (b) {
    b.addEventListener('click', function () {
      var f = b.getAttribute('data-f');
      document.querySelectorAll('.tab').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      cases.forEach(function (c) { c.hidden = !(f === 'all' || c.getAttribute('data-kind') === f); });
    });
  });
  if (location.hash && cases.length) {
    var target = document.getElementById(location.hash.slice(1));
    if (target) { target.hidden = false; }
  }

  /* visor */
  var dlg = document.getElementById('lightbox');
  if (dlg) {
    var cur = { c: null, i: 0 };
    var frames = function (c) { return c.querySelectorAll('.frame'); };
    var show = function (c, i) {
      var fr = frames(c); cur.c = c; cur.i = (i + fr.length) % fr.length;
      var img = fr[cur.i].querySelector('img');
      var big = document.getElementById('lbImg'); big.src = img.currentSrc || img.src; big.alt = img.alt;
      document.getElementById('lbTitle').textContent = (c.querySelector('h2') || c.querySelector('h1')).textContent;
      document.getElementById('lbAlt').textContent = img.alt + ' (' + (cur.i + 1) + '/' + fr.length + ')';
      thumbs(c, fr);
      if (!dlg.open) { if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', ''); }
    };
    /* tira de miniaturas del visor */
    var strip = document.getElementById('lbThumbs'), stripFor = null;
    var thumbs = function (c, fr) {
      if (!strip) return;
      if (stripFor !== c) {
        stripFor = c; strip.textContent = '';
        Array.prototype.forEach.call(fr, function (f, i) {
          var src = f.querySelector('img'), b = document.createElement('button'), im = document.createElement('img');
          b.type = 'button'; b.setAttribute('aria-label', src.alt + ' (' + (i + 1) + '/' + fr.length + ')');
          im.src = src.currentSrc || src.src; im.alt = ''; im.loading = 'lazy'; im.decoding = 'async';
          b.appendChild(im); b.addEventListener('click', function () { show(c, i); }); strip.appendChild(b);
        });
        strip.hidden = fr.length < 2;
      }
      Array.prototype.forEach.call(strip.children, function (b, i) {
        b.setAttribute('aria-current', i === cur.i ? 'true' : 'false');
        if (i === cur.i && b.scrollIntoView) b.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      });
    };
    document.querySelectorAll('.pj-thumb').forEach(function (t) {
      t.addEventListener('click', function () { var c = t.closest('.case'), fr = c && frames(c); if (fr && fr[+t.getAttribute('data-i')]) show(c, +t.getAttribute('data-i')); });
    });
    cases.forEach(function (c) { frames(c).forEach(function (f, i) { f.addEventListener('click', function () { show(c, i); }); }); });
    document.getElementById('lbClose').addEventListener('click', function () { dlg.close(); });
    document.getElementById('lbPrev').addEventListener('click', function () { show(cur.c, cur.i - 1); });
    document.getElementById('lbNext').addEventListener('click', function () { show(cur.c, cur.i + 1); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });
    document.addEventListener('keydown', function (e) {
      if (!dlg.open) return;
      if (e.key === 'ArrowLeft') show(cur.c, cur.i - 1);
      if (e.key === 'ArrowRight') show(cur.c, cur.i + 1);
    });
  }

  /* listado de proyectos: filtros por categoría, mosaico o lista y pestañas Proyectos / Imágenes */
  var pj = document.querySelector('main.pj');
  if (pj) {
    var chips = Array.prototype.slice.call(pj.querySelectorAll('.pj-chip'));
    var clear = pj.querySelector('.pj-clear'), count = document.getElementById('pjCount');
    var grid = pj.querySelector('.pj-grid'), cards = Array.prototype.slice.call(pj.querySelectorAll('.pj-card'));
    var sets = Array.prototype.slice.call(pj.querySelectorAll('.pj-set'));
    var filter = function () {
      var sel = chips.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; }).map(function (b) { return b.getAttribute('data-cat'); });
      var on = function (el) { return !sel.length || sel.indexOf(el.getAttribute('data-cat')) > -1; };
      var n = 0, lead = false;
      cards.forEach(function (c) { var v = on(c); c.hidden = !v; c.classList.toggle('is-lead', v && !lead); if (v) { lead = true; n++; } });
      sets.forEach(function (c) { c.hidden = !on(c); });
      if (count) count.textContent = n;
      if (clear) clear.hidden = !sel.length;
    };
    chips.forEach(function (b) { b.addEventListener('click', function () { b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') === 'true' ? 'false' : 'true'); filter(); }); });
    if (clear) clear.addEventListener('click', function () { chips.forEach(function (b) { b.setAttribute('aria-pressed', 'false'); }); filter(); });
    var q = /[?&]cat=([a-z]+)/.exec(location.search);
    if (q) chips.forEach(function (b) { if (b.getAttribute('data-cat') === q[1]) b.setAttribute('aria-pressed', 'true'); });
    filter();

    var views = Array.prototype.slice.call(pj.querySelectorAll('.pj-view button'));
    var setView = function (v) {
      if (v !== 'list') v = 'grid';
      grid.setAttribute('data-view', v); store('jom-pj-view', v);
      views.forEach(function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-view') === v ? 'true' : 'false'); });
    };
    views.forEach(function (b) { b.addEventListener('click', function () { setView(b.getAttribute('data-view')); }); });
    setView(store('jom-pj-view'));

    var tabs = Array.prototype.slice.call(pj.querySelectorAll('.pj-tab'));
    var pick = function (t, focus) {
      tabs.forEach(function (x) {
        var sel = x === t; x.setAttribute('aria-selected', sel ? 'true' : 'false'); x.tabIndex = sel ? 0 : -1;
        document.getElementById(x.getAttribute('aria-controls')).hidden = !sel;
      });
      pj.classList.toggle('is-images', t.id === 'tabImg');
      if (focus) t.focus();
    };
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { pick(t); });
      t.addEventListener('keydown', function (e) {
        var j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : null;
        if (j === null) return; e.preventDefault(); pick(tabs[(j + tabs.length) % tabs.length], true);
      });
    });
  }

  /* compartir la ficha: menú del sistema o, si no hay, copiar el enlace */
  document.querySelectorAll('[data-share]').forEach(function (b) {
    var lab = b.querySelector('span');
    b.addEventListener('click', function () {
      var url = location.href.split('#')[0];
      var done = function () { lab.textContent = lang === 'es' ? 'Enlace copiado' : 'Link copied'; setTimeout(function () { lab.textContent = lab.getAttribute('data-' + lang); }, 1600); };
      if (navigator.share) navigator.share({ title: document.title, url: url }).catch(function () {});
      else if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, function () {});
    });
  });

  /* copiar correo */
  var cp = document.getElementById('copyMail');
  if (cp) cp.addEventListener('click', function () {
    var txt = cp.getAttribute('data-mail');
    function ok() { cp.textContent = UI[lang].copied; setTimeout(function () { cp.textContent = UI[lang].copy; }, 1600); }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(ok, function () { window.prompt && 0; });
    else { var r = document.createRange(); r.selectNodeContents(document.getElementById('mailText')); var s = window.getSelection(); s.removeAllRanges(); s.addRange(r); }
  });
  document.addEventListener('langchange', function () { if (cp) cp.textContent = UI[lang].copy; });
})();
