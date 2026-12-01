/* Mapa 3D · visor de ejemplos. Cada ejemplo es una importación real del plugin, exportada desde Blender. */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const $ = (s) => document.querySelector(s);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
let en = false;
try { en = localStorage.getItem('jom-lang') === 'en'; } catch (e) { /* sin almacenamiento */ }
const T = en
  ? { carga: 'Loading', error: 'This example could not be loaded.', sin: 'Your browser cannot show 3D. Use the render.', clic: 'Click the terrain to place the volume', vol: 'volumes', cub: 'shaped roofs', fac: 'façades with real colour', arb: 'trees', cota: 'elevation', terr: 'Terrain', vista: '3D view. Drag to orbit, scroll to zoom.', render: 'Blender render of' }
  : { carga: 'Cargando', error: 'No se ha podido cargar este ejemplo.', sin: 'Tu navegador no puede mostrar el 3D. Mira el render.', clic: 'Pulsa el terreno para poner el volumen', vol: 'volúmenes', cub: 'cubiertas con forma', fac: 'fachadas con color real', arb: 'árboles', cota: 'cota', terr: 'Terreno', vista: 'Vista 3D. Arrastra para girar, rueda para acercar.', render: 'Render en Blender de' };
if (en) {
  document.documentElement.lang = 'en';
  document.querySelectorAll('[data-en]').forEach((n) => { n.textContent = n.dataset.en; });
  document.querySelectorAll('[data-en-label]').forEach((n) => n.setAttribute('aria-label', n.dataset.enLabel));
}

/* azimut de cámara, elevación y distancia respecto al lado */
const SITIOS = [
  { id: 'ronda', n: 'Ronda', az: 235, el: 24, d: 0.95, y: -20 },
  { id: 'sevilla', n: en ? 'Seville' : 'Sevilla', az: 200, el: 32, d: 1, y: 5 },
  { id: 'cuenca', n: 'Cuenca', az: 120, el: 26, d: 0.95, y: -10 },
  { id: 'lisboa', n: en ? 'Lisbon' : 'Lisboa', az: 210, el: 30, d: 1, y: 0 },
];

const cv = $('#vista'), estado = $('#estado'), stage = $('.stage');
cv.setAttribute('role', 'img');
cv.setAttribute('aria-label', T.vista);

const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
let ren = null;
try { ren = new THREE.WebGLRenderer({ canvas: cv, antialias: true, powerPreference: 'high-performance' }); } catch (e) { estado.textContent = T.sin; }

const escena = new THREE.Scene();
escena.background = new THREE.Color(css('--color-paper'));
const cam = new THREE.PerspectiveCamera(40, 1, 2, 6000);
const ctr = new OrbitControls(cam, cv);
ctr.enableDamping = !reduce;
ctr.dampingFactor = 0.08;
ctr.maxPolarAngle = Math.PI * 0.49;
ctr.enablePan = true;
/* la página se desplaza con la rueda: el zoom solo actúa cuando el visor tiene el foco o Ctrl */
ctr.enableZoom = false;
cv.addEventListener('focus', () => { ctr.enableZoom = true; });
cv.addEventListener('blur', () => { ctr.enableZoom = false; });
cv.addEventListener('pointerdown', () => cv.focus({ preventScroll: true }));
if (matchMedia('(pointer: coarse)').matches) ctr.enableZoom = true;

const cielo = new THREE.HemisphereLight(0xdfe9f5, 0x6b6255, 1.5);
const sol = new THREE.DirectionalLight(0xfff0dc, 3);
sol.castShadow = true;
sol.shadow.mapSize.set(4096, 4096);
sol.shadow.bias = -0.0004;
sol.shadow.normalBias = 0.6;
escena.add(cielo, sol, sol.target);
if (ren) {
  ren.shadowMap.enabled = true;
  ren.shadowMap.type = THREE.PCFShadowMap;
  ren.shadowMap.autoUpdate = false;
  ren.toneMapping = THREE.AgXToneMapping;
  ren.toneMappingExposure = 1.15;
}

/* ---------- dibujo bajo demanda ---------- */
let pedido = 0;
const pedir = () => { if (!pedido && ren) pedido = requestAnimationFrame(pinta); };
function pinta() {
  pedido = 0;
  if (caida) animaCaida();
  ctr.update();
  ren.render(escena, cam);
  if (caida) pedir();
}
ctr.addEventListener('change', pedir);
function medida() {
  const w = cv.clientWidth, h = cv.clientHeight;
  if (!w || !h || !ren) return;
  ren.setPixelRatio(Math.min(2, devicePixelRatio));
  ren.setSize(w, h, false);
  cam.aspect = w / h;
  cam.updateProjectionMatrix();
  pedir();
}
new ResizeObserver(medida).observe(cv);

/* ---------- árboles ---------- */
function copa() {
  const g = new THREE.IcosahedronGeometry(1, 2), p = g.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const r = 1 + 0.16 * Math.sin(v.x * 7.1 + v.y * 4.3) + 0.14 * Math.sin(v.z * 8.7 - v.y * 5.9);
    p.setXYZ(i, v.x * r * 0.27, 0.62 + v.y * r * 0.34, v.z * r * 0.27);
  }
  g.computeVertexNormals();
  return g;
}
const gCopa = copa(), gTronco = new THREE.CylinderGeometry(0.018, 0.028, 0.45, 5).translate(0, 0.2, 0);
const mCopa = new THREE.MeshStandardMaterial({ roughness: 1, flatShading: true });
const mTronco = new THREE.MeshStandardMaterial({ color: 0x4a3c30, roughness: 1 });
function arbolado(a) {
  const n = a.length / 4, c = new THREE.InstancedMesh(gCopa, mCopa, n), t = new THREE.InstancedMesh(gTronco, mTronco, n);
  const o = new THREE.Object3D(), k = new THREE.Color(), x = new THREE.Color(0x3f5226), y = new THREE.Color(0x75803f);
  for (let i = 0; i < n; i++) {
    const h = a[i * 4 + 3], f = (Math.sin(i * 127.1) * 43758.5453) % 1, r = Math.abs(f);
    const w = Math.min(h, 4 + h * 0.55) * (0.85 + 0.3 * r);
    o.position.set(a[i * 4], a[i * 4 + 2], -a[i * 4 + 1]);
    o.rotation.y = r * 6.28;
    o.scale.set(w, h, w);
    o.updateMatrix();
    c.setMatrixAt(i, o.matrix); t.setMatrixAt(i, o.matrix);
    c.setColorAt(i, k.copy(x).lerp(y, r));
  }
  c.castShadow = c.receiveShadow = t.castShadow = true;
  const g = new THREE.Group();
  g.add(c, t);
  return g;
}

/* ---------- fachadas: el mismo dibujo que el material del plugin ---------- */
const FACH = /* glsl */`
  if (vColor.a > 0.5 && vF.y > 0.0) {
    float sem = fract(floor(vF.x / 64.0) * 0.618), fx = fract(vF.x), fy = fract(vF.y);
    float r1 = fract(sin(dot(floor(vF), vec2(12.9898, 78.233))) * 43758.5453);
    float baja = step(vF.y, 1.0), balcon = step(0.45, sem), cx = abs(fx - 0.5);
    float w = 0.14 + sem * 0.07 + baja * 0.07, pie = 0.03 + (1.0 - max(balcon * 0.86, baja)) * 0.32;
    vec2 aa = fwidth(vF) * 0.7 + 1e-4;
    float lejos = smoothstep(0.75, 0.3, max(aa.x, aa.y));
    #define REC(a, p, t) (1.0 - smoothstep(a - aa.x, a + aa.x, cx)) * smoothstep(p - aa.y, p + aa.y, fy) * (1.0 - smoothstep(t - aa.y, t + aa.y, fy))
    float v = REC(w, pie, 0.8), m = REC(w + 0.035, pie - 0.03, 0.84);
    float per = (1.0 - baja) * step(0.8 - max(r1 - 0.35, 0.0) * 0.85, fy), por = baja * step(0.4, r1);
    float rej = balcon * (1.0 - baja) * (1.0 - smoothstep(w + 0.06 - aa.x, w + 0.06 + aa.x, cx)) * step(fy, 0.32) * max(max(step(fract(fx * 30.0), 0.28) * smoothstep(0.02, 0.006, aa.x) + 0.28 * smoothstep(0.006, 0.02, aa.x), step(0.3, fy)), step(fy, 0.04));
    vec3 c = diffuseColor.rgb;
    c = mix(c, vec3(0.12, 0.11, 0.10), 0.45 * step(vF.y, 0.26));
    c = mix(c, vec3(0.75, 0.72, 0.66), 0.35 * (1.0 - baja) * step(fy, 0.035));
    c = mix(c, vec3(0.75, 0.72, 0.66), 0.55 * m * (1.0 - v));
    vec3 hoja = mix(mix(vec3(0.022, 0.028, 0.034), vec3(0.42, 0.39, 0.34), per), vec3(0.085, 0.06, 0.045), por);
    c = mix(c, hoja, v);
    c = mix(c, vec3(0.02), rej);
    diffuseColor.rgb = mix(diffuseColor.rgb * 0.8, c, lejos);
  }
`;
function fachada(o) {
  const g = o.geometry, m = o.material;
  if (!g.attributes.uv1 || !g.attributes.color || !m.name.includes('Fachada')) return;
  g.setAttribute('fach', g.attributes.uv1);
  m.color.set(0xffffff);
  m.roughness = 0.9;
  m.vertexColors = true;
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec2 fach;\nvarying vec2 vF;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvF = vec2(fach.x, 1.0 - fach.y);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vF;').replace('#include <color_fragment>', '#include <color_fragment>\n' + FACH);
  };
}

/* ---------- carga ---------- */
const gltf = new GLTFLoader(), hechos = new Map();
async function traer(s) {
  const [g, j] = await Promise.all([
    gltf.loadAsync('ejemplos/' + s.id + '.glb'),
    fetch('ejemplos/' + s.id + '.json').then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }),
  ]);
  const raiz = new THREE.Group();
  raiz.add(g.scene);
  const suelo = [];
  g.scene.traverse((o) => {
    if (!o.isMesh) return;
    /* el GLB viaja sin normales: el terreno se suaviza y los edificios quedan facetados */
    const esTerreno = (o.name + (o.parent ? o.parent.name : '')).startsWith('Terreno');
    if (esTerreno) o.geometry.computeVertexNormals();
    o.material.flatShading = !esTerreno;
    o.material.side = THREE.FrontSide;
    o.material.metalness = 0;
    if (!o.material.name.includes('Fachada')) o.material.vertexColors = false;
    fachada(o);
    if (o.material.map) o.material.map.anisotropy = 8;
    o.material.needsUpdate = true;
    o.castShadow = o.receiveShadow = true;
    suelo.push(o);
  });
  if (j.arboles.length) raiz.add(arbolado(j.arboles));
  return { raiz, info: j, suelo };
}

let actual = null, turno = 0, sitio = SITIOS[0];
async function mostrar(s) {
  sitio = s;
  const yo = ++turno;
  document.querySelectorAll('#sitios .btn').forEach((b) => b.setAttribute('aria-pressed', b.dataset.id === s.id));
  if (!$('#render').hidden) ponRender(true);
  if (!ren) { ficha(s, await fetch('ejemplos/' + s.id + '.json').then((r) => r.json())); ponRender(true); return; }
  estado.textContent = hechos.has(s.id) ? '' : T.carga + ' ' + s.n;
  try {
    if (!hechos.has(s.id)) hechos.set(s.id, traer(s));
    const m = await hechos.get(s.id);
    if (yo !== turno) return;
    estado.textContent = '';
    if (actual) escena.remove(actual.raiz);
    actual = m;
    quitar();
    escena.add(m.raiz);
    const L = m.info.lado, d = m.info.sol, A = THREE.MathUtils.degToRad(s.az), E = THREE.MathUtils.degToRad(s.el);
    const dist = L * s.d * Math.max(1, 1.15 / cam.aspect);
    ctr.target.set(0, s.y, 0);
    cam.position.set(Math.sin(A) * Math.cos(E) * dist, s.y + Math.sin(E) * dist, -Math.cos(A) * Math.cos(E) * dist);
    ctr.minDistance = 40; ctr.maxDistance = L * 3;
    sol.position.set(d[0], d[2], -d[1]).multiplyScalar(L * 1.4);
    const c = sol.shadow.camera;
    c.left = c.bottom = -L * 0.72; c.right = c.top = L * 0.72; c.near = L * 0.3; c.far = L * 3;
    c.updateProjectionMatrix();
    ren.shadowMap.needsUpdate = true;
    ficha(s, m.info);
    pedir();
  } catch (e) {
    console.error(e);
    hechos.delete(s.id);
    if (yo === turno) estado.textContent = T.error;
  }
}
function ficha(s, i) {
  const num = (r) => { const m = r.exec(i.resumen); return m ? Number(m[1]).toLocaleString(en ? 'en' : 'es') : null; };
  const v = num(/(\d+) vol/), f = num(/(\d+) fach/), k = num(/(\d+) cub/), a = num(/(\d+) árb/);
  $('#coord').textContent = s.n + ' · ' + i.lat.toFixed(4) + ', ' + i.lon.toFixed(4);
  $('#resumen').textContent = [T.terr + ' ' + i.lado + ' m', v && v + ' ' + T.vol, k && k + ' ' + T.cub, f && f + ' ' + T.fac, a && a + ' ' + T.arb, T.cota + ' ' + i.cota.toLocaleString(en ? 'en' : 'es') + ' m'].filter(Boolean).join(' · ');
  $('#credito').textContent = i.atribucion;
}

/* ---------- render ---------- */
function ponRender(on) {
  const im = $('#render');
  $('#verRender').setAttribute('aria-pressed', on);
  im.hidden = !on;
  if (on) { im.src = 'ejemplos/' + sitio.id + '.webp'; im.alt = T.render + ' ' + sitio.n; modoPoner(false); }
  $('#poner').disabled = on || !ren;
}
$('#verRender').addEventListener('click', () => ponRender($('#render').hidden));

/* ---------- poner un volumen: lo que hace «Apoyar en el terreno» ---------- */
const vol = new THREE.Mesh(new THREE.BoxGeometry(24, 18, 14).translate(0, 9, 0), new THREE.MeshStandardMaterial({ color: css('--color-accent'), roughness: 0.7 }));
vol.castShadow = vol.receiveShadow = true;
let poner = false, caida = null;
function quitar() { escena.remove(vol); caida = null; }
function modoPoner(on) {
  poner = on;
  $('#poner').setAttribute('aria-pressed', on);
  stage.classList.toggle('is-poner', on);
  if (on) estado.textContent = '';
  if (on && actual) $('#resumen').textContent = T.clic; else if (actual) ficha(sitio, actual.info);
}
$('#poner').addEventListener('click', () => modoPoner(!poner));
function animaCaida() {
  /* muelle críticamente amortiguado */
  const t = (performance.now() - caida.t) / 1000, w = 11, e = reduce ? 0 : (1 + w * t) * Math.exp(-w * t);
  vol.position.y = caida.y + 60 * e;
  ren.shadowMap.needsUpdate = true;
  if (e < 0.002) { vol.position.y = caida.y; caida = null; }
}
const rayo = new THREE.Raycaster(), pt = new THREE.Vector2();
let abajo = null;
cv.addEventListener('pointerdown', (e) => { abajo = [e.clientX, e.clientY]; });
cv.addEventListener('pointerup', (e) => {
  if (!poner || !actual || !abajo || Math.hypot(e.clientX - abajo[0], e.clientY - abajo[1]) > 6) return;
  const r = cv.getBoundingClientRect();
  pt.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
  rayo.setFromCamera(pt, cam);
  const hit = rayo.intersectObjects(actual.suelo, false)[0];
  if (!hit) return;
  vol.position.copy(hit.point);
  caida = { y: hit.point.y, t: performance.now() };
  escena.add(vol);
  modoPoner(false);
  pedir();
});

/* ---------- arranque ---------- */
SITIOS.forEach((s) => {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn'; b.dataset.id = s.id; b.textContent = s.n;
  b.setAttribute('aria-pressed', 'false');
  b.addEventListener('click', () => mostrar(s));
  $('#sitios').appendChild(b);
});
medida();
mostrar(SITIOS[0]);
