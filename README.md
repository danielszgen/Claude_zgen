# Claude_zgen — Skill del curso de IA de Stimulo

Este repo contiene la **skill de Claude Code `curso-ia-stimulo`**: toda la base de
conocimiento del programa de formación interna de IA de Stimulo (estudio de
diseño), para crear y ampliar el contenido del curso desde cualquier máquina.

## Qué incluye

```
curso-ia-stimulo/
├── SKILL.md                        # orquestador: qué es y cuándo se activa
└── references/
    ├── temario.md                  # 20 módulos × 5 apartados × 10 subtemas (1.000 puntos)
    ├── contexto-estilo.md          # audiencia, tono, áreas, datos de modelos Claude
    └── formato-contenido.md        # estructura de content.js + markdown-light + prácticas ~2,5 min
```

## Instalar la skill (Windows)

Las skills de Claude Code son **carpetas** dentro de `.claude\skills\`.

1. Clona o actualiza este repo:
   ```bash
   git clone https://github.com/danielszgen/Claude_zgen.git
   # o, si ya lo tienes:  git pull
   ```
2. Copia la carpeta `curso-ia-stimulo` a una de estas rutas (crea las carpetas si
   no existen):
   - **Global (todos los proyectos):** `C:\Users\TU_USUARIO\.claude\skills\curso-ia-stimulo\`
   - **Solo un proyecto:** `<carpeta-del-proyecto>\.claude\skills\curso-ia-stimulo\`

   El `SKILL.md` debe quedar en `...\.claude\skills\curso-ia-stimulo\SKILL.md`.
3. Reinicia Claude Code (o abre una sesión nueva).
4. Úsala: se activa sola al trabajar en el curso, o invócala con `/curso-ia-stimulo`.

## Instalar en macOS / Linux

Lo mismo, pero la ruta global es `~/.claude/skills/curso-ia-stimulo/`:

```bash
mkdir -p ~/.claude/skills
cp -r curso-ia-stimulo ~/.claude/skills/
```

## Para qué sirve

Le da a Claude todo el contexto del curso (programa, audiencia, tono, formato)
para ayudarte a **redactar, ampliar y mantener** las lecciones de forma coherente
y aterrizada al estudio (marketing, ingeniería/CAD, diseño 3D, compras/admin con
Holded). El contenido resultante se integra en el `js/content.js` del proyecto
web del panel de Stimulo.
