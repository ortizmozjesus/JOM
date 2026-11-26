/* JOM Code · demo para la web.
   Sustituye al servidor local: responde a /api/* en el propio navegador con datos de ejemplo,
   para que la interfaz real (app.js) funcione sin Claude Code. Nada sale de esta página. */
(function () {
  'use strict'
  var uid = function () { return 'xxxxxxxx-xxxx-4xxx-8xxx-xxxxxxxxxxxx'.replace(/x/g, function () { return (Math.random() * 16 | 0).toString(16) }) }
  var projects = [
    { id: uid(), name: 'Casa-Taller Escultor', path: 'C:\\Proyectos\\casa-taller', kind: 'arquitectura', note: 'Memoria y mediciones', exists: true },
    { id: uid(), name: 'Escuela de Danza', path: 'C:\\Proyectos\\escuela-danza', kind: 'arquitectura', note: 'Láminas de entrega', exists: true },
    { id: uid(), name: 'Visor IFC', path: 'C:\\Software\\visor-ifc', kind: 'software', note: '', exists: true },
    { id: uid(), name: 'Forja', path: 'C:\\Software\\forja', kind: 'software', note: 'Generador de variantes', exists: true }
  ]
  var sessions = {}, histories = {}
  projects.forEach(function (p) {
    var id = uid()
    sessions[p.id] = [{ id: id, title: 'Revisar la carpeta de ' + p.name, updated: Date.now() - 3600e3 }]
    histories[id] = [
      { role: 'user', text: '¿Qué hay en esta carpeta?' },
      { role: 'tool', name: 'Glob', detail: '**/*' },
      { role: 'assistant', text: 'Hay **' + (p.kind === 'software' ? 'código y una carpeta de pruebas' : 'planos, una memoria y un presupuesto') + '**. ¿Por dónde empiezo?' }
    ]
  })

  // Respuestas de ejemplo según lo que se escriba.
  function reply(text, p) {
    var t = text.toLowerCase()
    if (/hola|buenas/.test(t)) return { tools: [], text: 'Hola. Estoy en **' + p.name + '**. Pídeme que lea, ordene o cambie algo de la carpeta.' }
    if (/plano|lámina|lamina|dwg|pdf/.test(t)) return { tools: [['Glob', '**/*.pdf'], ['Read', 'laminas/indice.txt']], text: 'He encontrado 6 láminas. Faltan la **sección longitudinal** y el **detalle de cubierta**.\n\n- L01 Situación\n- L02 Plantas\n- L03 Alzados' }
    if (/presupuesto|medici|bc3|precio/.test(t)) return { tools: [['Read', 'presupuesto/mediciones.xlsx'], ['Bash', 'python resumen.py']], text: 'El presupuesto suma **128.430 €**. La partida más alta es **estructura**, con un 31 %.' }
    if (/código|codigo|bug|error|test/.test(t)) return { tools: [['Grep', 'TODO'], ['Read', 'src/main.js'], ['Bash', 'npm test']], text: 'Los tests pasan. Hay 3 `TODO` en `src/main.js`; el más urgente es la carga de archivos grandes.' }
    return { tools: [['Glob', '**/*'], ['Read', 'README.md']], text: 'He leído la carpeta. Esto es una demo con respuestas de ejemplo: en tu ordenador, JOM Code usa tu Claude Code de verdad.' }
  }

  function json(data, status) { return Promise.resolve(new Response(JSON.stringify(data), { status: status || 200, headers: { 'content-type': 'application/json' } })) }

  function chat(body) {
    var p = projects.find(function (x) { return x.id === body.projectId })
    var sid = body.sessionId || uid(), r = reply(body.text, p), enc = new TextEncoder(), timers = []
    if (!body.sessionId) { sessions[p.id].unshift({ id: sid, title: body.text.slice(0, 60), updated: Date.now() }); histories[sid] = [] }
    histories[sid].push({ role: 'user', text: body.text })
    var stream = new ReadableStream({
      start: function (ctl) {
        var at = 0
        function ev(name, data, wait) { at += wait || 0; timers.push(setTimeout(function () { ctl.enqueue(enc.encode('event: ' + name + '\ndata: ' + JSON.stringify(data) + '\n\n')) }, at)) }
        ev('run', { runId: uid() })
        ev('cc', { type: 'system', subtype: 'init', session_id: sid }, 50)
        r.tools.forEach(function (tl, i) {
          var id = 'tool' + i
          ev('cc', { type: 'stream_event', event: { type: 'content_block_start', content_block: { type: 'tool_use', id: id, name: tl[0] } } }, 380)
          ev('cc', { type: 'assistant', message: { content: [{ type: 'tool_use', id: id, name: tl[0], input: { description: tl[1] } }] } }, 260)
          histories[sid].push({ role: 'tool', name: tl[0], detail: tl[1] })
        })
        ev('cc', { type: 'stream_event', event: { type: 'content_block_start', content_block: { type: 'text' } } }, 300)
        r.text.split(/(\s+)/).forEach(function (w) { ev('cc', { type: 'stream_event', event: { type: 'content_block_delta', delta: { type: 'text_delta', text: w } } }, 28) })
        ev('cc', { type: 'assistant', message: { content: [] } }, 30)
        ev('cc', { type: 'result', duration_ms: at + 1000 }, 30)
        histories[sid].push({ role: 'assistant', text: r.text })
        timers.push(setTimeout(function () { ctl.close() }, at + 60))
      },
      cancel: function () { timers.forEach(clearTimeout) }
    })
    return Promise.resolve(new Response(stream, { status: 200, headers: { 'content-type': 'text/event-stream' } }))
  }

  var real = window.fetch.bind(window)
  window.fetch = function (url, opts) {
    var path = String(url), m, method = (opts && opts.method) || 'GET'
    if (path.indexOf('/api/') !== 0) return real(url, opts)
    var body = opts && opts.body ? JSON.parse(opts.body) : {}
    if (path === '/api/status') return json({ claude: 'demo', loggedIn: true })
    if (path === '/api/projects' && method === 'GET') return json(projects)
    if (path === '/api/projects' && method === 'POST') {
      if (!String(body.name || '').trim()) return json({ error: 'Ponle un nombre.' }, 400)
      if (!String(body.path || '').trim()) return json({ error: 'Pon la ruta de una carpeta.' }, 400)
      var np = { id: uid(), name: body.name.trim(), path: body.path.trim(), kind: body.kind === 'software' ? 'software' : 'arquitectura', note: body.note || '', exists: true }
      projects.push(np); sessions[np.id] = []
      return json(np)
    }
    if ((m = /^\/api\/projects\/([^/]+)$/.exec(path)) && method === 'DELETE') { projects = projects.filter(function (x) { return x.id !== m[1] }); return json({ ok: true }) }
    if ((m = /^\/api\/projects\/([^/]+)\/sessions$/.exec(path))) return json(sessions[m[1]] || [])
    if ((m = /^\/api\/projects\/([^/]+)\/sessions\/([^/]+)$/.exec(path))) return json(histories[m[2]] || [])
    if (path === '/api/chat') return chat(body)
    if (/^\/api\/runs\//.test(path)) return json({ ok: true })
    return json({ error: 'ruta' }, 404)
  }
})()
