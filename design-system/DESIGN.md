# JOM Design System

Estilo propio de Jesús Ortiz Muñoz: **arquitectura + software**, en **dos modos** que se cambian a voluntad. Arquitectura: papel blanco, tinta negra, azul claro. Software: negro, blanco suave, naranja llama. Un campo ASCII animado con gradiente térmico recorre todas las páginas. Limpio como un plano, preciso como código, con poco texto.

> **Nota v2.1 (26 nov 2026):** el sitio usa ya **una sola versión**, la paleta Software (negro y gradiente térmico rojo), con `data-mode="software"` fijo y sin conmutador. La portada es una página única: título, carrusel de proyectos, carrusel de herramientas y sobre mí; el campo ASCII queda fijo y a intensidad constante (`--field-steady`) mientras el contenido se desliza. Lo que sigue sobre dos modos queda como referencia de los tokens.

Versión 2.0 · noviembre de 2026 · Fuente de verdad en código: [`tokens.css`](tokens.css). Guía visual viva: [`index.html`](index.html).

---

## 1. Principios

1. **El trabajo manda.** La interfaz se retira; la obra o la herramienta lideran.
2. **Dos modos, una sola estructura.** Mismas piezas, misma rejilla; cambian la paleta y qué se enseña (proyectos o herramientas).
3. **Exacto y útil.** Poco texto, ningún elemento vacío. Si no informa, se quita. Ante la duda, menos.
4. **ASCII antes que imagen.** El fondo y las herramientas se dibujan con caracteres que se calientan; nunca capturas de pantalla.
5. **Honesto.** Nada de cifras, citas, clientes o demos inventados. Si algo no existe, no se promete.
6. **Bilingüe, accesible y rápido.** ES/EN, teclado, `prefers-reduced-motion`, sin dependencias externas ni paso de compilación.

## 2. Reglas duras (lo que NUNCA se hace)

| No | En su lugar |
|---|---|
| Marcos, marcas de corte o bordes decorativos en imágenes | La imagen sola, a sangre |
| Ampliar/escalar/mover nada al pasar el ratón | Cambio de tono; el feedback va en el contenedor |
| Capturas de pantalla como miniatura de una herramienta | Escena ASCII |
| Sombras en reposo, degradados de color, cristal decorativo | Tono, espacio. El único gradiente es el térmico del ASCII |
| Eyebrows, versalitas con tracking, numeración 01/02 (salvo secuencia real) | El titular habla solo |
| Emojis o flechas pegadas a enlaces; puntos medios en cadenas | Texto o SVG propio |
| Líneas decorativas (filetes) | Espacio y escala. Línea solo en tablas reales y campos |
| `transition: all`, animar width/height/top/left, `ease-in` en interfaz | Propiedades nombradas; transform y opacity |
| Colores, fuentes o espacios sueltos fuera de los tokens | `var(--…)` |
| Texto inventado: métricas, premios, clientes, demos | Solo lo real; si falta, se avisa |
| Usar el acento azul como color de texto o línea fina | `--color-accent-line` (líneas) o `--color-focus` (texto) |

## 3. Modos y color

El modo vive en `<html data-mode="arquitectura|software">`; los tokens de color están en dos bloques `[data-mode]` (también aplicables a un contenedor, como cada mitad de la carátula). Se guarda en `localStorage` (`jom-mode`) y se puede forzar con `?modo=arquitectura|software`. Las páginas de proyectos y del perfil de estudio fijan Arquitectura; las de herramientas y del perfil de software fijan Software (`data-mode-fixed`). Lo que solo pertenece a un modo se marca con `data-only="…"`.

| Token | Arquitectura | Software | Uso |
|---|---|---|---|
| `--color-paper` | #ffffff | #0a0a0b | Fondo base |
| `--color-paper-2` | #f4f6f8 | #121213 | Bandas, paneles |
| `--color-paper-3` | #e9edf1 | #1b1b1d | Hover de superficies |
| `--color-paper-hi` | #ffffff | #161617 | Panel elevado |
| `--color-ink` | #0a0a0b | #f2efe9 | Texto y trazo |
| `--color-ink-2` | #2a2d31 | #d2cfc9 | Texto secundario |
| `--color-text` | #454a50 | #aeaba5 | Texto corrido |
| `--color-soft` | #5d646b | #8f8c86 | Lead, pies, etiquetas |
| `--color-muted` | #4a5057 | #9a9791 | Metadatos |
| `--color-rule` | #d6dbe0 | #2b2b2e | Borde de controles |
| `--color-accent` | #8fd0ff | #ff5a1f | **Solo rellenos**: botón primario, estado activo |
| `--color-accent-ink` | #0a0a0b | #0a0a0b | Texto sobre el relleno (negro, nunca blanco) |
| `--color-accent-line` | #2f95dc | #ff5a1f | Subrayados, líneas y glifos de acento |
| `--color-focus` | #1672b8 | #ff7d4d | Foco y texto de acento |
| `--color-inverse` / `--color-on-inverse` | #0a0a0b / #ffffff | #161617 / #f2efe9 | Superficies invertidas (visor) |
| `--color-mask` | #0a0a0b | #050505 | Fondos de visor |
| `--heat-0…4` | blanco → azul | negro → naranja → crema | Gradiente térmico del ASCII |

Comunes: `--color-error` #d92d20, `--color-success` #1a7f4b, `--color-dot`, `--color-mark` (mezclas de tinta).

**Regla relleno/línea.** El azul claro no tiene contraste para texto ni para una línea fina sobre blanco: se usa como relleno (con texto negro encima) y, cuando hace falta trazo, `--color-accent-line` (3,3:1). El texto de acento y el foco usan `--color-focus` (5,1:1). En Software el naranja sirve para todo, con texto negro sobre relleno (6,3:1). El acento ocupa menos del 5 % de una pantalla.

**Cambio de modo.** Con la API View Transitions, una cortina recorre la pantalla (`html.vt-mode`, `clip-path`); sin ella, el cambio es inmediato. La cabecera queda fuera de la transición. Con `prefers-reduced-motion` no hay cortina.

## 4. Tipografía

**Highland Gothic** para todo, alojada en local (`assets/fonts`, WOFF2, `font-display: swap`); **`--font-mono`** solo para el ASCII.

- **Highland 400** → titulares, nombres, wordmark. Tracking negativo, interlineado cerrado.
- **Highland 300/400/700** → cuerpo 400, botones/menú/etiquetas 700, ligero 300. No existe 500/600: el navegador usa 400 y 700. Sus cifras 1/I y 0/O se parecen: en tablas y códigos, tamaño ≥ 15 px.

| Rol | Tamaño | Interlineado | Tracking |
|---|---|---|---|
| Hero (nombre) | `--text-hero` 52–116 px | .92 | −.035em |
| H1 de página | `--text-page` 56–128 px | .92 | −.04em |
| H2 sección | `--text-section` 40–76 px | 1 | −.03em |
| H3 / título de ficha | `--text-title` 24–32 px | 1.1–1.2 | −.02em |
| Lead | `--text-lead` 20–28 px | 1.4 | −.012em |
| Cuerpo | `--text-md` 17 px | 1.6 | 0 |
| Pie, tabla, botón | `--text-sm` 15 px | 1.5 | 0 |
| Metadato mínimo | `--text-xs` 13 px | 1.4 | 0 |

Línea de lectura 45–75 caracteres. `text-wrap: balance` en titulares, `pretty` en párrafos. Números en `tabular-nums`. Titular ≤ 2 líneas a cualquier ancho. Nada por debajo de 13 px.

## 5. Espacio y rejilla

- **Escala de 4 px:** 2 · 4 · 8 · 12 · 16 · 24 · 40 · 64 · 96 · 144 (`--space-3xs…4xl`).
- **Contenedor** 1440 px centrado; **gutter** 64 / 24 / 16 px; **12 columnas** con `--gap-columns` 32/16 px.
- **Secciones:** `--section-gap-s/-/-l` = 120/144/176 px (80/96/120 y 56/72/96 en móvil).
- **Cabecera** 72 px (60 móvil), pegajosa, translúcida (`blur(8px)`, 92 % papel). Contiene wordmark, enlaces del modo, interruptor Arquitectura/Software y `EN`.
- **Objetivo táctil mínimo 44 px.** Márgenes iguales a ambos lados.
- Radios: controles 2 px, contenedores 3 px. Sin sombras.
- Breakpoints: `60rem` (tableta) y `40rem` (móvil).

## 6. Movimiento

**Filosofía:** pocas piezas, memorables. Lo que se mueve sin pedirlo es el campo ASCII y la carátula; lo demás responde a la acción.

### Curvas y tiempos
| Token | Valor | Uso |
|---|---|---|
| `--ease-out` | cubic-bezier(.23, 1, .32, 1) | Por defecto: entradas, salidas, color |
| `--ease-in-out` | cubic-bezier(.77, 0, .175, 1) | Cambios de posición en pantalla |
| `--dur-press` | 90 ms | Pulsar |
| `--dur-micro` | 100 ms | Feedback |
| `--dur-short` | 180 ms | Hover, color |
| `--dur-long` | 360 ms | Paneles |
| `--spring` / `--spring-d` | linear(…) ζ 1.0 / 620 ms | Muelle crítico, sin rebote: por defecto en lo táctil |
| `--spring-b` / `--spring-bd` | linear(…) ζ .8 / 750 ms | Rebote leve, solo con inercia |
| `--stagger` | 70 ms (30–90) | Entre elementos de un grupo |

Nunca `ease-in` en interfaz. Animar solo `transform`, `opacity`, `clip-path` y `filter` ligero.

### Piezas firma
1. **Carátula** (inicio): pantalla partida en dos mitades, cada una con su modo y su campo ASCII. El nombre cruza ambas con `mix-blend-mode: difference` (`--color-difference`). Elegir una mitad (clic, rueda, gesto, flechas ←/→ + Enter) la expande y el sitio se abre en ese modo. Con `?modo=` o con movimiento reducido no aparece.
2. **Campo ASCII** (todas las páginas): lienzo fijo detrás del contenido. Ver §8.
3. **Portada:** nombre letra a letra, lead y lámina (Arquitectura) o escena (Software) que entran escalonadas; pulsos en el campo al abrir.
4. **Cambio de modo:** cortina por View Transitions (§3).

### Microinteracciones
- **Pulsar:** `scale(.97)`, 90 ms; al soltar vuelve con `--spring`.
- **Hover (solo `(hover: hover) and (pointer: fine)`):** cambio de tono. **Nunca escala ni desplaza.** En el ASCII, el cursor calienta las celdas cercanas.
- **Aparecer:** `clip-path`/opacity con `--ease-out`; nada entra desde `scale(0)`.
- Interruptibles: transiciones CSS y muelles; nunca bloquear la entrada durante una animación.

### Accesibilidad del movimiento
`prefers-reduced-motion`: duraciones a ~0, campo y escenas ASCII en un solo fotograma estático, sin carátula ni cortina, contenido siempre visible sin JS. `prefers-reduced-transparency`: cabecera sólida.

## 7. Componentes

- **Botón** (`.btn`): alto 48 px, borde 1 px tinta, radio 2 px. Primario = relleno `--color-accent` + texto `--color-accent-ink`. Estados: hover (tono), `:active` scale .97, foco 2 px `--color-focus`, `:disabled` opacidad .45.
- **Interruptor de modo** (`.mode`): dos botones con `aria-pressed`; el activo lleva el relleno de acento. En móvil encabeza el menú.
- **Enlace:** subrayado 1 px en `--color-rule`; al pasar el ratón pasa a `--color-accent-line`.
- **Cabecera:** wordmark a la izquierda, enlaces del modo, interruptor y `EN`. Móvil: botón "Menú" → hoja a pantalla completa.
- **Ficha de herramienta** (`.tool-tile`, `.tool-card`): escena ASCII 16:10 + nombre. Hover = tono. Pulsar abre la herramienta a pantalla completa con guía lateral.
- **Caso de proyecto:** H1 + lead + datos en línea + lámina a ancho completo + rejilla de 2 columnas + navegación anterior/siguiente.
- **Visor de láminas:** `<dialog>` con tokens invertidos; clic = zoom con arrastre y rueda; ←/→.
- **Interfaz de herramienta embebida:** su propio skin; fuera de alcance de este sistema.

## 8. ASCII térmico

Todo el ASCII lo gestiona `assets/js/ascii.js` (`window.JOMAscii`): un solo ticker `requestAnimationFrame` compartido, atlas de glifos, canvas 2D. Sin dependencias.

- **Rampa:** `" .:-=+*#%@"`, de vacío a denso, en `--font-mono`.
- **Color por calor:** cada celda tiene un valor 0–1 que se mapea a `--heat-0…4` del modo activo. El color nunca se escribe en el JS: se lee de los tokens y se recalcula al cambiar de modo (evento `modechange`).
- **Campo de fondo** (`canvas.field`, `position: fixed`, `z-index: -1`, `pointer-events: none`): ondas senoidales a la deriva + una mancha gaussiana; 20 fps. Es la capa de fondo de **todas** las páginas, incluida la 404.
- **Lectura:** la intensidad baja a `--field-reading` (.3) donde hay texto y sube en reposo o al principio de la página; sigue al scroll.
- **Puntero:** rejilla de calor que decae en ~0,55 s; el cursor y los toques calientan las celdas; los pulsos de anillo salen al abrir la portada y al pulsar.
- **Pausa:** `IntersectionObserver` detiene lo que no se ve; con la pestaña oculta el ticker se para.
- **Movimiento reducido:** un único fotograma estático.

### Escenas de herramienta
Cada herramienta es una escena ASCII dentro de un `<canvas class="ascii-art" data-art="…">` (rejilla de 48×18, 12 fps, celda de proporción 5/3). Al entrar en pantalla la escena se descifra (decode) y al pasar el cursor se calienta. Un trazo clave puede llevar el acento.

| `data-art` | Escena |
|---|---|
| `forja` | plantilla → rejilla de lotes |
| `ondas-de-lora` | dos emisores, ondas que interfieren y un enlace |
| `modelo-cerezales` | líneas de viento que rodean dos edificios |
| `modelo-curueno-porma` | cauce con puntos de pueblos y una sección |
| `estanque-de-piedras` | ondas de tres piedras |
| `campo-de-niveles` | curvas de nivel |
| `agente-facturas` | factura → tabla |
| `visor-ifc` | cubo isométrico que gira |
| `ifc-bc3` | cubo → tabla de partidas |
| `arquiviz` | cubo bajo un sol que cruza |

Sin capturas de pantalla ni dibujos SVG de línea: el lenguaje visual de las herramientas es ASCII.

## 9. Imagen

- Solo imágenes reales del autor, WebP, **sin marco**, a sangre, `object-fit: cover` donde haga falta. La lámina de portada es de Arquitectura (`data-only="arquitectura"`).
- Láminas: 3000–4000 px cuando se pueda, con zoom. Alt descriptivo y traducido (`data-alt-es/en`).

## 10. Texto y voz

- Primera persona, verbos de acción, **una idea por frase**. Concreto antes que abstracto.
- Sin muletillas. Sin repetir una misma frase en dos páginas.
- Titulares ≤ 2 líneas. Botones = verbo + objeto.
- Bilingüe: `data-es` / `data-en` (también `data-alt-*` y `data-aria-*`). Nunca una promesa que la web no cumpla. Pronombres neutros.

## 11. Accesibilidad (mínimos)

Contraste texto ≥ 4,5:1 · foco visible 2 px · "Saltar al contenido" · objetivos ≥ 44 px · `lang` correcto · `prefers-reduced-motion` y `-transparency` · sin scroll horizontal a 390 px · el ASCII decorativo es `aria-hidden` · carátula con teclado.

## 12. Archivos y flujo

```
assets/css/fonts.css     @font-face locales
assets/css/studio.css    base: tokens, los dos modos, tipografía, rejilla, componentes
assets/css/motion.css    movimiento, campo, carátula, herramientas, casos, muelles
assets/js/site.js        idioma ES/EN, modo (localStorage, ?modo=, cortina), visor de láminas
assets/js/ascii.js       campo ASCII térmico y escenas de herramienta
assets/js/motion.js      carátula, portada, menú móvil, galería de herramientas
assets/js/vendor/        GSAP + ScrollTrigger (local)
design-system/           este sistema: tokens.css, DESIGN.md, index.html
```

Orden de trabajo: tokens → composición sin animación → texto real → movimiento → comprobar en los dos modos (390/768/1440, consola, scroll horizontal).

## 13. Lista de comprobación antes de publicar

- [ ] Solo tokens; ningún color/fuente/espacio/duración suelto.
- [ ] Probado en **ambos modos** y en ES y EN.
- [ ] Sin marcos, sin zoom al pasar el ratón, sin capturas, sin sombras ni líneas decorativas.
- [ ] Acento azul solo en rellenos; líneas con `--color-accent-line`; texto sobre relleno en `--color-accent-ink`.
- [ ] Titular ≤ 2 líneas, cuerpo ≥ 17 px, nada < 13 px.
- [ ] Objetivos ≥ 44 px, foco visible, `prefers-reduced-motion` probado.
- [ ] Movimiento: curvas del sistema, hover bajo `(hover:hover)`, solo transform/opacity.
- [ ] Texto corto y verdadero.
- [ ] 390 / 768 / 1440 sin scroll horizontal ni errores de consola.

## Jerarquía de color y peso

- **Titular** (h1, h2): `--color-ink`, grande, Highland 400.
- **Subtítulo** (h3, nombres de ficha, etiquetas de datos): `--color-ink`, pequeño (17–20 px), Highland 700.
- **Lead y etiquetas** (frase bajo el titular, metadatos, pies): `--color-soft`.
- **Texto corrido**: `--color-text`.
- **Estado "En desarrollo / Work in progress"**: etiqueta con borde `--color-focus` y punto estático (sin pulso).
