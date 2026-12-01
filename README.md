# Jesús Ortiz Muñoz · portfolio

Web: https://ortizmozjesus.github.io/JOM/ — arquitectura y software: proyectos, dibujo y herramientas propias que funcionan en el navegador.

Una sola versión: fondo negro con gradiente térmico rojo en ASCII, fijo en todas las páginas. La portada es una página única en un solo cuadro: JOM, proyectos, herramientas y sobre mí aparecen y desaparecen sin desplazar la página. «Ver todos» lleva a `proyectos.html`, `herramientas.html` (con el cuestionario de encargo, que se envía por correo) y `sobre-mi.html`.

- `index.html`, `proyectos.html`, `proyectos/*.html` (un caso por proyecto), `herramientas.html`, `sobre-mi.html` (perfil completo; `perfil-estudio.html` y `perfil-software.html` redirigen aquí), `contacto.html`, `perfil-estudio.html`, `perfil-software.html`
- `herramientas/`: Forja, Ondas de Lora, Modelo Cerezales, Modelo Curueño-Porma, Estanque de piedras, Campo de niveles, Agente de facturas (vista previa), Forja app, Visor IFC y Mapa 3D (plugin de Blender)
- `assets/`: CSS (`studio.css` + `motion.css`), JS (`site.js` + `ascii.js` + `motion.js`), fuentes locales, imágenes y CV

HTML, CSS y JavaScript estáticos, sin paso de compilación. GSAP + ScrollTrigger para el movimiento.
Bilingüe ES/EN. Respeta `prefers-reduced-motion`.

Licencias: código MIT; imágenes, láminas y textos con todos los derechos reservados (ver `LICENSE.txt`).
