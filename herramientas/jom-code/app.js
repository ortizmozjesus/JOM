/* JOM Code · interfaz. Sin dependencias. */
(function () {
  'use strict'
  var d = document, root = d.documentElement, main = d.getElementById('main')
  var state = { projects: [], status: null, run: null }
  var MODES = [['manual', 'Preguntar'], ['plan', 'Planificar'], ['acceptEdits', 'Editar archivos']]
  var MODELS = [['', 'Por defecto'], ['opus', 'Opus'], ['sonnet', 'Sonnet'], ['haiku', 'Haiku'], ['fable', 'Fable']]

  // ---------- utilidades ----------
  function el(tag, attrs, kids) {
    var n = d.createElement(tag)
    for (var k in attrs || {}) {
      if (k === 'text') n.textContent = attrs[k]
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), attrs[k])
      else if (attrs[k] !== false && attrs[k] != null) n.setAttribute(k, attrs[k] === true ? '' : attrs[k])
    }
    ;(kids || []).forEach(function (c) { if (c != null) n.append(c) })
    return n
  }
  function api(path, opts) {
    return fetch(path, opts).then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || r.status); return j }) })
  }
  function pref(k, v) { try { if (v === undefined) return localStorage.getItem(k) || ''; localStorage.setItem(k, v) } catch (e) { return '' } }
  function field(i) { if (window.JOMAscii && JOMAscii.page) JOMAscii.page.setIntensity(i) }

  // Markdown mínimo y seguro: se escapa todo y luego se da forma.
  function esc(s) { return s.replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] }) }
  function inline(s) {
    return s
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>')
      .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
  }
  function md(src) {
    var out = [], lines = esc(src).split('\n'), i = 0, list = null, para = []
    function flushP() { if (para.length) { out.push('<p>' + inline(para.join('<br>')) + '</p>'); para = [] } }
    function flushL() { if (list) { out.push('</' + list + '>'); list = null } }
    while (i < lines.length) {
      var l = lines[i]
      if (/^```/.test(l)) {
        flushP(); flushL(); var code = []; i++
        while (i < lines.length && !/^```/.test(lines[i])) code.push(lines[i++])
        out.push('<pre><code>' + code.join('\n') + '</code></pre>'); i++; continue
      }
      var h = /^(#{1,4})\s+(.*)/.exec(l)
      var ul = /^\s*[-*]\s+(.*)/.exec(l), ol = /^\s*\d+[.)]\s+(.*)/.exec(l)
      if (h) { flushP(); flushL(); out.push('<h3>' + inline(h[2]) + '</h3>') }
      else if (ul || ol) {
        flushP(); var t = ul ? 'ul' : 'ol'
        if (list !== t) { flushL(); out.push('<' + t + '>'); list = t }
        out.push('<li>' + inline((ul || ol)[1]) + '</li>')
      }
      else if (/^\s*\|/.test(l)) { flushP(); flushL(); out.push('<pre><code>' + l + '</code></pre>') }
      else if (!l.trim()) { flushP(); flushL() }
      else { flushL(); para.push(l) }
      i++
    }
    flushP(); flushL()
    return out.join('').replace(/<\/code><\/pre><pre><code>/g, '\n')
  }

  // ---------- modo Arquitectura / Software ----------
  function setMode(m) {
    root.setAttribute('data-mode', m)
    pref('jom-theme', m === 'arquitectura' ? 'light' : 'dark')
    d.getElementById('theme').setAttribute('aria-label', m === 'arquitectura' ? 'Cambiar a modo Software' : 'Cambiar a modo Arquitectura')
    d.dispatchEvent(new Event('modechange'))
  }
  d.getElementById('theme').addEventListener('click', function () {
    setMode(root.getAttribute('data-mode') === 'arquitectura' ? 'software' : 'arquitectura')
  })
  setMode(root.getAttribute('data-mode'))

  // ---------- aviso de estado ----------
  function showStatus() {
    var n = d.getElementById('notice'), s = state.status
    if (!s) return
    n.replaceChildren()
    if (!s.claude) { n.append('No encuentro Claude Code en este ordenador.'); n.hidden = false; return }
    if (!s.loggedIn) {
      n.append('Falta iniciar sesión una vez. Abre una terminal y ejecuta: ', el('code', { text: '"' + s.claude + '" auth login' }), ' y recarga esta página.')
      n.hidden = false; return
    }
    n.hidden = true
  }

  // ---------- rutas ----------
  function route() {
    var h = location.hash.replace(/^#\/?/, '').split('/')
    d.querySelectorAll('[data-nav]').forEach(function (a) { a.removeAttribute('aria-current') })
    if (h[0] === 'p' && h[1]) return viewProject(h[1], h[2] || null)
    if (h[0] === 'proyectos' || h[0] === 'herramientas') {
      var a = d.querySelector('[data-nav="' + h[0] + '"]'); if (a) a.setAttribute('aria-current', 'page')
    }
    viewHome(h[0])
  }
  window.addEventListener('hashchange', route)

  // ---------- inicio ----------
  function panel(id, title, kind, items) {
    var list = el('ul', { class: 'cards' })
    items.forEach(function (p) {
      list.append(el('li', {}, [el('a', { class: 'card', href: '#/p/' + p.id }, [
        el('h3', { text: p.name }),
        el('div', {}, [
          p.note ? el('p', { class: 'note', text: p.note }) : null,
          p.exists ? el('p', { class: 'path', text: p.path }) : el('p', { class: 'missing', text: 'La carpeta ya no está.' })
        ])
      ])]))
    })
    return el('section', { class: 'panel', id: id, 'aria-labelledby': 'h-' + id }, [el('div', { class: 'container' }, [
      el('div', { class: 'panel-head' }, [
        el('h2', { id: 'h-' + id, text: title }),
        el('button', { class: 'btn', type: 'button', text: 'Añadir', onclick: function () { openAdd(kind) } })
      ]),
      items.length ? list : el('p', { class: 'empty', text: 'Aún no hay ninguno.' })
    ])])
  }
  function viewHome(focus) {
    d.body.classList.remove('is-work')
    field(0.85)
    var arq = state.projects.filter(function (p) { return p.kind !== 'software' })
    var sw = state.projects.filter(function (p) { return p.kind === 'software' })
    var wrap = el('div', { class: 'enter' }, [
      panel('proyectos', 'Proyectos', 'arquitectura', arq),
      panel('herramientas', 'Herramientas', 'software', sw)
    ])
    main.replaceChildren(wrap)
    if (focus) { var t = d.getElementById(focus); if (t) t.scrollIntoView({ block: 'start' }) }
  }

  // ---------- nuevo proyecto ----------
  var dlg = d.getElementById('add'), form = d.getElementById('add-form'), ferr = d.getElementById('add-error')
  function openAdd(kind) {
    form.reset(); ferr.textContent = ''
    form.querySelector('[value="' + kind + '"]').checked = true
    dlg.showModal(); form.elements.name.focus()
  }
  form.addEventListener('submit', function (e) {
    if (e.submitter && e.submitter.value === 'cancel') return
    e.preventDefault()
    var f = form.elements
    api('/api/projects', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name: f.name.value, path: f.path.value, kind: f.kind.value, note: f.note.value }) })
      .then(function (p) { dlg.close(); return load().then(function () { location.hash = '#/p/' + p.id }) })
      .catch(function (er) { ferr.textContent = er.message })
  })

  // ---------- proyecto ----------
  function viewProject(id, sessionId) {
    var p = state.projects.find(function (x) { return x.id === id })
    if (!p) { location.hash = '#/'; return }
    field(0.3)
    d.body.classList.add('is-work')
    var a = d.querySelector('[data-nav="' + (p.kind === 'software' ? 'herramientas' : 'proyectos') + '"]'); if (a) a.setAttribute('aria-current', 'page')

    var ses = el('ul', { class: 'ses', 'aria-label': 'Conversaciones' })
    var side = el('aside', { class: 'side' }, [
      el('h2', { text: p.name }),
      el('p', { class: 'path', text: p.path }),
      el('a', { class: 'btn btn--primary', href: '#/p/' + p.id, text: 'Nueva conversación' }),
      ses,
      el('button', { class: 'btn btn--quiet remove', type: 'button', text: 'Quitar de la lista', onclick: function () {
        if (!confirm('Quitar "' + p.name + '" de la lista. La carpeta no se borra.')) return
        api('/api/projects/' + p.id, { method: 'DELETE', headers: { 'content-type': 'application/json' } }).then(load).then(function () { location.hash = '#/' })
      } })
    ])
    api('/api/projects/' + p.id + '/sessions').then(function (list) {
      list.forEach(function (s) {
        ses.append(el('li', {}, [el('a', { href: '#/p/' + p.id + '/' + s.id, 'aria-current': s.id === sessionId ? 'true' : false, title: s.title, text: s.title })]))
      })
    }).catch(function () {})

    var inner = el('div', { class: 'log-inner' })
    var log = el('div', { class: 'log', 'aria-live': 'polite' }, [inner])
    var ta = el('textarea', { 'aria-label': 'Mensaje', placeholder: 'Escribe a Claude…', rows: '3' })
    var mode = el('select', { 'aria-label': 'Permisos' }, MODES.map(function (m) { return el('option', { value: m[0], text: m[1] }) }))
    var model = el('select', { 'aria-label': 'Modelo' }, MODELS.map(function (m) { return el('option', { value: m[0], text: m[1] }) }))
    mode.value = pref('jom-perm') || 'manual'; model.value = pref('jom-model')
    mode.addEventListener('change', function () { pref('jom-perm', mode.value) })
    model.addEventListener('change', function () { pref('jom-model', model.value) })
    var send = el('button', { class: 'btn btn--primary send', type: 'submit', text: 'Enviar' })
    var form2 = el('form', { class: 'composer' }, [el('div', { class: 'composer-inner' }, [
      ta,
      el('div', { class: 'controls' }, [el('label', {}, ['Permisos', mode]), el('label', {}, ['Modelo', model]), send])
    ])])
    var chat = el('section', { class: 'chat', 'aria-label': 'Conversación' }, [log, form2])
    main.replaceChildren(el('div', { class: 'work enter' }, [side, chat]))

    var cur = { sessionId: sessionId }
    function scroll() { log.scrollTop = log.scrollHeight }
    function add(node) { inner.append(node); scroll(); return node }
    function toolLine(name, detail, denied) {
      return el('div', { class: 'tool' + (denied ? ' denied' : '') }, [el('b', { text: name }), el('span', { text: detail || '' })])
    }

    if (sessionId) {
      api('/api/projects/' + p.id + '/sessions/' + sessionId).then(function (h) {
        h.forEach(function (m) {
          if (m.role === 'user') add(el('div', { class: 'msg user', text: m.text }))
          else if (m.role === 'assistant') { var n = el('div', { class: 'msg assistant' }); n.innerHTML = md(m.text); add(n) }
          else add(toolLine(m.name, m.detail))
        })
      })
    } else {
      add(el('p', { class: 'hello', text: p.name }))
    }

    ta.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form2.requestSubmit() } })
    form2.addEventListener('submit', function (e) {
      e.preventDefault()
      if (state.run) { fetch('/api/runs/' + state.run + '/stop', { method: 'POST' }); return }
      var text = ta.value.trim(); if (!text) return
      var hello = inner.querySelector('.hello'); if (hello) hello.remove()
      add(el('div', { class: 'msg user', text: text })); ta.value = ''
      run(text)
    })

    function run(text) {
      send.textContent = 'Parar'
      var bubble = null, raw = '', tools = {}, partial = false
      var caret = el('span', { class: 'caret', 'aria-hidden': 'true' })
      add(caret)
      function newBubble() { bubble = el('div', { class: 'msg assistant' }); raw = ''; inner.insertBefore(bubble, caret) }
      function addTool(id, name) { var t = toolLine(name, ''); inner.insertBefore(t, caret); tools[id] = t; bubble = null; scroll() }

      fetch('/api/chat', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ projectId: p.id, sessionId: cur.sessionId, text: text, mode: mode.value, model: model.value }) })
        .then(function (r) {
          if (!r.ok) return r.json().then(function (j) { throw new Error(j.error) })
          var rd = r.body.getReader(), dec = new TextDecoder(), buf = ''
          function pump() {
            return rd.read().then(function (x) {
              if (x.done) return
              buf += dec.decode(x.value, { stream: true })
              var k
              while ((k = buf.indexOf('\n\n')) >= 0) {
                var chunk = buf.slice(0, k); buf = buf.slice(k + 2)
                var ev = /^event: (.*)$/m.exec(chunk), dt = /^data: (.*)$/m.exec(chunk)
                if (ev && dt) handle(ev[1], JSON.parse(dt[1]))
              }
              return pump()
            })
          }
          return pump()
        })
        .catch(function (er) { inner.insertBefore(el('p', { class: 'err', text: er.message }), caret) })
        .then(function () { caret.remove(); state.run = null; send.textContent = 'Enviar'; scroll() })

      function handle(ev, o) {
        if (ev === 'run') { state.run = o.runId; return }
        if (ev === 'fail') { inner.insertBefore(el('p', { class: 'err', text: o.message }), caret); return }
        if (ev !== 'cc') return
        if (o.type === 'system' && o.subtype === 'init' && o.session_id) {
          if (cur.sessionId !== o.session_id) { cur.sessionId = o.session_id; history.replaceState(null, '', '#/p/' + p.id + '/' + o.session_id) }
          return
        }
        if (o.type === 'stream_event' && o.event) {
          var e = o.event
          if (e.type === 'content_block_start' && e.content_block && e.content_block.type === 'tool_use') addTool(e.content_block.id, e.content_block.name)
          if (e.type === 'content_block_start' && e.content_block && e.content_block.type === 'text') newBubble()
          if (e.type === 'content_block_delta' && e.delta && e.delta.type === 'text_delta') {
            partial = true; if (!bubble) newBubble()
            raw += e.delta.text; bubble.innerHTML = md(raw); scroll()
          }
          return
        }
        if (o.type === 'assistant' && o.message && Array.isArray(o.message.content)) {
          o.message.content.forEach(function (b) {
            if (b.type === 'tool_use') {
              if (!tools[b.id]) addTool(b.id, b.name)
              var i = b.input || {}
              tools[b.id].lastChild.textContent = String(i.file_path || i.path || i.command || i.pattern || i.url || i.description || '').slice(0, 160)
            } else if (b.type === 'text' && !partial && b.text.trim()) { newBubble(); bubble.innerHTML = md(b.text) }
          })
          partial = false; scroll(); return
        }
        if (o.type === 'user' && o.message && Array.isArray(o.message.content)) {
          o.message.content.forEach(function (b) {
            if (b.type === 'tool_result' && b.is_error && tools[b.tool_use_id]) tools[b.tool_use_id].classList.add('denied')
          })
          return
        }
        if (o.type === 'result') {
          var bits = []
          if (o.permission_denials && o.permission_denials.length) bits.push(o.permission_denials.length + ' acción(es) sin permiso: elige "Editar archivos" si quieres que cambie archivos')
          if (o.is_error && o.result && (!bubble || bubble.textContent.trim() !== String(o.result).trim())) inner.insertBefore(el('p', { class: 'err', text: String(o.result) }), caret)
          if (o.duration_ms >= 1000) bits.push(Math.round(o.duration_ms / 1000) + ' s')
          if (bits.length) inner.insertBefore(el('p', { class: 'meta', text: bits.join(' · ') }), caret)
          // la lista de conversaciones se refresca con la nueva
          if (!ses.querySelector('[aria-current="true"]')) api('/api/projects/' + p.id + '/sessions').then(function (list) {
            ses.replaceChildren(); list.forEach(function (s) { ses.append(el('li', {}, [el('a', { href: '#/p/' + p.id + '/' + s.id, 'aria-current': s.id === cur.sessionId ? 'true' : false, title: s.title, text: s.title })])) })
          })
        }
      }
    }
    ta.focus()
  }

  // ---------- arranque ----------
  function load() { return api('/api/projects').then(function (l) { state.projects = l }) }
  Promise.all([load(), api('/api/status').then(function (s) { state.status = s; showStatus() }).catch(function () {})]).then(route)
})()
