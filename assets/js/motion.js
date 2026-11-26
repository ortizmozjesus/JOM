/* Capa de movimiento del portfolio: GSAP + ScrollTrigger (en local, assets/js/vendor). Todo degrada a contenido visible sin JS o con reduced-motion. */
(function () {
  'use strict';
  var d = document, root = d.documentElement;
  var $ = function (s, c) { return (c || d).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || d).querySelectorAll(s)); };
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var canHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  var hasG = !!(window.gsap && window.ScrollTrigger);
  if (hasG) { gsap.registerPlugin(ScrollTrigger); if (window.Flip) gsap.registerPlugin(Flip); }
  var lang = function () { return root.lang === 'en' ? 'en' : 'es'; };
  var T = { es: { use: 'Usar aquí', stop: 'Soltar', full: 'Pantalla completa', tab: 'Abrir en pestaña', close: 'Cerrar', prev: 'Anterior', next: 'Siguiente', live: 'Vista en vivo', hint: 'Pulsa para usar la herramienta aquí', esc: 'Esc para soltar', guide: 'Cómo funciona' }, en: { use: 'Use here', stop: 'Release', full: 'Full screen', tab: 'Open in tab', close: 'Close', prev: 'Previous', next: 'Next', live: 'Live view', hint: 'Click to use the tool here', esc: 'Esc to release', guide: 'How it works' } };
  var tr = function (k) { return T[lang()][k]; };
  var localize = function (n) { $$('[data-es]', n).forEach(function (e) { e.textContent = e.getAttribute('data-' + lang()); }); };


  /* ---------- progreso de lectura y barra ---------- */
  (function () {
    var nav = $('.nav'); if (!nav) return;
    var bar = d.createElement('div'); bar.className = 'progress'; bar.setAttribute('aria-hidden', 'true'); bar.innerHTML = '<i></i>'; d.body.appendChild(bar);
    var fill = bar.firstChild, last = 0, ticking = false;
    function upd() {
      ticking = false;
      var y = window.scrollY, h = root.scrollHeight - innerHeight;
      fill.style.transform = 'scaleX(' + (h > 0 ? Math.min(1, y / h) : 0) + ')';
      nav.classList.toggle('is-solid', y > 24);
      if (!d.body.classList.contains('is-locked')) nav.classList.toggle('is-hidden', y > last && y > 240);
      last = y;
    }
    addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(upd); } }, { passive: true });
    nav.addEventListener('focusin', function () { nav.classList.remove('is-hidden'); });
    upd();
  })();

  /* ---------- clases de movimiento puestas desde JS (sin JS, todo queda visible) ---------- */
        
  /* el elemento recortado no intersecta por sí mismo: se observa su contenedor */
  var groups = new Map();
  var reveal = function (t) {
    if (t.classList.contains('stagger')) $$(':scope > *', t).forEach(function (c, i) { c.style.setProperty('--i', i); });
    if (t.classList.contains('wipe') && t.parentElement && t.parentElement.classList.contains('gallery')) t.style.transitionDelay = (($$('.wipe', t.parentElement).indexOf(t) % 3) * 90) + 'ms';
    t.classList.add('in');
  };
  var io = 'IntersectionObserver' in window ? new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      (groups.get(e.target) || []).forEach(reveal); groups.delete(e.target); io.unobserve(e.target);
    });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0 }) : null;
  $$('[data-head],.wipe,.stagger').forEach(function (e) {
    if (!io) return e.classList.add('in');
    var host = e.classList.contains('stagger') ? e : (e.parentElement || e);
    if (!groups.has(host)) groups.set(host, []); groups.get(host).push(e); io.observe(host);
  });

  /* ---------- portada: titular por letras y lámina; el fondo térmico lo lleva ascii.js ---------- */
  var hero = $('.hero');
  var spawn = function (x, y, amp) { if (reduce || !window.JOMAscii || !JOMAscii.page) return; JOMAscii.page.pulse(x, y, amp); };
  if (hero) {
    var seen = function (el) { return el && el.offsetParent !== null; };
    var centre = function (el) { var r = el.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };
    var h1 = $('h1', hero), plate = $('.hero-fig .plate', hero);
    var figure = function () { return $$('.hero-fig', hero).filter(seen)[0] || h1; };
    if (h1 && hasG && !reduce) {
      var txt = h1.textContent; if (!h1.hasAttribute('aria-label')) h1.setAttribute('aria-label', txt); h1.textContent = '';
      txt.split(' ').forEach(function (word, wi, arr) {
        var wsp = d.createElement('span'); wsp.className = 'w'; wsp.setAttribute('aria-hidden', 'true');
        word.split('').forEach(function (c) { var s = d.createElement('span'); s.className = 'ch'; s.textContent = c; wsp.appendChild(s); });
        h1.appendChild(wsp); if (wi < arr.length - 1) h1.appendChild(d.createTextNode(' '));
      });
      var burst = function (n) { var c = centre(n === 1 ? h1 : figure()); spawn(c.x, c.y, n === 2 ? 1 : 0.85); };
      var tl = gsap.timeline({ defaults: { ease: 'power3.out' } });
      tl.from('.hero h1 .ch', { yPercent: 115, duration: 0.9, stagger: 0.028 }, 0.1)
        .from($$('.hero .lead, .hero--title .actions'), { y: 18, autoAlpha: 0, duration: 0.7, stagger: 0.1 }, 0.55);
      if (plate) tl.fromTo(plate, { clipPath: 'inset(0 0 100% 0)' }, { clipPath: 'inset(0 0 0% 0)', duration: 1, ease: 'power4.inOut' }, 0.25)
        .from('.hero-fig img', { scale: 1.18, duration: 1.5 }, 0.25)
        .from('.hero-fig figcaption', { autoAlpha: 0, y: 8, duration: 0.6 }, 1.0);
      tl.add(function () { burst(2); }, 0.35).add(function () { burst(1); }, 0.75).add(function () { burst(2); }, 1.15);
      if (plate) gsap.to(plate, { yPercent: -5, ease: 'none', scrollTrigger: { trigger: hero, start: 'top top', end: 'bottom top', scrub: true } });
    } else if (!reduce) {
      setTimeout(function () { var c = centre(figure()); spawn(c.x, c.y, 1); }, 400);
    }
  }

  /* ---------- escenario: la portada no se desplaza; cada sección aparece y desaparece en el mismo cuadro ----------
     Rueda, gesto vertical, teclado, puntos laterales y enlaces #seccion. Si una sección no cabe, primero se recorre por dentro. */
  var one = $('main.one');
  if (one) (function () {
    var panels = $$('.panel', one), cur = 0, quietUntil = 0;
    if (!panels.length) return;
    root.classList.add('stage');
    var ids = panels.map(function (p) { return p.id; });
    var dots = d.createElement('nav'); dots.className = 'stage-dots'; dots.setAttribute('aria-label', 'Secciones');
    panels.forEach(function (p, i) {
      var b = d.createElement('button'); b.type = 'button';
      var h = $('h2', p); b.setAttribute('aria-label', h ? h.textContent.trim() : 'JOM');
      b.addEventListener('click', function () { show(i); }); dots.appendChild(b);
    });
    d.body.appendChild(dots);
    var mark = function () {
      root.classList.toggle('at-intro', cur === 0);
      $$('button', dots).forEach(function (b, i) { b.setAttribute('aria-current', i === cur ? 'true' : 'false'); });
      panels.forEach(function (p, i) { p.classList.toggle('is-on', i === cur); if (i === cur) p.removeAttribute('inert'); else p.setAttribute('inert', ''); });
    };
    var parts = function (p) { var k = $$('.panel-head, .car, .me, .hero--title .container > *', p); return k.length ? k : [p]; };
    var show = function (i, instant) {
      i = Math.max(0, Math.min(panels.length - 1, i));
      if (i === cur && !instant) return;
      var from = panels[cur], to = panels[i], dir = i > cur ? 1 : -1;
      cur = i; to.scrollTop = 0;
      if (history.replaceState) history.replaceState(null, '', i ? '#' + ids[i] : location.pathname + location.search);
      if (instant || !hasG || reduce) { mark(); refresh(); return; }
      quietUntil = performance.now() + 1000;
      gsap.killTweensOf(parts(from).concat(parts(to)));
      gsap.to(parts(from), { autoAlpha: 0, y: -24 * dir, scale: 0.97, duration: 0.38, ease: 'power2.in', stagger: 0.04 });
      gsap.delayedCall(0.34, function () {
        mark(); refresh();
        gsap.fromTo(parts(to), { autoAlpha: 0, y: 28 * dir, scale: 0.97 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.7, ease: 'power3.out', stagger: 0.08, clearProps: 'transform,opacity,visibility' });
        gsap.set(parts(from), { clearProps: 'transform,opacity,visibility' });
        if (window.JOMAscii && JOMAscii.page) JOMAscii.page.pulse(innerWidth / 2, innerHeight / 2, 0.9);
      });
    };
    var refresh = function () { d.dispatchEvent(new CustomEvent('stagechange', { detail: cur })); };
    var step = function (dir) { if (performance.now() < quietUntil) return; show(cur + dir); };
    var canScroll = function (p, dir) { return dir > 0 ? p.scrollTop + p.clientHeight < p.scrollHeight - 2 : p.scrollTop > 2; };
    addEventListener('wheel', function (e) {
      if (e.ctrlKey || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      if (e.target.closest && e.target.closest('.immerse')) return;
      var dir = e.deltaY > 0 ? 1 : -1;
      if (canScroll(panels[cur], dir)) return;
      e.preventDefault(); if (Math.abs(e.deltaY) < 4) return; step(dir);
    }, { passive: false });
    var t0 = null;
    addEventListener('touchstart', function (e) { var t = e.touches[0]; t0 = { x: t.clientX, y: t.clientY, top: !canScroll(panels[cur], -1), end: !canScroll(panels[cur], 1) }; }, { passive: true });
    addEventListener('touchend', function (e) {
      if (!t0) return; var t = e.changedTouches[0], dx = t.clientX - t0.x, dy = t.clientY - t0.y, s0 = t0; t0 = null;
      if (Math.abs(dy) < 50 || Math.abs(dy) < Math.abs(dx) * 1.3) return;
      if (dy < 0 && s0.end) step(1); else if (dy > 0 && s0.top) step(-1);
    }, { passive: true });
    d.addEventListener('keydown', function (e) {
      if (e.defaultPrevented || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || d.body.classList.contains('is-locked')) return;
      var k = e.key, p = panels[cur];
      if ((k === 'ArrowDown' || k === 'PageDown' || (k === ' ' && !e.shiftKey)) && !canScroll(p, 1)) { e.preventDefault(); step(1); }
      else if ((k === 'ArrowUp' || k === 'PageUp' || (k === ' ' && e.shiftKey)) && !canScroll(p, -1)) { e.preventDefault(); step(-1); }
      else if (k === 'Home') { e.preventDefault(); show(0); }
      else if (k === 'End') { e.preventDefault(); show(panels.length - 1); }
    });
    d.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href^="#"]'); if (!a) return;
      var i = ids.indexOf(a.getAttribute('href').slice(1)); if (i < 0) return;
      e.preventDefault(); show(i);
    });
    var start = ids.indexOf(location.hash.slice(1));
    cur = start > 0 ? start : 0; mark();
    addEventListener('hashchange', function () { var i = ids.indexOf(location.hash.slice(1)); if (i > -1) show(i); });
  })();

  /* ---------- carruseles apilados: la ficha elegida delante y en grande, las demás detrás y solapadas ----------
     Con ratón basta pasar por encima para recorrerlas; con el dedo se arrastra; con el teclado, flechas.
     Pulsar una ficha de atrás la trae delante; pulsar la de delante la abre. Todo se mueve con una sola
     posición continua (pos) que persigue a su objetivo (aim), así el cambio es fluido. */
  $$('[data-car]').forEach(function (car) {
    var items = $$('.car-item', car), n = items.length; if (!n) return;
    var pos = 0, aim = 0, active = -1, raf = 0, hoverLock = null, fine = matchMedia('(hover:hover) and (pointer:fine)');
    var W = function () { return items[0].offsetWidth || 1; };
    /* separación que se satura: las cercanas se separan algo, las lejanas se apilan en el borde */
    var SPREAD = 0.6, SCALE_MIN = 0.42;
    var place = function () {
      var w = W();
      items.forEach(function (it, i) {
        var t = i - pos, at = Math.abs(t), sg = t < 0 ? -1 : 1;
        var x = sg * w * SPREAD * Math.tanh(at * 0.8);
        var s = SCALE_MIN + (1 - SCALE_MIN) * Math.exp(-at * 1.15);
        it.style.transform = 'translate3d(' + x.toFixed(1) + 'px,0,0) scale(' + s.toFixed(4) + ')';
        it.style.zIndex = String(100 - Math.round(at * 10));
      });
      var a = Math.max(0, Math.min(n - 1, Math.round(pos)));
      if (a !== active) {
        active = a;
        items.forEach(function (it, i) { it.classList.toggle('is-active', i === a); });
      }
    };
    var tick = function () {
      raf = 0;
      var dlt = aim - pos;
      pos = (reduce || Math.abs(dlt) < 0.001) ? aim : pos + dlt * 0.14;
      place();
      if (pos !== aim) raf = requestAnimationFrame(tick);
    };
    var to = function (v, instant) {
      aim = Math.max(0, Math.min(n - 1, v));
      if (instant) { pos = aim; place(); return; }
      if (!raf) raf = requestAnimationFrame(tick);
    };
    var settle = function () { to(Math.round(aim)); };

    /* ratón: la posición sigue al cursor sobre la zona ocupada por las fichas */
    car.addEventListener('pointermove', function (e) {
      if (e.pointerType !== 'mouse' || !fine.matches) return;
      if (hoverLock && Math.abs(e.clientX - hoverLock) < 24) return;
      hoverLock = null;
      var r = car.getBoundingClientRect(), cx = r.left + r.width / 2, ext = Math.min(r.width / 2, W() * (SPREAD + 0.25));
      var u = (e.clientX - (cx - ext)) / (2 * ext);
      to(Math.max(0, Math.min(1, u)) * (n - 1));
    });
    car.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') { hoverLock = null; settle(); } });

    /* dedo: arrastre horizontal */
    var drag = null;
    car.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse') return;
      drag = { x: e.clientX, y: e.clientY, p: aim, moved: false, lx: e.clientX };
    });
    car.addEventListener('pointermove', function (e) {
      if (!drag || e.pointerType === 'mouse') return;
      var dx = e.clientX - drag.x;
      if (!drag.moved && Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(e.clientY - drag.y)) drag.moved = true;
      if (!drag.moved) return;
      drag.lx = e.clientX;
      to(drag.p - dx / (W() * 0.6));
    });
    var end = function () {
      if (!drag) return; var dd = drag; drag = null;
      if (dd.moved) {
        /* un gesto corto pasa a la siguiente; uno largo puede avanzar varias, como mucho dos */
        var dx = dd.lx - dd.x, steps = Math.round(-dx / (W() * 0.6));
        if (!steps && Math.abs(dx) > 30) steps = dx < 0 ? 1 : -1;
        car.dataset.justDragged = '1'; to(Math.round(dd.p) + Math.max(-2, Math.min(2, steps)));
        setTimeout(function () { delete car.dataset.justDragged; }, 60);
      }
    };
    car.addEventListener('pointerup', end); car.addEventListener('pointercancel', end);

    /* rueda o panel táctil en horizontal */
    car.addEventListener('wheel', function (e) {
      if (Math.abs(e.deltaX) <= Math.abs(e.deltaY)) return;
      e.preventDefault(); to(aim + e.deltaX / 160);
      clearTimeout(car._st); car._st = setTimeout(settle, 140);
    }, { passive: false });

    car.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); to(Math.round(aim) + (e.key === 'ArrowRight' ? 1 : -1)); }
    });
    car.addEventListener('focusin', function (e) { var it = e.target.closest('.car-item'); if (it) to(items.indexOf(it)); });
    car.addEventListener('click', function (e) {
      if (car.dataset.justDragged) { e.preventDefault(); e.stopPropagation(); return; }
      var it = e.target.closest('.car-item'); if (!it) return;
      var i = items.indexOf(it);
      if (i !== active) { e.preventDefault(); hoverLock = e.clientX; to(i); }
    }, true);
    car.addEventListener('dragstart', function (e) { e.preventDefault(); });
    addEventListener('resize', place);
    d.addEventListener('stagechange', place);
    to(0, true);
  });

  /* ---------- cuestionario de encargo: se envía a Formspree (action del formulario) o, sin él, como correo ---------- */
  (function () {
    var f = $('#encargoForm'); if (!f) return;
    var to = 'ortizmozjesus@gmail.com', msg = $('#encargoMsg'), es = function () { return lang() === 'es'; };
    var say = function (t, err) { msg.textContent = t; msg.classList.toggle('is-error', !!err); };
    var label = function (el) {
      var fs = el.closest('fieldset'); if (fs) return $('legend', fs).textContent.replace(' *', '').trim();
      var l = el.id && $('label[for="' + el.id + '"]', f); return l ? l.textContent.replace(' *', '').trim() : el.name;
    };
    /* pares [etiqueta, respuesta] en el idioma de la página; se saltan el consentimiento y el campo trampa */
    var pairs = function () {
      var out = [], seen = {};
      $$('input,select,textarea', f).forEach(function (el) {
        if (el.name === 'acepto' || el.name.charAt(0) === '_' || seen[el.name]) return;
        var v;
        if (el.type === 'checkbox' || el.type === 'radio') {
          seen[el.name] = 1;
          v = $$('[name="' + el.name + '"]:checked', f).map(function (c) { return c.closest('label').textContent.trim(); }).join(', ');
        } else v = el.value.trim();
        if (v) out.push([label(el), v]);
      });
      return out;
    };
    var answers = function () { return pairs().map(function (p) { return p[0] + ':\n' + p[1]; }).join('\n\n'); };
    /* con un formulario de Formspree en action se envía directamente; si no, se abre el correo */
    var endpoint = /^https:\/\/formspree\.io\/f\/[a-z0-9]+$/i.test(f.getAttribute('action') || '') ? f.getAttribute('action') : '';
    var sendBtn = $('button[type="submit"]', f);
    var viaMail = function (subject) {
      location.href = 'mailto:' + to + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(answers());
      say(es() ? 'Se ha abierto tu correo con las respuestas: envíalo y me llega. Si no se abre, copia las respuestas y escríbeme a ' + to + '.'
               : 'Your email app has opened with the answers: send it and I will receive it. If it did not open, copy the answers and write to ' + to + '.');
    };
    var viaForm = function (subject) {
      var data = { _subject: subject, email: $('[name="email"]', f).value.trim(), _gotcha: ($('[name="_gotcha"]', f) || {}).value || '' };
      pairs().forEach(function (p) { data[p[0]] = p[1]; });
      sendBtn.disabled = true; say(es() ? 'Enviando…' : 'Sending…');
      fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(data) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); })
        .then(function () {
          f.reset(); $$('[aria-invalid]', f).forEach(function (el) { el.removeAttribute('aria-invalid'); });
          say(es() ? 'Enviado. Te escribo al correo que has dejado.' : 'Sent. I will reply to the email you left.');
        }, function () {
          /* si Formspree falla, queda el correo como respaldo */
          viaMail(subject);
          say(es() ? 'No se ha podido enviar desde aquí, así que se ha abierto tu correo con las respuestas. Si no se abre, copia las respuestas y escríbeme a ' + to + '.'
                   : 'It could not be sent from here, so your email app has opened with the answers. If it did not open, copy the answers and write to ' + to + '.', true);
        })
        .then(function () { sendBtn.disabled = false; });
    };
    var check = function () {
      var bad = null;
      $$('[required]', f).forEach(function (el) {
        var ok = el.type === 'checkbox' ? el.checked : el.checkValidity() && el.value.trim() !== '';
        if (el.type !== 'checkbox') el.setAttribute('aria-invalid', ok ? 'false' : 'true');
        if (!ok && !bad) bad = el;
      });
      if (!bad && !$$('[name="necesidad"]:checked', f).length) bad = $('[name="necesidad"]', f);
      return bad;
    };
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var bad = check();
      if (bad) { bad.focus(); return say(es() ? 'Falta algún dato obligatorio (*).' : 'A required field (*) is missing.', true); }
      var who = $('[name="nombre"]', f).value.trim();
      var subject = (es() ? 'Encargo de herramienta: ' : 'Tool request: ') + who;
      if (endpoint && window.fetch) viaForm(subject); else viaMail(subject);
    });
    $('#encargoCopy').addEventListener('click', function () {
      var t = answers(); if (!t) return say(es() ? 'Todavía no hay respuestas.' : 'There are no answers yet.', true);
      var done = function () { say(es() ? 'Respuestas copiadas. Pégalas en un correo a ' + to + '.' : 'Answers copied. Paste them into an email to ' + to + '.'); };
      if (navigator.clipboard) navigator.clipboard.writeText(t).then(done, function () { say(t); }); else say(t);
    });
    f.addEventListener('input', function (e) { if (e.target.getAttribute('aria-invalid') === 'true' && e.target.checkValidity()) e.target.setAttribute('aria-invalid', 'false'); });
  })();

  /* ---------- botones con imán ---------- */
  if (hasG && canHover && !reduce) $$('.actions .btn,.statement .btn').forEach(function (b) {
    var qx = gsap.quickTo(b, 'x', { duration: 0.5, ease: 'power3' }), qy = gsap.quickTo(b, 'y', { duration: 0.5, ease: 'power3' });
    b.addEventListener('pointermove', function (e) { var r = b.getBoundingClientRect(); qx((e.clientX - r.left - r.width / 2) * 0.18); qy((e.clientY - r.top - r.height / 2) * 0.28); });
    b.addEventListener('pointerleave', function () { qx(0); qy(0); });
  });

  /* ---------- proyectos: aparición al filtrar ---------- */
  $$('.tab').forEach(function (b) {
    b.addEventListener('click', function () {
      if (!hasG || reduce) return;
      setTimeout(function () {
        var vis = $$('.case').filter(function (c) { return !c.hidden; });
        gsap.fromTo(vis, { autoAlpha: 0, y: 28 }, { autoAlpha: 1, y: 0, duration: 0.7, ease: 'power3.out', stagger: 0.08, clearProps: 'transform,opacity,visibility' });
        $$('.wipe', d).forEach(function (e) { if (!e.closest('[hidden]')) e.classList.add('in'); });
        ScrollTrigger.refresh();
      }, 0);
    });
  });

  /* ---------- herramientas: la herramienta real se abre a pantalla completa; embedFix quita su barra superior ---------- */
  function embedFix(frame) {
    try {
      var doc = frame.contentDocument; if (!doc || !doc.head) return;
      var st = doc.createElement('style'); st.textContent = '.jom-bar,.top{display:none!important}:root{--bar:0px!important}html body{padding-top:0!important}'; doc.head.appendChild(st);
    } catch (e) { /* origen distinto: se deja la barra */ }
  }

  /* ---------- galería de herramientas: escenas ASCII; al pulsar se abre la herramienta ---------- */
  var gal = $('#toolGrid');
  if (gal) {
    var items = $$('.tool-tile[data-src]', gal), im = null, imIdx = 0, opener = null;
    items.forEach(function (it, i) { $('.tile-btn', it).addEventListener('click', function () { openIm(i, it); }); });
    var rectOf = function (el) { var r = el.getBoundingClientRect(); return 'inset(' + r.top + 'px ' + (innerWidth - r.right) + 'px ' + (innerHeight - r.bottom) + 'px ' + r.left + 'px)'; };
    var build = function () {
      im = d.createElement('div'); im.className = 'immerse'; im.setAttribute('role', 'dialog'); im.setAttribute('aria-modal', 'true');
      im.innerHTML = '<div class="immerse-bar"><span class="t"></span><div class="g"><button type="button" data-a="guide" aria-pressed="false"></button><button type="button" data-a="prev"></button><button type="button" data-a="next"></button><button type="button" data-a="close"></button></div></div><div class="immerse-body"><aside class="immerse-guide"></aside><iframe title=""></iframe></div>';
      d.body.appendChild(im);
      im.addEventListener('click', function (e) { var a = e.target.closest('[data-a]'); if (!a) return; var k = a.getAttribute('data-a'); if (k === 'close') closeIm(); if (k === 'prev') showIm(imIdx - 1); if (k === 'next') showIm(imIdx + 1); if (k === 'guide') { var on = !im.classList.contains('is-guide'); im.classList.toggle('is-guide', on); a.setAttribute('aria-pressed', on); } });
      d.addEventListener('keydown', function (e) { if (!im.classList.contains('is-open')) return; if (e.key === 'Escape') closeIm(); if (e.key === 'ArrowLeft' && e.altKey) showIm(imIdx - 1); if (e.key === 'ArrowRight' && e.altKey) showIm(imIdx + 1); });
    };
    var labels = function () { $('[data-a=guide]', im).textContent = tr('guide'); $('[data-a=prev]', im).textContent = tr('prev'); $('[data-a=next]', im).textContent = tr('next'); $('[data-a=close]', im).textContent = tr('close'); };
    var showIm = function (i) {
      imIdx = (i + items.length) % items.length; var it = items[imIdx], f = $('iframe', im), body = $('.immerse-body', im);
      $('.t', im).textContent = it.getAttribute('data-title'); im.setAttribute('aria-label', it.getAttribute('data-title')); f.title = it.getAttribute('data-title');
      f.classList.remove('is-ready'); body.classList.add('is-loading');
      f.onload = function () { embedFix(f); try { f.contentDocument.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeIm(); }); } catch (e) {} f.classList.add('is-ready'); body.classList.remove('is-loading'); };
      var gi = $('.immerse-guide', im); gi.innerHTML = '<h2 style="font-size:var(--text-2xl)">' + it.getAttribute('data-title') + '</h2>' + $('.t-guide', it).innerHTML; localize(gi);
      f.src = it.getAttribute('data-src'); labels();
      if (history.replaceState) history.replaceState(null, '', '#' + it.id);
    };
    var openIm = function (i, from) {
      if (!im) build(); opener = d.activeElement; showIm(i);
      var gOn = innerWidth > 960; im.classList.toggle('is-guide', gOn); $('[data-a=guide]', im).setAttribute('aria-pressed', gOn);
      d.body.classList.add('is-locked'); $$('main,.nav,.foot').forEach(function (n) { n.setAttribute('inert', ''); });
      var from0 = rectOf(from || items[imIdx]); im.classList.add('is-open');
      if (hasG && !reduce) gsap.fromTo(im, { clipPath: from0 }, { clipPath: 'inset(0px 0px 0px 0px)', duration: 0.8, ease: 'power4.out', clearProps: 'clipPath' });
      setTimeout(function () { $('[data-a=close]', im).focus(); }, 60);
    };
    var closeIm = function () {
      var tile = items[imIdx];
      var fin = function () { im.classList.remove('is-open'); $('iframe', im).removeAttribute('src'); d.body.classList.remove('is-locked'); $$('main,.nav,.foot').forEach(function (n) { n.removeAttribute('inert'); }); if (history.replaceState) history.replaceState(null, '', location.pathname); if (opener && opener.focus) opener.focus(); };
      if (hasG && !reduce) gsap.to(im, { clipPath: rectOf(tile), duration: 0.5, ease: 'power3.inOut', onComplete: function () { fin(); gsap.set(im, { clearProps: 'clipPath' }); } }); else fin();
    };
    d.addEventListener('langchange', function () { if (im && im.classList.contains('is-open')) showIm(imIdx); });
    var hit = items.map(function (x) { return '#' + x.id; }).indexOf(location.hash);
    if (hit > -1) setTimeout(function () { openIm(hit, items[hit]); }, 500);
  }

  /* ---------- visor de láminas: transición al cambiar de imagen ---------- */
  var lbImg = $('#lbImg');
  if (lbImg && 'MutationObserver' in window) new MutationObserver(function () { lbImg.classList.add('is-swapping'); requestAnimationFrame(function () { requestAnimationFrame(function () { lbImg.classList.remove('is-swapping'); }); }); }).observe(lbImg, { attributes: true, attributeFilter: ['src'] });


  /* ---------- menú móvil ---------- */
  (function () {
    var nav = $('.nav'), links = nav && $('.nav-links', nav), lg = nav && $('.lang', nav); if (!nav || !links || !lg) return;
    var btn = d.createElement('button'); btn.type = 'button'; btn.className = 'menu-btn'; btn.setAttribute('aria-expanded', 'false');
    var lab = function (open) { btn.textContent = open ? (lang() === 'es' ? 'Cerrar' : 'Close') : (lang() === 'es' ? 'Menú' : 'Menu'); };
    var panel = $('nav', nav); panel.id = panel.id || 'navlinks'; btn.setAttribute('aria-controls', panel.id); lab(false);
    lg.parentNode.insertBefore(btn, lg);
    /* en móvil no cabe en la barra: el botón de modo pasa al panel del menú */
    var th = $('#theme', nav);
    if (th && window.matchMedia) {
      var mm = matchMedia('(max-width:40rem)');
      var place = function () { if (mm.matches) panel.appendChild(th); else lg.parentNode.insertBefore(th, btn); };
      place(); if (mm.addEventListener) mm.addEventListener('change', place);
    }
    var set = function (open) { nav.classList.toggle('is-menu', open); btn.setAttribute('aria-expanded', open); d.body.classList.toggle('is-locked', open); lab(open); if (open) nav.classList.remove('is-hidden'); };
    btn.addEventListener('click', function () { set(!nav.classList.contains('is-menu')); });
    links.addEventListener('click', function (e) { if (e.target.closest('a')) set(false); });
    d.addEventListener('keydown', function (e) { if (e.key === 'Escape' && nav.classList.contains('is-menu')) { set(false); btn.focus(); } });
    addEventListener('resize', function () { if (innerWidth > 640 && nav.classList.contains('is-menu')) set(false); });
    d.addEventListener('langchange', function () { lab(nav.classList.contains('is-menu')); });
  })();

  /* ---------- visor de láminas: zoom y arrastre ---------- */
  (function () {
    var img = $('#lbImg'), dlg = $('#lightbox'); if (!img || !dlg) return;
    var z = 1, x = 0, y = 0, drag = null, moved = false;
    var apply = function () { img.style.transform = z === 1 ? '' : 'translate(' + x + 'px,' + y + 'px) scale(' + z + ')'; img.classList.toggle('is-zoom', z > 1); };
    var reset = function () { z = 1; x = y = 0; apply(); };
    img.addEventListener('click', function () { if (moved) { moved = false; return; } if (z === 1) { z = 2.4; } else reset(); apply(); });
    img.addEventListener('pointerdown', function (e) { if (z === 1) return; drag = { px: e.clientX, py: e.clientY, x: x, y: y }; moved = false; img.setPointerCapture(e.pointerId); img.classList.add('is-drag'); });
    img.addEventListener('pointermove', function (e) { if (!drag) return; var dx = e.clientX - drag.px, dy = e.clientY - drag.py; if (Math.abs(dx) + Math.abs(dy) > 4) moved = true; x = drag.x + dx; y = drag.y + dy; apply(); });
    var end = function () { drag = null; img.classList.remove('is-drag'); };
    img.addEventListener('pointerup', end); img.addEventListener('pointercancel', end);
    img.addEventListener('wheel', function (e) { if (z === 1) return; e.preventDefault(); z = Math.max(1, Math.min(5, z * (e.deltaY < 0 ? 1.12 : 0.89))); if (z === 1) { x = y = 0; } apply(); }, { passive: false });
    new MutationObserver(reset).observe(img, { attributes: true, attributeFilter: ['src'] });
    dlg.addEventListener('close', reset);
  })();

  if (hasG) addEventListener('load', function () { ScrollTrigger.refresh(); });
})();
