# Contexto del proyecto, audiencia y estilo

## El proyecto

**Panel interno de Stimulo** — herramienta web interna de un **estudio de diseño**.
Combina dos cosas:

1. **Formación del equipo en IA**: un programa de 20 módulos para dominar Claude y
   construir automatizaciones (el contenido que desarrolla esta skill).
2. **Gestión de tareas del estudio**: tablero de equipo por áreas con dashboard de
   progreso.

Es una web estática (HTML/CSS/JS, sin build) desplegada en Vercel. El contenido
formativo está en `js/content.js`; el login (Google vía Supabase) y los datos
funcionan en modo demo o conectados a Supabase. Para autoría de contenido, lo
único relevante es `js/content.js`.

## La audiencia

El equipo de Stimulo: **profesionales de su oficio, NO expertos en IA ni
necesariamente en programación**. Hay cuatro perfiles/áreas:

- **Diseño** (gráfico, branding, diseño 3D).
- **Marketing** (contenidos, campañas, redes).
- **Ingeniería** (mecánica, CAD: Blender, SolidWorks, Fusion 360).
- **Compras / Administración** (proveedores, facturas, contabilidad con **Holded**).

Enséñales con rigor pero aterrizado a su día a día. Asume que entienden su área,
no que entienden de IA.

## Tono y estilo

- **Idioma:** español de España.
- **Registro:** formador experto, claro, directo, práctico. **Sin paja ni
  lenguaje publicitario.** Orientado a "hazlo tú mismo".
- **Concreción:** ejemplos reales del estudio (cliente ficticio tipo "Müller
  GmbH", una BOM, una factura, una campaña de LinkedIn, un cierre contable…).
- **Longitud:** lo justo. Mejor 5 viñetas accionables que 3 párrafos genéricos.

## Las 4 áreas para ambientar ejemplos

| Área | Ejemplos típicos |
|------|------------------|
| Diseño | identidad visual, dossier, renders, variantes de producto |
| Marketing | calendario de contenidos, copy, naming, campañas |
| Ingeniería / CAD | variantes paramétricas, BOM, planos, tolerancias |
| Compras / Admin | comparar proveedores, OC, facturas (OCR), IVA, cierre (Holded) |

## Ruta de aprendizaje (niveles)

1. **Conversación efectiva** — prompts claros, contexto, instrucciones.
2. **Técnicas avanzadas** — few-shot, chain-of-thought, roles de experto.
3. **Python + API** — SDK de Claude, herramientas, bucles agénticos.
4. **Agente de ingeniería** — Claude opera Blender, SolidWorks, Fusion 360.
5. **Sistema empresarial** — compras, CRM y contabilidad integrados.

## Datos de referencia (NO inventar)

Para evitar imprecisiones al redactar (sobre todo si se usa este material con
herramientas cuyo conocimiento esté desfasado):

- **Modelos Claude actuales (familia Claude 4.x):** Opus 4.8 (el más capaz),
  Sonnet 4.6, Haiku 4.5; además Fable 5. IDs de API: `claude-opus-4-8`,
  `claude-sonnet-4-6`, `claude-haiku-4-5`, `claude-fable-5`. **No uses nombres
  antiguos** (p. ej. "Claude 3.5") salvo como contexto histórico.
- **Claude Code:** CLI oficial de Anthropic para programar desde la terminal/IDE
  (también app de escritorio, web y extensiones).
- **API de Anthropic:** SDK de Python (`anthropic`), *tool use* (function
  calling), *extended thinking*, *vision* y **MCP (Model Context Protocol)** para
  conectar herramientas y datos.
- **Ingeniería:** Blender (`bpy`), SolidWorks (API COM vía `pywin32`), Fusion 360
  (API de Python `adsk`).
- **Automatización empresarial:** Python, PyMuPDF/OCR, Streamlit/Flask, pandas,
  APIs de HubSpot/Salesforce, y **Holded** para contabilidad/administración.
- **Fuentes primarias preferentes:** `docs.anthropic.com`, `anthropic.com/news`,
  `github.com/anthropics`, documentación oficial de Autodesk/Dassault, la web de
  cada librería, y la ayuda de Holded.
